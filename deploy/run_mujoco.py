"""Run an exported policy through the reference runtime in MuJoCo, from power-on to walking:
DAMPING -> READY (3 s blend from wherever the robot is) -> POLICY, with every safety check live.

    uv run --python 3.12 --with mujoco --with numpy --with onnxruntime python -m deploy.run_mujoco <export folder> \
        [--seconds 10] [--vx 0.5] [--json out.json]

The robot is built exactly as for training (training/locomotion/robot.py, from the robot file the contract names), so
the run checks the contract and the runtime, not the full-model sim-to-sim gap (training/locomotion/sim2sim.py does).
Exits 1 if the runtime latched a fault.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import mujoco
import numpy as np

from .contract import load
from .mujoco_backend import REPO, MujocoBackend, ankle_guards, training_robot
from .runtime import Runtime
from .safety import Mode, SafetyConfig


def motor_law(robot, c, eff: dict, vel: dict):
    """For a policy trained with motor_limits: the legs on their motors' torque-speed lines, as in training (motors.py,
    which also limits each parallel ankle at its two crank motors). None otherwise (joint clip + ankle guards)."""
    lim = c.data.get("limits_in_training", {})
    if not lim.get("motor_limits"):
        return None
    from motors import MotorLimits, limited_torque  # training/locomotion is on sys.path after training_robot()
    motors = MotorLimits(robot, lim.get("bus_voltage") or 48.0, lim.get("torque_margin") or 0.0)
    e = np.array([eff[n] for n in robot.joint_names])
    v = np.array([vel.get(n) or np.inf for n in robot.joint_names])
    return lambda tau, q, qd: limited_torque(tau, q, qd, e, v, motors, np.ones(len(e)))


def setup(export: Path, safety: SafetyConfig | None = None, guard: bool = True):
    c = load(export)
    toml = REPO / "training" / "locomotion" / "robots" / c.data["source"]["robot_config"]
    robot = training_robot(toml)
    names = list(robot.joint_names)
    c.index_in(names)  # every policy joint must exist on this robot, by name
    allj = c.data["joints"] + c.data.get("held_joints", [])
    eff = {j["name"]: j["effort_limit"] for j in allj}
    vel = {j["name"]: j["velocity_limit"] for j in allj}
    guards = (ankle_guards(REPO / c.data["source"]["spec"],
                           no_load_rpm=robot.cfg.get("motors", {}).get("no_load_rpm"))
              if guard and c.data["source"].get("spec") else [])
    cfg = safety or SafetyConfig()
    law = motor_law(robot, c, eff, vel) if guard else None
    be = MujocoBackend(robot.model, names, eff, vel, root_body=robot.root_body, guards=guards, safety=cfg,
                       torque_limit=law)
    be.d.qpos[:] = robot.home_qpos
    mujoco.mj_forward(be.m, be.d)
    rt = Runtime(c, cfg)
    return c, robot, be, rt


def run(export: Path, seconds: float = 10.0, command=(0.5, 0.0, 0.0), start_crouched: float = 0.0) -> dict:
    c, robot, be, rt = setup(export)
    if start_crouched:  # start away from the default pose, to exercise the READY blend
        be.d.qpos[robot.qpos_adr] += start_crouched
        mujoco.mj_forward(be.m, be.d)
    dt = be.m.opt.timestep
    log = {"modes": [], "base_z": [], "x": []}
    t = 0.0
    requested_ready = requested_policy = False
    while t < seconds:
        s = be.sensors()
        if not requested_ready and t >= 0.2:
            requested_ready = rt.request_ready(t)
        if requested_ready and not requested_policy and rt.modes.ready_progress(t) >= 1.0:
            requested_policy = rt.request_policy(t, s)
        cmd = command if rt.modes.mode == Mode.POLICY and t - rt.t_policy > 1.0 else (0.0, 0.0, 0.0)
        be.send(rt.tick(t, s, cmd), t)
        be.step()
        t += dt
        if int(round(t / dt)) % int(round(0.1 / dt)) == 0:
            log["modes"].append(rt.modes.mode.value)
            log["base_z"].append(float(be.d.qpos[2]))
            log["x"].append(float(be.d.qpos[0]))
    return {
        "export": str(export), "seconds": seconds, "final_mode": rt.modes.mode.value, "latched": rt.modes.latched,
        "transitions": [list(x) for x in rt.modes.log], "inferences": rt.stats["inferences"],
        "rejected": rt.stats["rejected"], "commands_clipped": rt.stats["commands_clipped"], "ankle_guard_cuts": be.guard_cuts, "ankle_speed_cuts": be.speed_cuts,
        "ankle_max_overspeed": round(be.max_overspeed, 3), "watchdog_trips": be.watchdog_trips,
        "min_base_z": min(log["base_z"]) if log["base_z"] else None, "distance_x": log["x"][-1] if log["x"] else 0.0,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("export", type=Path)
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--vx", type=float, default=0.5)
    ap.add_argument("--start-crouched", type=float, default=0.0, help="rad added to every joint at start")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    r = run(a.export, a.seconds, (a.vx, 0.0, 0.0), a.start_crouched)
    print(json.dumps(r, indent=2))
    if a.json:
        a.json.write_text(json.dumps(r, indent=2))
    raise SystemExit(1 if r["latched"] else 0)


if __name__ == "__main__":
    main()
