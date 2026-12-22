# /// script
# requires-python = ">=3.12"
# dependencies = ["mujoco>=3.3", "numpy"]
# ///
"""Cross-file consistency check: compares one robot's joints across every file that describes them.

    uv run tools/consistency.py humanoid_dynamic           # or: all
    uv run tools/consistency.py humanoid_dynamic --json out.json

Read-only. Files compared (whichever exist):
  spec      spec/examples/<id>.robot.json          joint names, types, limits, actuator ids, transmissions
  catalog   actuators/catalog.json                 peak torque, rated speed, rotor inertia, gear ratio, voltage
  mjcf      sim/<id>/<id>.xml                      joint ranges, armature, actuator force ranges
  urdf      sim/<id>/<id>.urdf                     joint limits, effort, velocity
  report    sim/<id>/build_report.json             drive limits the build used (virtual ankle joints)
  toml      training/locomotion/robots/<id>.toml   [[pd]] effort and velocity, default pose, joint regexes

Each finding has a level: error (the files disagree on something that changes behaviour: a missing joint, a different
range or torque limit), warn (a likely mistake or placeholder: an unverified actuator, a TOML limit above the motor's,
mixed bus voltages), info (worth knowing: armature estimated although the catalog publishes a rotor inertia). The exit
code is 1 if there is any error. K1 lesson §10 (docs/k1-lessons/ANALYSIS.md).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

import mujoco

REPO = Path(__file__).resolve().parent.parent
RANGE_TOL_RAD = 1e-3      # spec limits are in degrees with one decimal; files round to 1e-4 rad or better
EFFORT_TOL = 0.01         # relative
VEL_TOL = 0.01            # relative
ARMATURE_TOL = 0.02       # relative
PINION_RADIUS_M = 0.010   # as sim/build.py: a rotary actuator drives a prismatic joint through this pinion
BUS_KINDS = ("planetary", "harmonic")  # actuators on the main power bus (servos have their own supplies)
HINGE, SLIDE = int(mujoco.mjtJoint.mjJNT_HINGE), int(mujoco.mjtJoint.mjJNT_SLIDE)
TRN_JOINT = int(mujoco.mjtTrn.mjTRN_JOINT)


class Report:
    def __init__(self, robot: str):
        self.robot = robot
        self.findings: list[dict] = []
        self.compared: list[str] = []

    def add(self, level: str, check: str, msg: str, **data):
        self.findings.append({"level": level, "check": check, "message": msg, **data})

    def count(self, level: str) -> int:
        return sum(f["level"] == level for f in self.findings)

    def as_dict(self) -> dict:
        return {"robot": self.robot, "compared": self.compared, "errors": self.count("error"),
                "warnings": self.count("warn"), "infos": self.count("info"), "findings": self.findings}


def rel_diff(a: float, b: float) -> float:
    return abs(a - b) / max(abs(a), abs(b), 1e-12)


def rpm_to_rad_s(rpm: float) -> float:
    return rpm * 2 * math.pi / 60


def load_files(robot: str, toml_path: Path | None) -> dict:
    f = {}
    p = REPO / "spec" / "examples" / f"{robot}.robot.json"
    if p.exists():
        f["spec"] = json.loads(p.read_text())
    cat = json.loads((REPO / "actuators" / "catalog.json").read_text())
    f["catalog"] = {a["id"]: a for a in cat["actuators"]}
    sim = REPO / "sim" / robot
    if (sim / f"{robot}.xml").exists():
        f["mjcf"] = mujoco.MjModel.from_xml_path(str(sim / f"{robot}.xml"))
    if (sim / f"{robot}.urdf").exists():
        f["urdf"] = ET.parse(sim / f"{robot}.urdf").getroot()
    if (sim / "build_report.json").exists():
        f["report"] = json.loads((sim / "build_report.json").read_text())
    toml_path = toml_path or REPO / "training" / "locomotion" / "robots" / f"{robot}.toml"
    if toml_path.exists():
        cfg = tomllib.loads(toml_path.read_text())
        src = cfg.get("source", {})
        if src.get("kind") == "local" and Path(src.get("mjcf", "")).parent.name == robot:
            f["toml"] = cfg
            f["toml_path"] = toml_path
    return f


def spec_joints(spec: dict) -> dict[str, dict]:
    return {j["name"]: j for j in spec["joints"] if j["type"] in ("revolute", "prismatic")}


def spec_range_si(j: dict) -> tuple[float, float] | None:
    if j["type"] == "revolute" and "limits_deg" in j:
        return tuple(math.radians(v) for v in j["limits_deg"])
    if j["type"] == "prismatic" and "limits_mm" in j:
        return tuple(v / 1000 for v in j["limits_mm"])
    return None


def virtual_joints(spec: dict) -> dict[str, list[str]]:
    """Joints driven through a transmission (rsu_ankle): joint name -> the catalog ids of its motors."""
    out = {}
    for t in spec.get("transmissions", []):
        acts = [leg["actuator"] for leg in t.get("legs", [])]
        for jn in t.get("joints", {}).values():
            out[jn] = acts
    return out


def check_spec_mjcf(r: Report, spec: dict, m: mujoco.MjModel):
    sj = spec_joints(spec)
    mj = {m.joint(i).name: i for i in range(m.njnt) if int(m.jnt_type[i]) in (HINGE, SLIDE)}
    for n in sorted(set(sj) - set(mj)):
        r.add("error", "spec-mjcf/joints", f"{n} is in the spec but not in the MJCF", joint=n)
    for n in sorted(set(mj) - set(sj)):
        r.add("error", "spec-mjcf/joints", f"{n} is in the MJCF but not in the spec", joint=n)
    for n in sorted(set(sj) & set(mj)):
        want = spec_range_si(sj[n])
        i = mj[n]
        if want is None or not m.jnt_limited[i]:
            continue
        got = tuple(float(v) for v in m.jnt_range[i])
        if max(abs(a - b) for a, b in zip(want, got)) > RANGE_TOL_RAD:
            r.add("error", "spec-mjcf/range", f"{n}: spec range {fmt(want)} vs MJCF {fmt(got)}", joint=n,
                  spec=want, mjcf=got)


def check_mjcf_actuators(r: Report, spec: dict, m: mujoco.MjModel, cat: dict, report: dict | None):
    sj = spec_joints(spec)
    virt = virtual_joints(spec)
    by_joint = {}
    for a in range(m.nu):
        if int(m.actuator_trntype[a]) == TRN_JOINT:
            by_joint[m.joint(m.actuator_trnid[a, 0]).name] = a
    torque_basis = (report or {}).get("torque_limit", "peak")
    drives = (report or {}).get("drives", {})
    for n, j in sorted(sj.items()):
        driven = j.get("actuator") and not j.get("mimic")
        if (driven or n in virt) and n not in by_joint:
            r.add("error", "mjcf/actuator", f"{n} has an actuator in the spec but none in the MJCF", joint=n)
            continue
        if n not in by_joint:
            continue
        a = by_joint[n]
        fr = float(m.actuator_forcerange[a, 1]) if m.actuator_forcelimited[a] else None
        if driven:
            c = cat.get(j["actuator"])
            if c is None:
                r.add("error", "catalog/missing", f"{n}: actuator {j['actuator']} is not in the catalog", joint=n)
                continue
            want = c.get(f"{torque_basis}_torque_nm") or c.get("peak_torque_nm")
            if want and j["type"] == "prismatic":
                want = want / PINION_RADIUS_M
            if fr is not None and want and rel_diff(fr, want) > EFFORT_TOL:
                r.add("error", "mjcf-catalog/effort", f"{n}: MJCF force range {fr:g} vs catalog {torque_basis} "
                      f"{want:g} ({j['actuator']})", joint=n, mjcf=fr, catalog=want)
        elif n in virt and n in drives and fr is not None:
            want = drives[n].get("force_limit")
            if want and rel_diff(fr, want) > EFFORT_TOL:
                r.add("error", "mjcf-report/effort", f"{n}: MJCF force range {fr:g} vs build report {want:g}",
                      joint=n)


def check_armature(r: Report, spec: dict, m: mujoco.MjModel, cat: dict):
    for n, j in sorted(spec_joints(spec).items()):
        c = cat.get(j.get("actuator") or "")
        if not c or j.get("mimic") or not c.get("rotor_inertia_kgm2") or not c.get("gear_ratio"):
            continue
        published = c["rotor_inertia_kgm2"] * c["gear_ratio"] ** 2
        got = float(m.dof_armature[m.jnt_dofadr[m.joint(n).id]])
        if rel_diff(got, published) > ARMATURE_TOL:
            r.add("info", "mjcf-catalog/armature", f"{n}: MJCF armature {got:.4g} kg m2 vs published rotor inertia "
                  f"x ratio^2 {published:.4g} ({j['actuator']}, x{got / published:.2f}); sim/build.py estimates it "
                  f"unless the robot is in PUBLISHED_ROTOR_INERTIA", joint=n, mjcf=got, catalog=published)


def urdf_joints(root) -> dict[str, dict]:
    out = {}
    for j in root.iter("joint"):
        if j.get("type") in ("revolute", "prismatic", "continuous"):
            lim = j.find("limit")
            d = {"type": j.get("type")}
            if lim is not None:
                d.update({k: float(lim.get(k)) for k in ("lower", "upper", "effort", "velocity") if lim.get(k)})
            out[j.get("name")] = d
    return out


def check_urdf(r: Report, spec: dict, m: mujoco.MjModel | None, urdf, cat: dict):
    uj = urdf_joints(urdf)
    sj = spec_joints(spec)
    for n in sorted(set(sj) - set(uj)):
        r.add("error", "spec-urdf/joints", f"{n} is in the spec but not in the URDF", joint=n)
    for n in sorted(set(uj) - set(sj)):
        r.add("error", "spec-urdf/joints", f"{n} is in the URDF but not in the spec", joint=n)
    for n in sorted(set(sj) & set(uj)):
        want, u = spec_range_si(sj[n]), uj[n]
        if want and "lower" in u and max(abs(want[0] - u["lower"]), abs(want[1] - u["upper"])) > RANGE_TOL_RAD:
            r.add("error", "spec-urdf/range", f"{n}: spec range {fmt(want)} vs URDF {fmt((u['lower'], u['upper']))}",
                  joint=n)
        if m is not None and "effort" in u and u["effort"] > 0:
            a = [i for i in range(m.nu) if int(m.actuator_trntype[i]) == TRN_JOINT
                 and m.joint(m.actuator_trnid[i, 0]).name == n]
            if a and m.actuator_forcelimited[a[0]]:
                fr = float(m.actuator_forcerange[a[0], 1])
                if rel_diff(fr, u["effort"]) > EFFORT_TOL:
                    r.add("error", "urdf-mjcf/effort", f"{n}: URDF effort {u['effort']:g} vs MJCF {fr:g}", joint=n)
        c = cat.get(sj[n].get("actuator") or "")
        if c and not sj[n].get("mimic") and c.get("rated_speed_rpm") and u.get("velocity"):
            want_v = rpm_to_rad_s(c["rated_speed_rpm"]) * (PINION_RADIUS_M if u["type"] == "prismatic" else 1.0)
            if rel_diff(u["velocity"], want_v) > VEL_TOL:
                r.add("warn", "urdf-catalog/velocity", f"{n}: URDF velocity {u['velocity']:g} rad/s vs catalog rated "
                      f"{want_v:.4g} ({c['id']})", joint=n)


def check_toml(r: Report, cfg: dict, m: mujoco.MjModel, spec: dict, cat: dict, urdf):
    hinges = [m.joint(i).name for i in range(m.njnt) if int(m.jnt_type[i]) == HINGE]
    rules = cfg.get("pd", [])
    used = [0] * len(rules)
    sj = spec_joints(spec)
    uj = urdf_joints(urdf) if urdf is not None else {}
    virt = virtual_joints(spec)
    frozen = re.compile(cfg["model"]["freeze_joints"]) if cfg.get("model", {}).get("freeze_joints") else None
    mj_eff = {}
    for a in range(m.nu):
        if int(m.actuator_trntype[a]) == TRN_JOINT and m.actuator_forcelimited[a]:
            mj_eff[m.joint(m.actuator_trnid[a, 0]).name] = float(m.actuator_forcerange[a, 1])
    for n in hinges:
        if frozen and frozen.search(n):
            continue  # robot.py locks it rigid before adding motors: no [[pd]] rule needed
        k = next((i for i, rule in enumerate(rules) if re.search(rule["match"], n)), None)
        if k is None:
            r.add("error", "toml/pd", f"{n}: no [[pd]] rule matches (robot.py stops)", joint=n)
            continue
        used[k] += 1
        rule = rules[k]
        if "effort" in rule and n in mj_eff and rel_diff(rule["effort"], mj_eff[n]) > EFFORT_TOL:
            lvl = "warn" if rule["effort"] > mj_eff[n] else "info"
            r.add(lvl, "toml-mjcf/effort", f"{n}: [[pd]] '{rule['match']}' effort {rule['effort']:g} vs MJCF "
                  f"{mj_eff[n]:g}" + (" (training allows more than the model's motor)" if lvl == "warn" else ""),
                  joint=n, toml=rule["effort"], mjcf=mj_eff[n])
        if "velocity" in rule and uj.get(n, {}).get("velocity"):
            v = uj[n]["velocity"]
            if rel_diff(rule["velocity"], v) > 0.05:
                lvl = "warn" if rule["velocity"] > v else "info"
                r.add(lvl, "toml-urdf/velocity", f"{n}: [[pd]] velocity {rule['velocity']:g} vs URDF {v:g} rad/s",
                      joint=n)
        if n in sj and "effort" not in rule and n not in mj_eff:
            r.add("warn", "toml/effort", f"{n}: no effort in its [[pd]] rule and no MJCF force range", joint=n)
    for k, rule in enumerate(rules):
        if not used[k]:
            r.add("warn", "toml/pd-unused", f"[[pd]] '{rule['match']}' matches no hinge (shadowed or misspelt)")
    jid = {m.joint(i).name: i for i in range(m.njnt)}
    for n, v in cfg.get("default_pose", {}).items():
        if n not in jid:
            r.add("error", "toml/default_pose", f"default_pose names unknown joint {n}", joint=n)
            continue
        lo, hi = m.jnt_range[jid[n]]
        if m.jnt_limited[jid[n]] and not lo <= v <= hi:
            r.add("error", "toml/default_pose", f"default_pose {n} = {v:g} is outside its range {fmt((lo, hi))}",
                  joint=n)
    for key in ("policy_joints", "freeze_joints"):
        pat = cfg.get("model", {}).get(key)
        if pat and not any(re.search(pat, n) for n in hinges):
            r.add("error", f"toml/{key}", f"{key} '{pat}' matches no hinge")


def check_catalog(r: Report, spec: dict, cat: dict):
    used: dict[str, list[str]] = {}
    for j in spec["joints"]:
        if j.get("actuator"):
            used.setdefault(j["actuator"], []).append(j["name"])
    for t in spec.get("transmissions", []):
        for leg in t.get("legs", []):
            used.setdefault(leg["actuator"], []).append(leg.get("motor_joint", t["name"]))
    volts = {}
    for aid, joints in sorted(used.items()):
        c = cat.get(aid)
        if c is None:
            r.add("error", "catalog/missing", f"{aid} is used by {len(joints)} joints but not in the catalog")
            continue
        if not c.get("verified"):
            r.add("warn", "catalog/unverified", f"{aid} is unverified (used by {len(joints)} joints: "
                  f"{', '.join(joints[:4])}{'...' if len(joints) > 4 else ''})", actuator=aid)
        for k in ("peak_torque_nm", "rated_speed_rpm", "mass_kg"):
            if not c.get(k):
                r.add("warn", "catalog/placeholder", f"{aid} has no {k}", actuator=aid)
        if c.get("kind") in BUS_KINDS and c.get("voltage_v"):
            volts.setdefault(c["voltage_v"], []).append(aid)
    if len(volts) > 1:
        # The bus is the voltage most of these motors are rated at; a motor rated otherwise is fine when its published
        # voltage_range_v covers the bus (an info: above its rated voltage a motor may be speed-capped, see its notes).
        bus = max(volts, key=lambda v: (len(volts[v]), v))
        odd = {v: ids for v, ids in volts.items() if v != bus}
        for v, ids in sorted(odd.items()):
            for aid in list(ids):
                lo_hi = cat[aid].get("voltage_range_v")
                if lo_hi and lo_hi[0] <= bus <= lo_hi[1]:
                    r.add("info", "catalog/voltage-range", f"{aid} is rated {v} V but its range {lo_hi[0]:g}-{lo_hi[1]:g} V "
                          f"covers the {bus:g} V bus", actuator=aid)
                    ids.remove(aid)
        if any(odd.values()):
            r.add("warn", "catalog/voltage", "motors meant for one power bus have different voltages: " +
                  "; ".join(f"{v} V: {', '.join(ids)}" for v, ids in sorted(volts.items()) if ids))


def fmt(rng) -> str:
    return "[" + ", ".join(f"{v:.4f}" for v in rng) + "]"


def run(robot: str, toml_path: Path | None = None) -> Report:
    f = load_files(robot, toml_path)
    r = Report(robot)
    r.compared = [k for k in ("spec", "catalog", "mjcf", "urdf", "report", "toml") if k in f]
    if "spec" not in f:
        r.add("error", "files", f"no spec/examples/{robot}.robot.json")
        return r
    cat, m = f["catalog"], f.get("mjcf")
    check_catalog(r, f["spec"], cat)
    if m is not None:
        check_spec_mjcf(r, f["spec"], m)
        check_mjcf_actuators(r, f["spec"], m, cat, f.get("report"))
        check_armature(r, f["spec"], m, cat)
    if "urdf" in f:
        check_urdf(r, f["spec"], m, f["urdf"], cat)
    if "toml" in f and m is not None:
        check_toml(r, f["toml"], m, f["spec"], cat, f.get("urdf"))
    return r


def all_robots() -> list[str]:
    return sorted(p.name.removesuffix(".robot.json") for p in (REPO / "spec" / "examples").glob("*.robot.json"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("robot", help="robot id, or 'all'")
    ap.add_argument("--toml", type=Path, help="training robot file (default: training/locomotion/robots/<id>.toml)")
    ap.add_argument("--json", type=Path, help="write the report(s) here")
    ap.add_argument("--quiet", action="store_true", help="print counts only")
    a = ap.parse_args()
    robots = all_robots() if a.robot == "all" else [a.robot]
    reports = [run(rb, a.toml if a.robot != "all" else None) for rb in robots]
    for r in reports:
        print(f"{r.robot}: {r.count('error')} errors, {r.count('warn')} warnings, {r.count('info')} notes "
              f"(compared {', '.join(r.compared)})")
        if not a.quiet:
            for x in r.findings:
                print(f"  {x['level']:5} {x['check']:24} {x['message']}")
    if a.json:
        out = [r.as_dict() for r in reports]
        a.json.write_text(json.dumps(out[0] if len(out) == 1 else out, indent=2))
    sys.exit(1 if any(r.count("error") for r in reports) else 0)


if __name__ == "__main__":
    main()
