# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#   "mujoco==4.1.0", "mujoco-mjx==4.1.0", "brax @ git+https://github.com/google/brax@e92ec419b7c03679733dd6d4f0a62ce9caa41125",
#   "jax==0.12.1", "numpy", "onnxruntime>=1.20",
# ]
# ///
"""Does the deployed policy do what the trained one does? Runs the same robot twice from the same state:

  training side   Brax inference on the observation env.py builds, PD as env.py applies it (sim2sim.py's loop)
  deploy side     deploy/ runtime: observation built from policy_contract.json, ONNX inference, motor-side PD in
                  deploy/mujoco_backend.py, at the physics rate

    uv run deploy_parity.py runs/<run> [--export runs/<run>/export] [--seconds 3] [--vx 0.5]

and reports the largest joint-angle and action difference. They should agree to float32 rounding (3e-8 rad over
3 s on the smoke policy; the check fails above 1e-4 rad);
a mismatch in the contract (a scale, an order, a term) shows up as a large difference within a few steps.
The deploy side runs with the ankle torque guard off and no policy blend, so that it is the same law as training.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import mujoco
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--export", type=Path)
    ap.add_argument("--seconds", type=float, default=3.0)
    ap.add_argument("--vx", type=float, default=0.5)
    a = ap.parse_args()

    import jax

    from deploy.contract import load
    from deploy.mujoco_backend import MujocoBackend
    from deploy.runtime import Runtime
    from deploy.safety import Mode, SafetyConfig
    from motors import MotorLimits, limited_torque
    from robot import build, limit_torque, load_config
    from sim2sim import load_policy

    export = a.export or a.run / "export"
    c = load(export)
    meta = json.loads((a.run / "run.json").read_text())
    robot = build(load_config(meta["robot_config"]))
    task = meta["task"]
    n = len(robot.policy_idx)
    hist_len, frame = c.data["observation"]["history"], c.data["observation"]["frame_size"]
    obs_size = {"state": (c.data["observation"]["size"],),
                "privileged_state": (frame + 3 + 1 + 2 + 2 + len(robot.joint_names),)}
    policy, _ = load_policy(a.run, obs_size, n)

    m = robot.model
    dt, n_sub = robot.cfg["model"]["ctrl_dt"], robot.n_substeps
    pol, q0, scale = robot.policy_idx, robot.default_q, task["action_scale"]
    eff = robot.effort * task.get("effort_scale", 1.0)
    vmax = robot.velocity * task.get("velocity_scale", 1.0)
    gait_hz = task["gait_hz"]
    cmd = np.array([a.vx, 0.0, 0.0])
    # A run trained with motor_limits had its legs on the motors' torque-speed lines (motors.py): both sides use them.
    motors = MotorLimits(robot, task.get("bus_voltage", 48.0), task.get("torque_margin", 0.0)) \
        if task.get("motor_limits") else None
    law = (lambda t, q_, qd_: limited_torque(t, q_, qd_, eff, vmax, motors, np.ones(len(eff)))) if motors else None

    # ---- training side
    d = mujoco.MjData(m)
    d.qpos[:] = robot.home_qpos
    mujoco.mj_forward(m, d)
    phase, last, hist = 0.0, np.zeros(n), None
    rng = jax.random.PRNGKey(0)
    train_q, train_a = [], []
    steps = int(round(a.seconds / dt))
    for _ in range(steps):
        R = np.zeros(9)
        mujoco.mju_quat2Mat(R, d.qpos[3:7])  # as env.py (_rot from qpos); d.xmat lags qpos by one physics step
        R = R.reshape(3, 3)
        q, qd = d.qpos[robot.qpos_adr] - q0, d.qvel[robot.qvel_adr]
        actor = np.concatenate([d.qvel[3:6] * 0.25, R.T @ [0, 0, -1.0], cmd, q[pol], (qd * 0.05)[pol], last,
                                [math.sin(2 * math.pi * phase), math.cos(2 * math.pi * phase)]]).astype(np.float32)
        hist = np.tile(actor, hist_len) if hist is None else np.concatenate([hist[frame:], actor])  # as env.py
        act, _ = policy({"state": hist, "privileged_state": np.zeros(obs_size["privileged_state"], np.float32)}, rng)
        act = np.clip(np.asarray(act, np.float64), -1, 1)
        tgt = q0.copy()
        tgt[pol] += scale * act
        for _ in range(n_sub):
            qq, qqd = d.qpos[robot.qpos_adr], d.qvel[robot.qvel_adr]
            raw = robot.kp * (tgt - qq) - robot.kd * qqd
            tau = law(raw, qq, qqd) if law else limit_torque(np.clip(raw, -eff, eff), qqd, eff, vmax)
            d.ctrl[:] = tau
            mujoco.mj_step(m, d)
        phase = (phase + dt * gait_hz) % 1.0
        last = act
        train_q.append(d.qpos[robot.qpos_adr].copy())
        train_a.append(act)

    # ---- deploy side
    cfg = SafetyConfig(policy_blend_s=0.0, fall_tilt_deg=90.0)
    allj = c.data["joints"] + c.data["held_joints"]
    be = MujocoBackend(m, list(robot.joint_names), {j["name"]: j["effort_limit"] for j in allj},
                       {j["name"]: j["velocity_limit"] for j in allj}, root_body=robot.root_body, safety=cfg,
                       torque_limit=law)
    be.d.qpos[:] = robot.home_qpos
    mujoco.mj_forward(m, be.d)
    rt = Runtime(c, cfg)
    rt.modes.mode, rt.ready_target = Mode.POLICY, rt.default.copy()  # skip READY: training starts in the pose
    rt.clock.reset(0.0)
    dep_q, dep_a = [], []
    t = 0.0
    for k in range(steps * n_sub):
        be.send(rt.tick(t, be.sensors(), cmd), t)
        if k % n_sub == 0:
            dep_a.append(rt.last_action.copy())
        be.step()
        t = be.time
        if (k + 1) % n_sub == 0:
            dep_q.append(be.d.qpos[robot.qpos_adr].copy())

    dq = np.abs(np.array(train_q) - np.array(dep_q))
    da = np.abs(np.array(train_a) - np.array(dep_a))
    first_bad = int(np.argmax(dq.max(1) > 1e-3)) if np.any(dq > 1e-3) else None
    out = {"steps": steps, "max_joint_diff_rad": float(dq.max()), "max_action_diff": float(da.max()),
           "joint_diff_after_10_steps": float(dq[:10].max()), "first_step_over_1e-3_rad": first_bad,
           "action_diff_first_5_steps": [float(x) for x in da[:5].max(1)],
           "inferences": rt.stats["inferences"], "latched": rt.modes.latched}
    print(json.dumps(out, indent=2))
    sys.exit(0 if dq.max() < 1e-4 and not rt.modes.latched else 1)


if __name__ == "__main__":
    main()
