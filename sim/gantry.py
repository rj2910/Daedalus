# /// script
# requires-python = ">=3.8"
# dependencies = ["mujoco>=3.2", "numpy"]
# ///
"""Gantry scene for first power-on (K1 lesson 6): the robot hangs from a hook by its root body, feet clear of the floor.

    uv run sim/gantry.py humanoid_streamlined [--height 0.9]          # hang 2 s, release, land: prints what happened
    uv run sim/gantry.py humanoid_streamlined --xml out/gantry.xml    # also write the scene as one MJCF file

Built in memory from the robot's own sim/<id>/scene.xml, which is not changed and gets no new file next to it (G0 rule):
a mocap body `gantry_hook` at the given height and a weld `gantry` between it and the root body. In code:

    m = gantry.load("humanoid_streamlined")
    d.eq_active[m.eq("gantry").id] = 0                      release
    d.eq_active[...] = 1                                     attach again
    d.mocap_pos[m.body("gantry_hook").mocapid[0]][2] -= dz   lower the hook

The same order applies to the real robot on a crane or rope: hang it, power on with torque off, let the runtime blend to
the ready pose (deploy/), lower until the feet carry weight, then release.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import mujoco
import numpy as np

SIM = Path(__file__).resolve().parent
ROBOTS_WITH_FREE_BASE = ("biped", "humanoid", "humanoid_expressive", "humanoid_expressive_parallel_ankle",
                         "humanoid_dynamic", "humanoid_streamlined")


def root_body(m: mujoco.MjModel) -> str:
    for j in range(m.njnt):
        if m.jnt_type[j] == mujoco.mjtJoint.mjJNT_FREE:
            return m.body(m.jnt_bodyid[j]).name
    raise SystemExit("the robot has no free joint: it is fixed already, no gantry needed")


def spec(robot: str, height: float = 0.9) -> mujoco.MjSpec:
    scene = SIM / robot / "scene.xml"
    if not scene.exists():
        raise SystemExit(f"{scene} not found: run sim/build.py {robot} first")
    m = mujoco.MjModel.from_xml_path(str(scene))
    root = root_body(m)
    d = mujoco.MjData(m)
    mujoco.mj_forward(m, d)
    x, y, _ = d.xpos[m.body(root).id]
    try:
        s = mujoco.MjSpec.from_file(str(scene))
    except TypeError:  # MuJoCo < 3.3: from_file is an instance method
        s = mujoco.MjSpec()
        s.from_file(str(scene))
    hook = s.worldbody.add_body()
    hook.name, hook.mocap, hook.pos = "gantry_hook", True, [x, y, height]
    g = hook.add_geom()
    g.name, g.type, g.size, g.rgba = "gantry_hook", mujoco.mjtGeom.mjGEOM_SPHERE, [0.02, 0, 0], [1, 0.6, 0, 1]
    g.contype = g.conaffinity = 0
    eq = s.add_equality()
    eq.name, eq.type, eq.objtype, eq.name1, eq.name2 = "gantry", mujoco.mjtEq.mjEQ_WELD, mujoco.mjtObj.mjOBJ_BODY, root, \
        "gantry_hook"
    data = [0.0] * len(eq.data)
    data[6], data[10] = 1.0, 1.0  # anchor 0, relpose: hook at the root's origin, same orientation; torquescale 1
    eq.data = data
    eq.solref = [0.02, 1.0]
    return s


def load(robot: str, height: float = 0.9) -> mujoco.MjModel:
    return spec(robot, height).compile()


def lowest_robot_z(m, d) -> float:
    return min(float(d.geom_xpos[g][2] - m.geom_rbound[g]) for g in range(m.ngeom)
               if m.geom_bodyid[g] != 0 and m.body(m.geom_bodyid[g]).name != "gantry_hook" and m.geom_rbound[g] > 0
               and (m.geom_contype[g] or m.geom_conaffinity[g]))


def check(robot: str, height: float = 0.9, hang_s: float = 2.0, fall_s: float = 1.5) -> dict:
    m = load(robot, height)
    d = mujoco.MjData(m)
    if m.nkey:
        mujoco.mj_resetDataKeyframe(m, d, 0)
    root = m.body(root_body(m)).id
    hook = m.body("gantry_hook")
    eq = m.eq("gantry").id
    target = m.body_pos[hook.id].copy()
    d.mocap_pos[hook.mocapid[0]] = target  # a keyframe written before the hook existed has no mocap position for it
    d.qpos[0:3] = target          # start at the hook, so the weld does not yank the robot up
    d.qpos[3:7] = [1, 0, 0, 0]
    mujoco.mj_forward(m, d)
    # hold every actuated joint at its starting angle (position actuators from sim/build.py)
    for a in range(m.nu):
        if m.actuator_trntype[a] == mujoco.mjtTrn.mjTRN_JOINT:
            d.ctrl[a] = d.qpos[m.jnt_qposadr[m.actuator_trnid[a, 0]]]
    worst = 0.0
    clear = []
    for _ in range(int(hang_s / m.opt.timestep)):
        mujoco.mj_step(m, d)
        worst = max(worst, float(np.linalg.norm(d.xpos[root] - target)))
        clear.append(lowest_robot_z(m, d))
    floor_contacts_hanging = sum(1 for c in d.contact[:d.ncon] if 0 in (m.geom_bodyid[c.geom1], m.geom_bodyid[c.geom2]))
    d.eq_active[eq] = 0
    z0 = float(d.xpos[root][2])
    for _ in range(int(fall_s / m.opt.timestep)):
        mujoco.mj_step(m, d)
    floor_contacts = sum(1 for c in d.contact[:d.ncon] if 0 in (m.geom_bodyid[c.geom1], m.geom_bodyid[c.geom2]))
    return {"robot": robot, "hook_height_m": float(target[2]), "max_root_drift_while_hanging_m": worst,
            "min_clearance_while_hanging_m": min(clear), "floor_contacts_while_hanging": floor_contacts_hanging,
            "root_z_at_release_m": z0, "root_z_after_release_m": float(d.xpos[root][2]),
            "floor_contacts_after_release": floor_contacts, "finite": bool(np.all(np.isfinite(d.qpos)))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("robot")
    ap.add_argument("--height", type=float, default=0.9, help="hook (root body) height, m; K1's gantry uses 0.9")
    ap.add_argument("--xml", type=Path, help="also write the gantry scene here as one MJCF file")
    a = ap.parse_args()
    if a.xml:
        a.xml.write_text(spec(a.robot, a.height).to_xml())
        print(f"wrote {a.xml}")
    r = check(a.robot, a.height)
    print(json.dumps(r, indent=2))
    ok = (r["max_root_drift_while_hanging_m"] < 0.02 and r["floor_contacts_while_hanging"] == 0
          and r["floor_contacts_after_release"] > 0 and r["finite"])
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
