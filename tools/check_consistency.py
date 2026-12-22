# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy"]
# ///
"""Cross-file consistency check: robot spec <-> URDF <-> MJCF <-> training config <-> actuator catalog.

    uv run tools/check_consistency.py                 # every robot; exit 1 on any finding not in the allowances
    uv run tools/check_consistency.py humanoid_streamlined -v   # one robot, also list allowed findings
    uv run tools/check_consistency.py --markdown      # every finding as a Markdown table (for PR text)
    uv run tools/check_consistency.py --icarus-from ~/icarus   # offline: icarus from a local clone
    uv run tools/check_consistency.py --local-models  # Daedalus's own sim/ and spec/ copies only

The streamlined robot's spec, URDF, MJCF, scene and build report are read from icarus at the tag and commit in
tools/icarus.lock.json (fetched sparsely, no meshes); the check stops if the tag no longer points at that commit.

For each robot with spec/examples/<id>.robot.json and sim/<id>/<id>.{urdf,xml} it compares:
  joints     names and order (spec moving joints, URDF non-fixed joints, MJCF body joints), types, axes
  limits     spec limits_deg / limits_mm against URDF limits, MJCF joint range and actuator ctrlrange
  drives     effort and speed: what sim/build.py derives from the spec and actuators/catalog.json (RSU ankles and
             waist through engine/ankle/rsu.py, via build.transmission_drives) against URDF effort/velocity and
             MJCF actuatorfrcrange / actuator forcerange; joint actuator against the part that `drives` it
  masses     URDF link mass and inertia against the MJCF body; the drawn total against the spec's estimates and
             build_report.json; every spec part present in the generated model at the spec's mass
  training   each training/locomotion/robots/*.toml whose source points at the robot: root_body, foot_bodies,
             foot_geoms, policy_joints, freeze_joints, default_pose, [[pd]] matches (first match wins, as in
             training/locomotion/robot.py) and [[pd]] effort against the MJCF force limit
  placeholders  zero masses, identity or non-physical inertias, missing or 0..0 limits, TODO in the files

Findings that are expected (by design) or known (real, waiting for the owner) are listed with a reason in
tools/consistency_allowances.toml; anything else fails. An allowance that no longer matches anything also fails,
so a fix removes its allowance in the same change.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
import re
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ALLOWANCES = REPO / "tools" / "consistency_allowances.toml"
ICARUS_LOCK = REPO / "tools" / "icarus.lock.json"
TRAINING = REPO / "training" / "locomotion" / "robots"

ANGLE_TOL = 1e-4          # rad (files round to 6 significant figures)
AXIS_TOL = 1e-6
REL_TOL = 0.01            # efforts, speeds, masses, inertias: 1 %
TOTAL_MASS_TOL = 0.005    # the "Modelled parts" note and build_report against the drawn total


@dataclass
class Finding:
    robot: str
    code: str
    subject: str
    message: str
    allowance: dict | None = field(default=None, compare=False)

    def key(self) -> str:
        return f"{self.robot} {self.code} {self.subject}"


def close(a: float, b: float, rel: float = REL_TOL, abs_: float = 1e-9) -> bool:
    return abs(a - b) <= max(abs_, rel * max(abs(a), abs(b)))


def unit_vec(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def fl(x) -> float:
    return float(x) if x is not None else math.nan


# ---------------------------------------------------------------------------------------------------------------
# Readers
# ---------------------------------------------------------------------------------------------------------------
def read_urdf(path: Path) -> tuple[dict, dict]:
    root = ET.parse(path).getroot()
    joints = {}
    for j in root.findall("joint"):
        if j.get("type") == "fixed":
            continue
        lim = j.find("limit")
        ax = j.find("axis")
        joints[j.get("name")] = dict(
            type=j.get("type"),
            axis=[float(v) for v in (ax.get("xyz") if ax is not None else "1 0 0").split()],
            lower=fl(lim.get("lower")) if lim is not None else None,
            upper=fl(lim.get("upper")) if lim is not None else None,
            effort=fl(lim.get("effort")) if lim is not None else None,
            velocity=fl(lim.get("velocity")) if lim is not None else None,
            mimic=(dict(leader=j.find("mimic").get("joint"), ratio=float(j.find("mimic").get("multiplier", 1)),
                        offset=float(j.find("mimic").get("offset", 0))) if j.find("mimic") is not None else None),
        )
    links = {}
    for link in root.findall("link"):
        ine = link.find("inertial")
        if ine is None:
            links[link.get("name")] = None
            continue
        i = ine.find("inertia").attrib
        links[link.get("name")] = dict(
            mass=float(ine.find("mass").get("value")),
            inertia=[float(i[k]) for k in ("ixx", "iyy", "izz", "ixy", "ixz", "iyz")],
        )
    return joints, links


def read_mjcf(path: Path) -> dict:
    root = ET.parse(path).getroot()
    wb = root.find("worldbody")
    joints, bodies, geoms, free = {}, {}, [], []

    def walk(el):
        for ch in el:
            if ch.tag == "body":
                ine = ch.find("inertial")
                if ine is not None:
                    if ine.get("fullinertia"):
                        I = [float(v) for v in ine.get("fullinertia").split()]
                    elif ine.get("diaginertia"):
                        I = [float(v) for v in ine.get("diaginertia").split()] + [0.0, 0.0, 0.0]
                    else:
                        I = None
                    bodies[ch.get("name")] = dict(mass=float(ine.get("mass")), inertia=I)
                else:
                    bodies[ch.get("name")] = None
                walk(ch)
            elif ch.tag == "joint":
                if ch.get("type") == "free":
                    free.append(ch.get("name"))
                    continue
                r = ch.get("range")
                frc = ch.get("actuatorfrcrange")
                joints[ch.get("name")] = dict(
                    type=ch.get("type", "hinge"),
                    axis=[float(v) for v in ch.get("axis", "0 0 1").split()],
                    range=[float(v) for v in r.split()] if r else None,
                    frcrange=[float(v) for v in frc.split()] if frc else None,
                )
            elif ch.tag == "freejoint":
                free.append(ch.get("name"))
            elif ch.tag == "geom":
                geoms.append(ch.get("name") or "")
    walk(wb)
    acts = {}
    act = root.find("actuator")
    if act is not None:
        for a in act:
            fr = a.get("forcerange")
            cr = a.get("ctrlrange")
            acts[a.get("joint")] = dict(
                tag=a.tag, name=a.get("name"),
                forcerange=[float(v) for v in fr.split()] if fr else None,
                ctrlrange=[float(v) for v in cr.split()] if cr else None,
            )
    eqs = {}
    eq = root.find("equality")
    if eq is not None:
        for e in eq.findall("joint"):
            pc = [float(v) for v in e.get("polycoef", "0 1 0 0 0").split()]
            eqs[e.get("joint1")] = dict(leader=e.get("joint2"), offset=pc[0], ratio=pc[1])
    return dict(joints=joints, bodies=bodies, geoms=geoms, free=free, actuators=acts, equality=eqs)


@contextlib.contextmanager
def quiet():
    with contextlib.redirect_stdout(io.StringIO()):
        yield


def load_build():
    sys.path.insert(0, str(REPO / "sim"))
    import build  # sim/build.py: only numpy at import time; CAD libraries load lazily
    return build


# ---------------------------------------------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------------------------------------------
def local_paths(rid: str) -> dict[str, Path]:
    sim = REPO / "sim" / rid
    return dict(spec=REPO / "spec" / "examples" / f"{rid}.robot.json", urdf=sim / f"{rid}.urdf",
                mjcf=sim / f"{rid}.xml", scene=sim / "scene.xml", report=sim / "build_report.json")


def git(*args: str, cwd: Path | str | None = None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def fetch_icarus(local: Path | None, dest: Path) -> dict[str, dict[str, Path]]:
    """Copy the pinned icarus files into dest; fail unless the lock's tag still points at its commit.

    No meshes: the check reads the URDF, MJCF, scene, build report and spec only (so icarus's meshdir="../meshes"
    and package:// mesh paths do not matter here)."""
    lock = json.loads(ICARUS_LOCK.read_text())
    files = sorted({f for r in lock["robots"].values() for f in r.values()})
    if local:
        got = git("rev-parse", f"{lock['tag']}^{{commit}}", cwd=local).strip()
        if got != lock["commit"]:
            raise SystemExit(f"{local}: icarus tag {lock['tag']} is {got[:10]}, the lock says {lock['commit'][:10]}")
        with tarfile.open(fileobj=io.BytesIO(subprocess.run(["git", "archive", lock["commit"], *files], cwd=local,
                                                             check=True, capture_output=True).stdout)) as tar:
            tar.extractall(dest, filter="data")
    else:
        tagged = git("ls-remote", lock["repo"], f"refs/tags/{lock['tag']}", f"refs/tags/{lock['tag']}^{{}}").split()
        if lock["commit"] not in tagged:
            raise SystemExit(f"{lock['repo']}: tag {lock['tag']} no longer points at {lock['commit'][:10]}")
        git("init", "-q", str(dest))
        git("remote", "add", "origin", lock["repo"], cwd=dest)
        git("sparse-checkout", "set", "--no-cone", *files, cwd=dest)
        git("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", lock["commit"], cwd=dest)
        git("checkout", "-q", "FETCH_HEAD", cwd=dest)
    for f in files:
        if not (dest / f).exists():
            raise SystemExit(f"icarus {lock['tag']}: {f} not found")
    print(f"read {', '.join(lock['robots'])} from {local or lock['repo']} {lock['tag']} @ {lock['commit'][:10]}")
    return {rid: {k: dest / v for k, v in r.items()} for rid, r in lock["robots"].items()}


def check_robot(rid: str, catalog: dict, build, configs: list[tuple[Path, dict]],
                paths: dict[str, Path] | None = None) -> list[Finding]:
    out: list[Finding] = []

    def add(code, subject, msg):
        out.append(Finding(rid, code, subject, msg))

    paths = paths or local_paths(rid)
    spec_path = paths["spec"]
    spec = json.loads(spec_path.read_text())
    uj, ul = read_urdf(paths["urdf"])
    m = read_mjcf(paths["mjcf"])
    mj = m["joints"]
    scene = paths["scene"]
    if not scene.exists():
        add("files.scene", "scene.xml", "sim/<id>/scene.xml is missing")
    elif f'file="{rid}.xml"' not in scene.read_text():
        add("files.scene", "scene.xml", f"scene.xml does not include {rid}.xml")

    moving = [j for j in spec["joints"] if j["type"] != "fixed"]
    sj = {j["name"]: j for j in moving}
    s_names, u_names, m_names = list(sj), list(uj), list(mj)

    try:
        with quiet():
            links, root = build.build_tree(spec)[:2]
        tree_order = [links[l].parent_joint["name"] for l in build.joint_order(links, root)
                      if links[l].parent_joint is not None]
    except (Exception, SystemExit) as e:  # noqa: BLE001
        add("joints.tree", "build_tree", f"sim/build.py build_tree failed: {e}")
        tree_order = []

    # -- names and order ----------------------------------------------------------------------------------------
    for label, names in (("URDF", u_names), ("MJCF", m_names)):
        missing = [n for n in s_names if n not in names]
        extra = [n for n in names if n not in sj]
        for n in missing:
            add("joints.missing", n, f"spec joint {n} is not in the {label}")
        for n in extra:
            add("joints.extra", n, f"{label} joint {n} is not a moving joint in the spec")
        common_t = [n for n in tree_order if n in names]
        common_o = [n for n in names if n in sj]
        if tree_order and common_t != common_o:
            first = next((i for i, (a, b) in enumerate(zip(common_t, common_o)) if a != b), min(len(common_t),
                                                                                              len(common_o)))
            add("joints.order", label, f"{label} joint order differs from sim/build.py's tree order of the spec "
                f"from position {first}: expected {common_t[first:first + 1]}, {label} {common_o[first:first + 1]}")
    if tree_order and [n for n in s_names if n in tree_order] != tree_order:
        first = next(i for i, (a, b) in enumerate(zip(s_names, tree_order)) if a != b)
        add("joints.order_spec", "spec", f"the spec lists its joints in another order than the kinematic tree "
            f"(depth first, as URDF and MJCF write them) from position {first}: spec {s_names[first]}, "
            f"tree {tree_order[first]}")

    # -- types, axes, limits ------------------------------------------------------------------------------------
    for n, j in sj.items():
        t = j["type"]
        want_u = {"revolute": ("revolute", "continuous"), "prismatic": ("prismatic",)}.get(t, (t,))
        want_m = {"revolute": "hinge", "prismatic": "slide"}.get(t, t)
        if n in uj and uj[n]["type"] not in want_u:
            add("joints.type", n, f"spec {t}, URDF {uj[n]['type']}")
        if n in mj and mj[n]["type"] != want_m:
            add("joints.type", n, f"spec {t}, MJCF {mj[n]['type']}")
        ax = j.get("axis")
        if ax is None:
            add("placeholder.axis", n, "spec joint has no axis (sim/build.py defaults it)")
        else:
            for label, other in (("URDF", uj.get(n)), ("MJCF", mj.get(n))):
                if other and any(abs(a - b) > AXIS_TOL for a, b in zip(unit_vec(ax), unit_vec(other["axis"]))):
                    add("joints.axis", n, f"spec axis {ax}, {label} {other['axis']}")

        if t == "revolute":
            lim = j.get("limits_deg")
            if lim is None:
                add("placeholder.limits", n, "revolute joint has no limits_deg (sim/build.py uses -180..180)")
                continue
            lo, hi = math.radians(lim[0]), math.radians(lim[1])
            unit, tol = "deg", ANGLE_TOL
        elif t == "prismatic":
            lim = j.get("limits_mm")
            if lim is None:
                add("placeholder.limits", n, "prismatic joint has no limits_mm (sim/build.py uses 0..0)")
                continue
            lo, hi = lim[0] / 1000.0, lim[1] / 1000.0
            unit, tol = "mm", 1e-6
        else:
            continue
        if any(isinstance(v, str) for v in lim) or lim[0] == lim[1]:
            add("placeholder.limits", n, f"limits {lim} {unit} are a placeholder")
            continue
        if lim[0] > lim[1]:
            add("limits.order", n, f"spec limits {lim} {unit}: lower above upper")
        if n in uj and uj[n]["lower"] is not None:
            if abs(uj[n]["lower"] - lo) > tol or abs(uj[n]["upper"] - hi) > tol:
                add("limits.urdf", n, f"spec {lim} {unit} = [{lo:.6g}, {hi:.6g}], URDF "
                    f"[{uj[n]['lower']:.6g}, {uj[n]['upper']:.6g}]")
        if n in mj:
            r = mj[n]["range"]
            if r is None:
                add("limits.mjcf", n, "MJCF joint has no range")
            elif abs(r[0] - lo) > tol or abs(r[1] - hi) > tol:
                add("limits.mjcf", n, f"spec {lim} {unit} = [{lo:.6g}, {hi:.6g}], MJCF range [{r[0]:.6g}, {r[1]:.6g}]")
            a = m["actuators"].get(n)
            if a and a["ctrlrange"] and a["tag"] == "position":
                cr = a["ctrlrange"]
                if abs(cr[0] - lo) > tol or abs(cr[1] - hi) > tol:
                    add("limits.ctrlrange", n, f"spec [{lo:.6g}, {hi:.6g}], MJCF position ctrlrange "
                        f"[{cr[0]:.6g}, {cr[1]:.6g}]")

    # -- coupled joints (spec joint.mimic -> URDF <mimic>, MJCF <equality><joint>) -----------------------------------
    for n, j in sj.items():
        mim = j.get("mimic")
        u, e = (uj.get(n) or {}).get("mimic"), m["equality"].get(n)
        if not mim:
            if u:
                add("mimic.extra", n, f"URDF mimics {u['leader']} but the spec has no mimic")
            continue
        ratio = mim["ratio"]  # same joint types on both sides here: the unit factor is 1
        for label, got in (("URDF", u), ("MJCF", e)):
            if got is None:
                add("mimic.missing", n, f"spec mimics {mim['joint']}, the {label} does not couple it")
            elif got["leader"] != mim["joint"] or not close(got["ratio"], ratio):
                add("mimic.mismatch", n, f"spec {mim['joint']} x{ratio}, {label} {got['leader']} x{got['ratio']}")

    # -- linkages (spec transmissions): modelled as direct joints with drives derived through the linkage ----------
    for t in spec.get("transmissions", []) or []:
        motors = [leg.get("motor_joint") for leg in t.get("legs", [])]
        in_files = [x for x in motors if x in mj or x in uj]
        if in_files:
            add("transmission.motor_joint", t["name"], f"motor joints {in_files} appear in URDF/MJCF")
        add("transmission.virtual", t["name"], f"{' and '.join(t['joints'].values())} are driven directly in URDF "
            f"and MJCF (no closed loop); motor joints {motors} exist only in the spec")

    # -- actuators, effort and speed ----------------------------------------------------------------------------
    drives_by_part = {}
    for p in spec.get("parts", []):
        if p.get("drives"):
            drives_by_part.setdefault(p["drives"], []).append(p)
    for n, j in sj.items():
        a = j.get("actuator")
        if a and a not in catalog:
            add("actuator.unknown", n, f"joint actuator {a!r} is not in actuators/catalog.json")
        for p in drives_by_part.get(n, []):
            if p.get("actuator") and a and p["actuator"] != a:
                add("actuator.part", n, f"joint names {a}, part {p['label']} (drives it) is {p['actuator']}")
    for t in spec.get("transmissions", []) or []:
        for leg in t.get("legs", []):
            if leg.get("actuator") not in catalog:
                add("actuator.unknown", f"{t['name']}.{leg.get('name')}",
                    f"transmission actuator {leg.get('actuator')!r} is not in actuators/catalog.json")
    report_path = paths["report"]
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    mode = report.get("torque_limit", "peak")
    try:
        with quiet():
            drives = build.make_drives(spec, catalog, mode)
    except (Exception, SystemExit) as e:  # noqa: BLE001 - report, don't crash the whole run
        add("drives.error", "make_drives", f"sim/build.py make_drives failed: {e}")
        drives = {}
    for n, d in drives.items():
        if not (d.actuator or d.mimic_of):
            continue
        ref = drives[d.mimic_of] if (not d.actuator and d.mimic_of) else d
        eff, vel = ref.force_limit, ref.velocity
        u = uj.get(n)
        if u and u["effort"] is not None:
            if not close(u["effort"], eff):
                add("drives.urdf_effort", n, f"catalog/spec give {eff:.4g} ({d.actuator or 'mimic ' + d.mimic_of}), "
                    f"URDF effort {u['effort']:.4g}")
            if not close(u["velocity"], vel):
                add("drives.urdf_velocity", n, f"catalog/spec give {vel:.4g}, URDF velocity {u['velocity']:.4g}")
        if not d.actuator:
            continue
        mjj = mj.get(n)
        if mjj and mjj["frcrange"] and not close(max(map(abs, mjj["frcrange"])), eff):
            add("drives.mjcf_frcrange", n, f"catalog/spec give {eff:.4g} ({d.actuator}), MJCF actuatorfrcrange "
                f"{mjj['frcrange']}")
        act = m["actuators"].get(n)
        if act is None and n in mj:
            add("drives.mjcf_actuator", n, f"driven joint ({d.actuator}) has no MJCF actuator")
        elif act and act["forcerange"] and not close(max(map(abs, act["forcerange"])), eff):
            add("drives.mjcf_forcerange", n, f"catalog/spec give {eff:.4g} ({d.actuator}), MJCF actuator forcerange "
                f"{act['forcerange']}")
    for n, act in m["actuators"].items():
        if n in mj and n in drives and not drives[n].actuator:
            add("drives.mjcf_actuator", n, "MJCF actuator on a joint that has no actuator in the spec")
    rep_drives = report.get("drives", {})
    for n, d in drives.items():
        r = rep_drives.get(n)
        if r and d.actuator and not close(r.get("force_limit", 0), d.force_limit):
            add("drives.build_report", n, f"spec/catalog now give {d.force_limit:.4g}, build_report.json "
                f"{r.get('force_limit')} (generated files are older than the spec or catalog)")

    # -- masses and inertias ------------------------------------------------------------------------------------
    total_u = total_m = 0.0
    for name in sorted(set(ul) | set(m["bodies"])):
        u, b = ul.get(name), m["bodies"].get(name)
        if name not in m["bodies"] and name != "world":
            add("mass.link_missing", name, "URDF link has no MJCF body")
            continue
        if name not in ul:
            add("mass.link_missing", name, "MJCF body has no URDF link")
            continue
        if u is None or b is None:
            if (u is None) != (b is None):
                add("mass.inertial", name, "inertial in only one of URDF / MJCF")
            continue
        total_u += u["mass"]
        total_m += b["mass"]
        if not close(u["mass"], b["mass"]):
            add("mass.link", name, f"URDF {u['mass']:.6g} kg, MJCF {b['mass']:.6g} kg")
        if b["inertia"] is not None:
            scale = max(abs(v) for v in u["inertia"][:3]) or 1.0
            if any(abs(x - y) > max(REL_TOL * scale, 1e-12) for x, y in zip(u["inertia"], b["inertia"])):
                add("inertia.link", name, f"URDF {u['inertia']}, MJCF {b['inertia']}")
        I = b["inertia"] or u["inertia"]
        if min(b["mass"], u["mass"]) <= 0:
            add("placeholder.mass", name, f"mass URDF {u['mass']} kg, MJCF {b['mass']} kg")
        if I[:3] == [1.0, 1.0, 1.0] and I[3:] == [0.0, 0.0, 0.0]:
            add("placeholder.inertia", name, "identity inertia")
        else:
            ixx, iyy, izz = I[:3]
            if min(ixx, iyy, izz) <= 0:
                add("placeholder.inertia", name, f"non-positive principal moment {I[:3]}")
            elif (ixx + iyy < izz * (1 - 1e-6) or ixx + izz < iyy * (1 - 1e-6) or iyy + izz < ixx * (1 - 1e-6)):
                add("inertia.triangle", name, f"diagonal {I[:3]} breaks the triangle inequality")
    est = spec.get("estimates") or {}
    rm = report.get("mass", {})
    if rm:
        if not close(rm.get("total_kg", 0), total_m, TOTAL_MASS_TOL):
            add("mass.build_report", "total_kg", f"build_report.json {rm.get('total_kg')} kg, MJCF sums to "
                f"{total_m:.4g} kg")
        if est.get("total_mass_kg") is not None and rm.get("spec_estimate_total_kg") is not None \
                and not close(rm["spec_estimate_total_kg"], est["total_mass_kg"], 1e-6):
            add("mass.build_report", "spec_estimate_total_kg", f"spec estimate is now {est['total_mass_kg']} kg, "
                f"build_report.json recorded {rm['spec_estimate_total_kg']} kg (generated files are older)")
    # actuator_mass_kg counts every part in the actuators layer: catalog motors at their catalog mass, and motors with
    # no catalog id yet (the finger servos) at their own mass_kg, as the CAD templates do.
    cat_kg = sum(catalog[p["actuator"]]["mass_kg"] for p in spec.get("parts", []) if p.get("actuator") in catalog)
    layer_kg = sum(catalog[p["actuator"]]["mass_kg"] if p.get("actuator") in catalog else p.get("mass_kg", 0.0)
                   for p in spec.get("parts", []) if p.get("layer") == "actuators" or p.get("actuator"))
    if est.get("actuator_mass_kg") is not None and not close(layer_kg, est["actuator_mass_kg"], TOTAL_MASS_TOL):
        add("mass.actuators", "actuator_mass_kg", f"spec estimate {est['actuator_mass_kg']} kg, the spec's actuator "
            f"parts (catalog mass, else mass_kg) sum to {layer_kg:.4g} kg")
    if rm.get("actuator_kg") is not None and not close(rm["actuator_kg"], cat_kg, TOTAL_MASS_TOL):
        add("mass.build_report", "actuator_kg", f"build_report.json {rm['actuator_kg']} kg of catalog actuators, the "
            f"spec and catalog now give {cat_kg:.4g} kg (generated files are older)")
    # Every spec part must be in the generated model at the mass sim/build.py gives it (stale sim files otherwise).
    rparts = report.get("parts", {})
    if rparts:
        spec_parts = {p["label"]: p for p in spec.get("parts", [])}
        missing = [l for l in spec_parts if l not in rparts]
        extra = [l for l in rparts if l not in spec_parts]
        if missing:
            add("sim.stale_parts", "missing", f"{len(missing)} spec parts are not in the generated model "
                f"(build_report.json), e.g. {', '.join(missing[:4])}: rerun sim/build.py {rid}")
        if extra:
            add("sim.stale_parts", "extra", f"{len(extra)} parts in the generated model are not in the spec, e.g. "
                f"{', '.join(extra[:4])}: rerun sim/build.py {rid}")
        changed = []
        for l, p in spec_parts.items():
            want = (catalog[p["actuator"]]["mass_kg"] if p.get("actuator") in catalog else p.get("mass_kg",
                    (p.get("printed") or {}).get("grams", None) and p["printed"]["grams"] / 1000.0))
            got = rparts.get(l, {}).get("mass_kg")
            if want is not None and got is not None and not close(want, got):
                changed.append(f"{l} {got} -> {want:.4g}")
        if changed:
            add("sim.stale_masses", "parts", f"{len(changed)} part masses in the generated model differ from the "
                f"spec, e.g. {'; '.join(changed[:3])}: rerun sim/build.py {rid}")
    if est.get("total_mass_kg") is not None:
        e = est["total_mass_kg"]
        if e < total_m * (1 - TOTAL_MASS_TOL):
            add("mass.total", "estimate", f"spec estimate {e} kg is below the drawn model ({total_m:.4g} kg)")
        elif e > total_m * 1.35:
            add("mass.total", "estimate", f"spec estimate {e} kg is more than 35 % above the drawn model "
                f"({total_m:.4g} kg)")
        mo = re.search(r"[Mm]odell?ed parts ([\d.]+) kg", est.get("notes", ""))
        if mo and not close(float(mo.group(1)), total_m, TOTAL_MASS_TOL):
            add("mass.notes", "modelled parts", f"estimates.notes says modelled parts {mo.group(1)} kg, the drawn "
                f"model is {total_m:.4g} kg")
    budget = (spec.get("requirements") or {}).get("mass_budget_kg")
    if budget is not None and est.get("total_mass_kg", total_m) > budget * 1.0001:
        add("mass.budget", "mass_budget_kg", f"requirements.mass_budget_kg {budget} kg, estimate "
            f"{est.get('total_mass_kg', round(total_m, 2))} kg")
    if total_u and not close(total_u, total_m):
        add("mass.total", "urdf_vs_mjcf", f"URDF {total_u:.4g} kg, MJCF {total_m:.4g} kg")

    # -- training configs ---------------------------------------------------------------------------------------
    hinges = [n for n, j in mj.items() if j["type"] == "hinge"]
    for path, cfg in configs:
        tag = path.name
        mc = cfg.get("model", {})
        rb = mc.get("root_body")
        if rb not in m["bodies"]:
            add("training.root_body", tag, f"root_body {rb!r} is not an MJCF body")
        elif m["free"] and next(iter(m["bodies"])) != rb:
            add("training.root_body", tag, f"root_body {rb!r} is not the body with the free joint")
        if not m["free"]:
            add("training.root_body", tag, "the MJCF has no free joint (a fixed-base robot cannot be trained to walk)")
        for fb in mc.get("foot_bodies", []):
            if fb not in m["bodies"]:
                add("training.foot_bodies", tag, f"foot body {fb!r} is not an MJCF body")
        if mc.get("foot_geoms") and not any(re.search(mc["foot_geoms"], g) for g in m["geoms"]):
            add("training.foot_geoms", tag, f"foot_geoms {mc['foot_geoms']!r} matches no MJCF geom")
        fre = re.compile(mc["freeze_joints"]) if mc.get("freeze_joints") else None
        if fre and not any(fre.search(n) for n in mj):
            add("training.freeze_joints", tag, f"freeze_joints {mc['freeze_joints']!r} matches no joint")
        live = [n for n in hinges if not (fre and fre.search(n))]
        frozen = [n for n in hinges if fre and fre.search(n)]
        frozen_driven = [n for n in frozen if n in drives and drives[n].actuator]
        for n in frozen_driven:
            add("training.frozen_driven", f"{tag}:{n}", f"{n} has a motor in the spec ({drives[n].actuator}) but "
                "freeze_joints locks it")
        if frozen and len(frozen) > len(frozen_driven):
            add("training.frozen", tag, f"{len(frozen) - len(frozen_driven)} unmotored joints locked by "
                f"freeze_joints {mc['freeze_joints']!r}")
        pol = mc.get("policy_joints")
        if pol and not any(re.search(pol, n) for n in live):
            add("training.policy_joints", tag, f"policy_joints {pol!r} matches no joint")
        unfrozen_passive = [n for n in live if n in drives and not drives[n].actuator]
        for n in unfrozen_passive:
            add("training.passive_joint", f"{tag}:{n}", f"{n} has no motor in the spec but is trained with a PD "
                "motor (not frozen)")
        rules = cfg.get("pd", [])
        used = set()
        for n in live:
            idx = next((i for i, r in enumerate(rules) if re.search(r["match"], n)), None)
            if idx is None:
                add("training.pd_unmatched", f"{tag}:{n}", f"no [[pd]] rule matches joint {n}")
                continue
            used.add(idx)
            r = rules[idx]
            d = drives.get(n)
            if "effort" in r and d is not None and d.actuator:
                if not close(r["effort"], d.force_limit):
                    add("training.pd_effort", f"{tag}:{n}", f"[[pd]] {r['match']!r} effort {r['effort']:g}, the "
                        f"spec/catalog limit is {d.force_limit:.4g} ({d.actuator})")
            elif "effort" not in r and n not in m["actuators"]:
                add("training.pd_effort", f"{tag}:{n}", "no effort in [[pd]] and no MJCF actuator to take it from")
        for i, r in enumerate(rules):
            if i not in used:
                add("training.pd_unused", f"{tag}:{r['match']}", f"[[pd]] rule {r['match']!r} matches no trained "
                    "joint (shadowed or stale)")
        for n, v in (cfg.get("default_pose") or {}).items():
            if n not in live:
                add("training.default_pose", f"{tag}:{n}", f"default_pose names {n}, not a trained joint")
            elif mj[n]["range"] and not (mj[n]["range"][0] - 1e-9 <= v <= mj[n]["range"][1] + 1e-9):
                add("training.default_pose", f"{tag}:{n}", f"default {v} rad is outside the joint range "
                    f"{mj[n]['range']}")
        tm = mc.get("total_mass_kg")
        if tm is not None and est.get("total_mass_kg") is not None and not close(tm, est["total_mass_kg"], 0.05):
            add("training.total_mass", tag, f"total_mass_kg {tm}, spec estimate {est['total_mass_kg']} kg")
        for aid in (cfg.get("motors", {}).get("no_load_rpm") or {}):
            if aid not in catalog:
                add("training.motors", f"{tag}:{aid}", f"[motors.no_load_rpm] names {aid!r}, not in the catalog")
            elif cfg["motors"]["no_load_rpm"][aid] < catalog[aid].get("rated_speed_rpm", 0):
                add("training.motors", f"{tag}:{aid}", f"no-load {cfg['motors']['no_load_rpm'][aid]} rpm is below "
                    f"the catalog's rated {catalog[aid]['rated_speed_rpm']} rpm")
        for ln, line in enumerate(path.read_text().splitlines(), 1):
            if "TODO" in line:
                add("placeholder.todo", f"{tag}:{ln}", line.strip()[:120])

    for k, v in _walk_strings(spec):
        if "TODO" in v:
            add("placeholder.todo", f"spec:{k}", v[:120])
    return out


def _walk_strings(x, path=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _walk_strings(v, f"{path}.{k}" if path else k)
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _walk_strings(v, f"{path}[{i}]")
    elif isinstance(x, str):
        yield path, x


def configs_for(rid: str) -> list[tuple[Path, dict]]:
    out = []
    for p in sorted(TRAINING.glob("*.toml")):
        cfg = tomllib.loads(p.read_text())
        src = cfg.get("source", {})
        if src.get("kind") != "local":
            continue
        if src.get("spec") == f"spec/examples/{rid}.robot.json" or src.get("mjcf") == f"sim/{rid}/{rid}.xml":
            out.append((p, cfg))
    return out


def robots() -> list[str]:
    """Robots with a local spec, URDF and MJCF, plus those read from icarus."""
    ids = set(json.loads(ICARUS_LOCK.read_text())["robots"])
    for p in sorted((REPO / "spec" / "examples").glob("*.robot.json")):
        rid = p.name.removesuffix(".robot.json")
        if (REPO / "sim" / rid / f"{rid}.urdf").exists() and (REPO / "sim" / rid / f"{rid}.xml").exists():
            ids.add(rid)
    return sorted(ids)


def apply_allowances(findings: list[Finding], allowances: list[dict]) -> list[dict]:
    hits = [0] * len(allowances)
    for f in findings:
        for i, a in enumerate(allowances):
            if (re.fullmatch(a["robot"], f.robot) and re.fullmatch(a["code"], f.code)
                    and re.fullmatch(a.get("subject", ".*"), f.subject)):
                f.allowance = a
                hits[i] += 1
                break
    return [a for a, h in zip(allowances, hits) if h == 0]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("robots", nargs="*", help="robot ids (default: every robot with a spec, URDF and MJCF)")
    ap.add_argument("-v", "--verbose", action="store_true", help="also list allowed findings")
    ap.add_argument("--markdown", action="store_true", help="print every finding as a Markdown table")
    ap.add_argument("--no-allowances", action="store_true", help="ignore tools/consistency_allowances.toml")
    ap.add_argument("--icarus-from", type=Path, help="a local icarus clone (offline); its tag must match the lock")
    ap.add_argument("--local-models", action="store_true",
                    help="read every robot from Daedalus's own sim/ and spec/ copies instead of icarus")
    args = ap.parse_args()

    catalog = {a["id"]: a for a in json.loads((REPO / "actuators" / "catalog.json").read_text())["actuators"]}
    build = load_build()
    ids = args.robots or robots()
    findings: list[Finding] = []
    with tempfile.TemporaryDirectory() as tmp:
        remote = {} if args.local_models else fetch_icarus(
            args.icarus_from.expanduser() if args.icarus_from else None, Path(tmp))
        for rid in ids:
            findings += check_robot(rid, catalog, build, configs_for(rid), remote.get(rid))
    allowances = [] if args.no_allowances else tomllib.loads(ALLOWANCES.read_text()).get("allow", [])
    if args.robots:
        allowances = [a for a in allowances if any(re.fullmatch(a["robot"], r) for r in ids)]
    for a in allowances:
        if a.get("kind") not in ("expected", "known") or not a.get("reason"):
            print(f"allowance {a} needs kind = 'expected' or 'known' and a reason", file=sys.stderr)
            return 2
    unused = apply_allowances(findings, allowances)

    if args.markdown:
        print("| robot | check | subject | finding | status |")
        print("|---|---|---|---|---|")
        for f in findings:
            st = f"{f.allowance['kind']}: {f.allowance['reason']}" if f.allowance else "**new**"
            print(f"| {f.robot} | `{f.code}` | `{f.subject}` | {f.message.replace('|', '/')} | {st} |")
        return 0

    new = [f for f in findings if not f.allowance]
    known = [f for f in findings if f.allowance and f.allowance["kind"] == "known"]
    expected = [f for f in findings if f.allowance and f.allowance["kind"] == "expected"]
    print(f"checked {len(ids)} robots: {', '.join(ids)}")
    if args.verbose:
        for f in expected:
            print(f"  expected  {f.key()}: {f.message}  [{f.allowance['reason']}]")
    seen = set()
    for f in known:
        first = id(f.allowance) not in seen
        seen.add(id(f.allowance))
        print(f"  KNOWN     {f.key()}: {f.message}" + (f"\n              why: {f.allowance['reason']}" if first else ""))
    for f in new:
        print(f"  NEW       {f.key()}: {f.message}")
    for a in unused:
        print(f"  STALE ALLOWANCE  {a['robot']} {a['code']} {a.get('subject', '.*')}: matches nothing now; "
              "remove it from tools/consistency_allowances.toml")
    print(f"{len(new)} new, {len(known)} known mismatches, {len(expected)} expected differences, "
          f"{len(unused)} stale allowances")
    return 1 if new or unused else 0


if __name__ == "__main__":
    sys.exit(main())
