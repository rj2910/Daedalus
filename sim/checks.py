# /// script
# requires-python = ">=3.12"
# dependencies = ["mujoco>=3.3", "numpy"]
# ///
"""Checks on the generated models (run sim/build.py first).

    uv run sim/checks.py arm           # or bimanual, biped, all
    uv run --with pytest --with mujoco --with numpy python -m pytest sim/tests -q

Per robot, writes sim/<id>/checks.json and prints a summary:
  load      the scene compiles in MuJoCo and the home key is the built pose
  sweep     every joint swept through its range, kinematically (mj_forward at 25 points) and dynamically
            (its position actuator ramped end to end with gravity off): no NaN, no MuJoCo warnings;
            reports the worst tracking error. A joint that stops short of a limit is explained: which parts
            touch first and whether they are on the same side or the other side (e.g. the other leg), and,
            for a same-side block, whether moving the joint above it clears it (e.g. a knee that only
            reaches full bend once the hip pitches forward)
  hold      fixed base: PD at the built pose under gravity for 5 s; worst joint drift and torque used
  stand     floating base: PD at the built pose on flat ground for 5 s; base height and tilt; and the
            smallest gain scale (x the generated kp) that still stands
  mass      total mass vs the spec's estimates
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import mujoco
import numpy as np

SIM = Path(__file__).resolve().parent
REPO = SIM.parent
ROBOTS = ("arm", "bimanual", "biped", "humanoid", "humanoid_expressive", "humanoid_expressive_parallel_ankle",
          "humanoid_dynamic")

HOLD_MAX_DRIFT_DEG = 5.0
STAND_SECONDS = 5.0
STAND_MIN_HEIGHT_FRACTION = 0.9
STAND_MAX_TILT_DEG = 10.0


def load(robot_id: str, scene: bool = True) -> mujoco.MjModel:
    path = SIM / robot_id / ("scene.xml" if scene else f"{robot_id}.xml")
    return mujoco.MjModel.from_xml_path(str(path))


HINGE, SLIDE, FREE = (int(mujoco.mjtJoint.mjJNT_HINGE), int(mujoco.mjtJoint.mjJNT_SLIDE),
                      int(mujoco.mjtJoint.mjJNT_FREE))


def _name(m, kind, i):
    return mujoco.mj_id2name(m, kind, i)


def _healthy(d) -> bool:
    return bool(np.all(np.isfinite(d.qpos)) and np.all(np.isfinite(d.qvel)))


def _warnings(d) -> dict:
    out = {}
    for i, w in enumerate(d.warning):
        if w.number:
            out[mujoco.mjtWarning(i).name] = int(w.number)
    return out


def _joints(m):
    """Hinge and slide joints: (name, joint id, qpos address, range)."""
    out = []
    for j in range(m.njnt):
        if int(m.jnt_type[j]) in (HINGE, SLIDE):
            out.append((_name(m, mujoco.mjtObj.mjOBJ_JOINT, j), j, m.jnt_qposadr[j], tuple(m.jnt_range[j])))
    return out


def _floating(m) -> bool:
    return any(int(m.jnt_type[j]) == FREE for j in range(m.njnt))


def check_load(robot_id: str) -> dict:
    m = load(robot_id)
    d = mujoco.MjData(m)
    mujoco.mj_resetDataKeyframe(m, d, 0)
    mujoco.mj_forward(m, d)
    return {"ok": _healthy(d), "nbody": m.nbody, "njnt": m.njnt, "nu": m.nu, "nq": m.nq,
            "floating_base": _floating(m), "contacts_at_home": int(d.ncon)}


def check_sweep(robot_id: str) -> dict:
    m = load(robot_id, scene=False)               # robot only: nothing to land on
    m.opt.gravity[:] = 0
    d = mujoco.MjData(m)
    # Self-collision stays on: a joint that cannot reach its limit shows it in "reached".
    res = {"kinematic_ok": True, "dynamic_ok": True, "max_tracking_error": {}, "warnings": {}}
    # Kinematic: each joint at 25 points across its range, others at home.
    for name, j, adr, (lo, hi) in _joints(m):
        for q in np.linspace(lo, hi, 25):
            mujoco.mj_resetDataKeyframe(m, d, 0)
            d.qpos[adr] = q
            mujoco.mj_forward(m, d)
            if not (np.all(np.isfinite(d.xpos)) and np.all(np.isfinite(d.qacc))):
                res["kinematic_ok"] = False
    # Dynamic: ramp each actuator home -> lo -> hi -> home over 3 s (base held still if floating).
    for a in range(m.nu):
        mujoco.mj_resetDataKeyframe(m, d, 0)
        j = m.actuator_trnid[a, 0]
        name = _name(m, mujoco.mjtObj.mjOBJ_JOINT, j)
        adr, dof = m.jnt_qposadr[j], m.jnt_dofadr[j]
        lo, hi = m.actuator_ctrlrange[a]
        base = d.qpos[:7].copy() if _floating(m) else None
        # home -> lo (0.75 s), dwell 0.5 s, lo -> hi (1.5 s), dwell 0.5 s, hi -> home (0.75 s)
        knots_t = np.cumsum([0, 0.75, 0.5, 1.5, 0.5, 0.75])
        knots_q = [0.0, lo, lo, hi, hi, 0.0]
        T, err, qmin, qmax = float(knots_t[-1]), 0.0, 0.0, 0.0
        steps = int(T / m.opt.timestep)
        for k in range(steps):
            t = k / steps
            target = float(np.interp(k * m.opt.timestep, knots_t, knots_q))
            target = min(max(target, lo), hi)
            d.ctrl[:] = 0
            d.ctrl[a] = target
            if base is not None:
                d.qpos[:7] = base
                d.qvel[:6] = 0
            mujoco.mj_step(m, d)
            if not _healthy(d):
                res["dynamic_ok"] = False
                break
            if 0.1 < t < 0.9:
                err = max(err, abs(d.qpos[adr] - target))
            qmin, qmax = min(qmin, d.qpos[adr]), max(qmax, d.qpos[adr])
        unit = "deg" if int(m.jnt_type[j]) == HINGE else "mm"
        res["max_tracking_error"][name] = round(math.degrees(err) if unit == "deg" else err * 1000, 2)
        res["max_tracking_error"][name + "_unit"] = unit
        sc = math.degrees if unit == "deg" else (lambda v: v * 1000)
        res.setdefault("reached", {})[name] = {"range": [round(sc(lo), 1), round(sc(hi), 1)],
                                               "reached": [round(sc(qmin), 1), round(sc(qmax), 1)]}
        for k, v in _warnings(d).items():
            res["warnings"][k] = res["warnings"].get(k, 0) + v
    # Joints that stop short of a limit (under 90 % of it) in the ramp: usually a self-collision.
    res["blocked"] = {n: v for n, v in res.get("reached", {}).items()
                      if any(abs(r) > 1e-6 and abs(q) < 0.9 * abs(r) for r, q in zip(v["range"], v["reached"]))}
    for n, v in res["blocked"].items():
        v.update(_explain_block(robot_id, m, n, v))
    res["ok"] = res["kinematic_ok"] and res["dynamic_ok"] and not res["warnings"]
    return res


def _part_of(geom_name: str) -> str:
    """Collision geoms are named after their part, with `_c<k>` for a piece of a convex decomposition."""
    return re.sub(r"_c\d+$", "", geom_name or "")


def _side_of(name: str, sides: dict) -> str:
    if name in sides:
        return sides[name]
    return "left" if name.endswith("_left") else "right" if name.endswith("_right") else "center"


def _explain_block(robot_id: str, m, joint: str, v: dict) -> dict:
    """Why a joint stops short: the first parts to touch, on which side, and whether moving its parent joint clears it.

    Kinematic (mj_forward, others at home, gravity off): step the joint from 0 toward the blocked limit and stop at
    the first new penetration (pairs already touching at home are ignored).
    """
    spec_path = REPO / "spec" / "examples" / f"{robot_id}.robot.json"
    sides = {p["label"]: p.get("side", "center") for p in json.loads(spec_path.read_text())["parts"]} if spec_path.exists() else {}
    j = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, joint)
    hinge = int(m.jnt_type[j]) == HINGE
    to_q = (lambda x: math.radians(x)) if hinge else (lambda x: x / 1000)
    from_q = (lambda q: math.degrees(q)) if hinge else (lambda q: q * 1000)
    (lo, hi), (rlo, rhi) = v["range"], v["reached"]
    end = lo if abs(rlo) < 0.9 * abs(lo) and abs(lo) > 1e-6 else hi
    own_side = _side_of(joint, {})
    d = mujoco.MjData(m)

    def touching(q: dict, skip_other_side=False):
        mujoco.mj_resetDataKeyframe(m, d, 0)
        for name, val in q.items():
            d.qpos[m.jnt_qposadr[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, name)]] = to_q(val)
        mujoco.mj_forward(m, d)
        out = set()
        for c in d.contact[: d.ncon]:
            if c.dist >= -1e-3:
                continue
            pair = tuple(sorted((_part_of(_name(m, mujoco.mjtObj.mjOBJ_GEOM, c.geom1)),
                                 _part_of(_name(m, mujoco.mjtObj.mjOBJ_GEOM, c.geom2)))))
            if skip_other_side and any(_side_of(p, sides) not in (own_side, "center") for p in pair):
                continue
            out.add(pair)
        return out

    home = touching({})
    step = 0.5 if hinge else 0.5  # deg or mm

    def reach(extra: dict, skip_other_side=False):
        """How far the joint gets toward `end` before a new contact, and the parts touching there."""
        base = home | touching(extra, skip_other_side)
        n = int(abs(end) / step)
        for k in range(1, n + 1):
            q = math.copysign(k * step, end)
            new = touching({**extra, joint: q}, skip_other_side) - base
            if new:
                return round(q - math.copysign(step, end), 1), sorted(new)
        return end, []

    at, pairs = reach({})
    info = {"blocked_end": end, "first_contact_at": at}
    if not pairs:
        info["cause"] = "no kinematic contact: the actuator ran out of torque or speed in the ramp"
        return info
    hit = sorted({p for pair in pairs for p in pair})
    info["parts_touching"] = hit
    other = [p for p in hit if _side_of(p, sides) not in (own_side, "center")]
    if other and own_side != "center":
        info["cause"] = f"the other side ({', '.join(other)}), not this {own_side} limb itself"
        alone, _ = reach({}, skip_other_side=True)
        info["reach_ignoring_other_side"] = alone
        return info
    info["cause"] = "parts on the same side"
    # The joint above it (the joint of the parent body): does some angle of it let this joint reach its limit?
    pb = m.body_parentid[m.jnt_bodyid[j]]
    pj = next((k for k in range(m.njnt) if m.jnt_bodyid[k] == pb and int(m.jnt_type[k]) in (HINGE, SLIDE)), None)
    if pj is not None:
        pname = _name(m, mujoco.mjtObj.mjOBJ_JOINT, pj)
        plo, phi = (from_q(x) for x in m.jnt_range[pj])
        tries = []
        for pq in np.linspace(plo, phi, 15):
            r, _ = reach({pname: float(pq)})
            tries.append((abs(r), round(float(pq), 1), r))
        full = [t for t in tries if abs(t[2] - end) < 1e-6]
        if full:
            pq = min(full, key=lambda t: abs(t[1]))[1]  # the smallest move of the parent joint that clears it
            info["full_range_with"] = {"joint": pname, "at": pq,
                                       "note": f"{joint} reaches {end} once {pname} is at {pq} (closer to 0 stays blocked)"}
        else:
            best = max(tries)
            info["best_with_parent"] = {"joint": pname, "at": best[1], "reached": best[2]}
    return info


def _run_home(m, seconds, gain_scale=1.0):
    """Simulate from the home key with every position actuator commanding home; return the trace."""
    m = m.__copy__() if hasattr(m, "__copy__") else m
    kp0 = m.actuator_gainprm[:, 0].copy()
    bias0 = m.actuator_biasprm.copy()
    m.actuator_gainprm[:, 0] = kp0 * gain_scale
    m.actuator_biasprm[:, 1] = bias0[:, 1] * gain_scale
    m.actuator_biasprm[:, 2] = bias0[:, 2] * math.sqrt(gain_scale)   # keeps the damping ratio
    d = mujoco.MjData(m)
    mujoco.mj_resetDataKeyframe(m, d, 0)
    d.ctrl[:] = 0
    q0 = d.qpos.copy()
    steps = int(seconds / m.opt.timestep)
    frc_max = np.zeros(m.nu)
    ok = True
    for _ in range(steps):
        mujoco.mj_step(m, d)
        if not _healthy(d):
            ok = False
            break
        frc_max = np.maximum(frc_max, np.abs(d.actuator_force))
    m.actuator_gainprm[:, 0] = kp0
    m.actuator_biasprm[:] = bias0
    return d, q0, frc_max, ok


def check_hold(robot_id: str) -> dict:
    m = load(robot_id)
    d, q0, frc, ok = _run_home(m, 5.0)
    drift = {}
    for name, j, adr, _ in _joints(m):
        dq = d.qpos[adr] - q0[adr]
        hinge = int(m.jnt_type[j]) == HINGE
        drift[name] = round(math.degrees(dq) if hinge else dq * 1000, 2)
    hinge_drift = [abs(v) for (n, j, a, _), v in zip(_joints(m), drift.values())
                   if int(m.jnt_type[j]) == HINGE]
    use = {}
    for a in range(m.nu):
        lim = m.actuator_forcerange[a, 1]
        use[_name(m, mujoco.mjtObj.mjOBJ_ACTUATOR, a)] = round(float(frc[a] / lim), 3) if lim else None
    worst = max(hinge_drift) if hinge_drift else 0.0
    return {"ok": ok and worst <= HOLD_MAX_DRIFT_DEG, "seconds": 5.0, "max_drift_deg": round(worst, 2),
            "drift": drift, "peak_force_fraction_of_limit": use, "threshold_deg": HOLD_MAX_DRIFT_DEG}


def _stand(m, gain_scale):
    d, q0, frc, ok = _run_home(m, STAND_SECONDS, gain_scale)
    h0, h = q0[2], d.qpos[2]
    w, x, y, z = d.qpos[3:7]
    up_z = 1 - 2 * (x * x + y * y)                 # body z-axis . world z
    tilt = math.degrees(math.acos(max(-1.0, min(1.0, up_z))))
    stands = bool(ok and h >= STAND_MIN_HEIGHT_FRACTION * h0 and tilt <= STAND_MAX_TILT_DEG)
    return stands, {"gain_scale": gain_scale, "ok": stands, "height_start_m": round(float(h0), 4),
                    "height_end_m": round(float(h), 4), "tilt_deg": round(tilt, 2),
                    "drift_xy_m": round(float(np.hypot(*(d.qpos[:2] - q0[:2]))), 4),
                    "peak_force_fraction_of_limit": {
                        _name(m, mujoco.mjtObj.mjOBJ_ACTUATOR, a): round(float(frc[a] / m.actuator_forcerange[a, 1]), 3)
                        for a in range(m.nu)}}


def check_stand(robot_id: str) -> dict:
    m = load(robot_id)
    ok, at1 = _stand(m, 1.0)
    # Smallest gain scale that still stands (gains needed), from a coarse ladder.
    ladder = []
    min_scale = None
    for s in (0.02, 0.05, 0.1, 0.2, 0.5):
        st, r = _stand(m, s)
        ladder.append({"gain_scale": s, "ok": st, "height_end_m": r["height_end_m"], "tilt_deg": r["tilt_deg"]})
        if st and min_scale is None:
            min_scale = s
    if min_scale is None and ok:
        min_scale = 1.0
    kp = {_name(m, mujoco.mjtObj.mjOBJ_ACTUATOR, a): round(float(m.actuator_gainprm[a, 0]), 1) for a in range(m.nu)}
    return {"ok": ok, "seconds": STAND_SECONDS, "generated_kp": kp, "at_generated_gains": at1,
            "min_gain_scale_that_stands": min_scale,
            "min_kp_that_stands": {k: round(v * min_scale, 1) for k, v in kp.items()} if min_scale else None,
            "ladder": ladder}


def check_mass(robot_id: str) -> dict:
    rep = json.loads((SIM / robot_id / "build_report.json").read_text())
    m = load(robot_id, scene=False)
    total = float(sum(m.body_mass))
    est = rep["mass"]["spec_estimate_total_kg"]
    return {"ok": abs(total - rep["mass"]["total_kg"]) < 1e-3, "model_total_kg": round(total, 3),
            "actuator_kg": rep["mass"]["actuator_kg"], "spec_estimate_total_kg": est,
            "spec_estimate_actuator_kg": rep["mass"]["spec_estimate_actuator_kg"],
            "vs_estimate": f"{(total / est - 1) * 100:+.1f} %" if est else "no estimate in spec"}


def run(robot_id: str) -> dict:
    out = {"load": check_load(robot_id), "sweep": check_sweep(robot_id), "mass": check_mass(robot_id)}
    if out["load"]["floating_base"]:
        out["stand"] = check_stand(robot_id)
    else:
        out["hold"] = check_hold(robot_id)
    out["ok"] = all(v["ok"] for v in out.values() if isinstance(v, dict))
    (SIM / robot_id / "checks.json").write_text(json.dumps(out, indent=2) + "\n")
    return out


def summary(robot_id: str, r: dict) -> str:
    s = [f"[{robot_id}] {'PASS' if r['ok'] else 'FAIL'}",
         f"  load   {r['load']['ok']}  bodies {r['load']['nbody']} joints {r['load']['njnt']} actuators {r['load']['nu']}",
         f"  sweep  {r['sweep']['ok']}  worst tracking "
         + ", ".join(f"{k} {v}{r['sweep']['max_tracking_error'][k + '_unit']}"
                     for k, v in r['sweep']['max_tracking_error'].items() if not k.endswith('_unit')),
         f"  blocked by self-collision: {'none' if not r['sweep']['blocked'] else ''}",
         *[f"    {_block_line(k, v)}" for k, v in r['sweep']['blocked'].items()],
         f"  mass   {r['mass']['model_total_kg']} kg (spec estimate {r['mass']['spec_estimate_total_kg']}, "
         f"{r['mass']['vs_estimate']})"]
    if "hold" in r:
        s.append(f"  hold   {r['hold']['ok']}  max drift {r['hold']['max_drift_deg']} deg over 5 s")
    if "stand" in r:
        a = r["stand"]["at_generated_gains"]
        s.append(f"  stand  {r['stand']['ok']}  height {a['height_start_m']} -> {a['height_end_m']} m, tilt "
                 f"{a['tilt_deg']} deg; min gain scale that stands {r['stand']['min_gain_scale_that_stands']}")
    return "\n".join(s)


def _block_line(joint: str, v: dict) -> str:
    s = f"{joint} reached {v['reached']} of {v['range']}"
    if "parts_touching" in v:
        s += f": {v['cause']}"
        if v["cause"] == "parts on the same side":
            s += f" ({', '.join(v['parts_touching'])})"
    elif "cause" in v:
        s += f": {v['cause']}"
    if "full_range_with" in v:
        f = v["full_range_with"]
        s += f"; full range once {f['joint']} is at {f['at']}"
    elif "best_with_parent" in v:
        b = v["best_with_parent"]
        s += f"; best {b['reached']} with {b['joint']} at {b['at']}"
    if "reach_ignoring_other_side" in v:
        s += f"; alone it would reach {v['reach_ignoring_other_side']}"
    return s


def main():
    ids = ROBOTS if len(sys.argv) < 2 or sys.argv[1] == "all" else sys.argv[1:]
    bad = 0
    for r in ids:
        res = run(r)
        print(summary(r, res))
        bad += not res["ok"]
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
