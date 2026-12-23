# /// script
# requires-python = ">=3.12"
# dependencies = ["mujoco", "numpy", "pillow"]
# ///
"""Torque and speed traces of every motor from Daedalus's own walker (sim/walk_zmp.py), for the electrical model.

    uv run tools/electrical/capture_zmp.py [speed ...]        # default 0.50 0.67 0.90 m/s; writes results/traces_zmp_<speed>.npz

Why this exists: the S3a policy's traces need training/locomotion/demand.py (jax, brax), not installed here yet. The ZMP
walker needs only mujoco and drives every motor, including the waist and arms, which demand.py does not log. It is not the
policy that will walk the robot (S3a is): use these traces to exercise the whole model, and S3a's summaries and traces for the
verdicts (README, "Demand").

Nothing in sim/walk_zmp.py is changed: it is imported as a module and mujoco.mj_step is wrapped to record each physics step.
Ankle and waist pitch/roll torques are turned into their two crank motors with engine/ankle/rsu.py, as demand.py does.
Each physics step also records the pelvis height and tilt, so run_all.py can find a fall in the trace (fall_guard.py).
"fell" is the walker's own figure, in its control-loop time (sim/walk_zmp.py DT); t is physics time.
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "results"
SCENE = ROOT / "sim" / "humanoid_streamlined" / "scene.xml"
GAINS = ROOT / "sim" / "walk_zmp_streamlined.json"
SPEC = ROOT / "spec" / "examples" / "humanoid_streamlined.robot.json"
# step length (m), step time (s) for each speed: the walker's own "test" table (sim/walk_zmp.py, mode test)
GAITS = {"0.50": (.25, .5), "0.67": (.30, .45), "0.90": (.36, .40)}


def load_walker():
    sys.argv = ["walk_zmp.py", "test", str(SCENE), str(GAINS)]
    spec = importlib.util.spec_from_file_location("walk_zmp", ROOT / "sim" / "walk_zmp.py")
    w = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w)              # module level builds the model; the __main__ block does not run
    w.GAINS = json.loads(GAINS.read_text())
    return w


def capture(w, speed: str):
    mj, m = w.mujoco, w.m
    names = list(w.ACT)                       # actuated joints, in actuator order of w.ACT
    acts = [w.ACT[n] for n in names]
    dofs = [m.jnt_dofadr[w.J[n]] for n in names]
    qads = [m.jnt_qposadr[w.J[n]] for n in names]
    log = {"tau": [], "qd": [], "q": [], "z": [], "tilt": []}
    real_step = mj.mj_step

    def step(mm, d):
        real_step(mm, d)
        log["tau"].append(d.actuator_force[acts].copy())
        log["qd"].append(d.qvel[dofs].copy())
        log["q"].append(d.qpos[qads].copy())
        # pelvis (free joint) height and tilt from vertical, the same measures sim/walk_zmp.py uses for its own fall test
        R = d.xmat[w.base].reshape(3, 3)
        log["z"].append(float(d.qpos[2]))
        log["tilt"].append(max(abs(np.arctan2(R[2, 1], R[2, 2])), abs(np.arcsin(np.clip(R[2, 0], -1, 1)))))

    step_len, step_t = GAITS[speed]
    w.mujoco.mj_step = step
    try:
        o = w.walk(w.pick(step_len / step_t), w.Plan(step_len, step_t), steps=False, record=True, full=True)
    finally:
        w.mujoco.mj_step = real_step
    tau, qd, q = (np.array(log[k]) for k in ("tau", "qd", "q"))
    t = np.arange(len(tau)) * m.opt.timestep
    o["pelvis_z"], o["tilt_rad"], o["pelvis_z0"] = np.array(log["z"]), np.array(log["tilt"]), float(w.Q0[2])
    return names, t, tau, qd, q, o


def to_motors(names, tau, qd, q, m, mj):
    sys.path.insert(0, str(ROOT / "engine" / "ankle"))
    import rsu
    spec = json.loads(SPEC.read_text())
    act = {j["name"]: j.get("actuator") for j in spec["joints"]}
    col = {n: i for i, n in enumerate(names)}
    motors, ids = {}, {}
    crank_joints = set()
    for tr in spec.get("transmissions", []):
        nr, npj = tr["joints"]["roll"], tr["joints"]["pitch"]
        crank_joints |= {nr, npj}
        ank = rsu.from_transmission(tr)
        lim = [m.jnt_range[m.joint(n).id] for n in (nr, npj)]
        T, W = np.zeros((len(tau), 2)), np.zeros((len(tau), 2))
        for i in range(len(tau)):
            ro, pi = (float(np.clip(q[i, col[n]], *l)) for n, l in zip((nr, npj), lim))
            Jm = np.array(ank.jacobian(ro, pi))
            W[i] = Jm @ [qd[i, col[nr]], qd[i, col[npj]]]
            T[i] = np.linalg.solve(Jm.T, [tau[i, col[nr]], tau[i, col[npj]]])
        for k, leg in enumerate(tr["legs"]):
            motors[leg["motor_joint"]], ids[leg["motor_joint"]] = (T[:, k], W[:, k]), leg["actuator"]
    for n in names:
        if n in crank_joints or not act.get(n):
            continue
        motors[n], ids[n] = (tau[:, col[n]], qd[:, col[n]]), act[n]
    return motors, ids


def main():
    speeds = sys.argv[1:] or list(GAITS)
    w = load_walker()
    for s in speeds:
        names, t, tau, qd, q, o = capture(w, s)
        motors, ids = to_motors(names, tau, qd, q, w.m, w.mujoco)
        mn = sorted(motors)
        OUT.mkdir(exist_ok=True)
        np.savez_compressed(OUT / f"traces_zmp_{s}.npz", t=t, motors=np.array(mn), actuators=np.array([ids[n] for n in mn]),
                            motor_torque=np.stack([motors[n][0] for n in mn], 1), motor_speed=np.stack([motors[n][1] for n in mn], 1),
                            source=np.array(f"sim/walk_zmp.py walk {s} m/s (steps=False, full=True), Daedalus {SCENE.relative_to(ROOT)}"),
                            fell=np.array(-1.0 if o["fell"] is None else o["fell"]),
                            pelvis_z=o["pelvis_z"], tilt_rad=o["tilt_rad"], pelvis_z0=np.array(o["pelvis_z0"]))
        print(s, "m/s fell", o["fell"], "travel", round(o["travel"], 2), "m,", len(t), "steps,", len(mn), "motors")


if __name__ == "__main__":
    main()
