# /// script
# requires-python = ">=3.12"
# dependencies = ["cad[build123d,mujoco]==0.11.25", "trimesh>=4", "scipy", "numpy", "coacd==1.0.7"]
# ///
"""Generate URDF + MJCF + meshes for a Daedalus robot from its spec, the actuator catalog and its CAD module.

    uv run sim/build.py arm            # or bimanual, biped, all
    uv run sim/build.py biped --torque rated
    uv run sim/build.py humanoid_dynamic --jobs 6    # collision decomposition on 6 cores (same geometry, sooner)

Writes, for robot <id>:
    sim/<id>/<id>.urdf          links, joints, inertials, limits (ROS / RViz / MoveIt)
    sim/<id>/<id>.xml           MuJoCo robot (bodies, joints, position actuators, home key); no floor
    sim/<id>/scene.xml          includes <id>.xml and adds a floor and a light
    sim/<id>/meshes/<part>.stl        visual mesh, one per spec part, in its link's frame, metres
    sim/<id>/meshes/<part>_hull.stl   collision: the part's convex hull, or, for a concave part
    sim/<id>/meshes/<part>_c<k>.stl   (hull > CONCAVE_RATIO x its volume), a CoACD convex decomposition
    sim/<id>/build_report.json  links, masses vs estimates, actuator gains and limits, contact excludes

Never edit the generated files: change the spec, the CAD module, the catalog or the constants below, and rerun.

Model (all from the spec, spec 0.2 conventions):
  * Links are groups of parts joined by `fixed` joints. A link is named after its head part: the child of
    the moving joint that drives it, or the root part. Link frames are parallel to the robot root frame
    and sit on the driving joint's origin (the root link: the root-frame origin for a fixed base, the
    root part's bounding-box centre for a floating base). So every joint has rpy = 0 and its axis is the
    spec axis as given.
  * Mass per part: catalog `mass_kg` (actuator parts), else `parts[].mass_kg`, else `printed.grams`, else
    FALLBACK_DENSITY x CAD volume. Inertia: the part's exact CAD solid (OpenCascade), uniform density
    scaled to that mass, summed per link with the parallel-axis theorem.
  * Actuators: one MuJoCo position actuator per joint with a catalog `actuator`; force limited to the
    catalog peak torque (or rated, `--torque rated`).
  * Coupled joints: a joint with `mimic` {joint, ratio, offset} (spec units: deg / mm) follows its leader
    (MJCF joint equality, URDF mimic) and gets no actuator. Without `mimic`, a prismatic joint with no
    actuator and a driven prismatic sibling on the same parent part (a gripper's second finger) follows it 1:1.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import quoteattr

import numpy as np

REPO = Path(__file__).resolve().parents[1]
SIM = REPO / "sim"
ROBOTS = ("arm", "bimanual", "biped", "humanoid", "humanoid_expressive", "humanoid_expressive_parallel_ankle",
          "humanoid_dynamic")
FLOATING = {"biped", "biped_arms", "humanoid"}          # morphologies that are not bolted to the world

# ---- Modelling constants (documented in sim/README.md) ---------------------------------------
FALLBACK_DENSITY = 1240.0 * 0.5           # kg/m^3: PLA at ~50 % solid, for parts with no mass at all
VIS_TOL_MM, VIS_ANG = 0.2, 0.3            # visual tessellation (linear mm, angular rad)
COL_TOL_MM, COL_ANG = 1.0, 0.6            # coarser tessellation before taking the hull
CONCAVE_RATIO = 1.5                       # hull volume / part volume above which a part is decomposed
COACD = dict(threshold=0.05, max_convex_hull=12, seed=1)   # CoACD settings (seeded: same output each run)
# Finer passes, tried in turn on decomposed parts of bodies that touch in the built pose, before excluding
# the pair: a coarse piece can bulge past the real surface (exact CAD clear, pieces overlapping).
COACD_REFINE = (dict(threshold=0.03, max_convex_hull=24, seed=1), dict(threshold=0.02, max_convex_hull=32, seed=1))
KP_SATURATION_RAD = 0.1                   # position gain: kp = torque limit / this error (rad)
KP_SATURATION_M = 0.005                   # prismatic: kp = force limit / this error (m)
PINION_RADIUS_M = 0.010                   # gripper rack-and-pinion radius (assumed): force = torque / r
SERVO_GEAR_DEFAULT = 250.0                # hobby servos whose gear ratio the catalog does not state
ROTOR_MASS_FRACTION = 0.10                # rotor ~10 % of actuator mass ...
ROTOR_RADIUS_FRACTION = 0.30              # ... at ~30 % of its diameter (gyration radius)
DAMPING_FRACTION = 0.05                   # joint damping = this x peak torque / no-load speed
# Robots whose joint armature uses the catalog's published rotor inertia (x gear ratio^2) where there is one, instead of
# the mass-based estimate above. Opt-in per robot: the others keep the estimate they were built with.
PUBLISHED_ROTOR_INERTIA = {"humanoid_dynamic"}
# Robots whose sole touches the floor as a plain box. MuJoCo keeps the deepest vertex of a mesh and its neighbours as
# contact points; on a sole with rounded corners those can all lie on one small arc, and the robot rocks while standing.
FLAT_SOLES = {"humanoid_dynamic"}
FINGER_ARMATURE = 0.01                    # kg, an undriven slide that follows a driven one (mimic)
FINGER_DAMPING = 2.0                      # N*s/m, same


# ---------------------------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------------------------
def load_spec(robot_id: str) -> dict:
    return json.loads((REPO / "spec" / "examples" / f"{robot_id}.robot.json").read_text())


def load_catalog() -> dict[str, dict]:
    cat = json.loads((REPO / "actuators" / "catalog.json").read_text())
    return {a["id"]: a for a in cat["actuators"]}


def load_cad_parts(module_rel: str, robot_id: str = "") -> dict:
    """Import the CAD module and get its parts in the built pose: `<stem>_parts()` (a list of labelled shapes),
    else `build()` (a list, or a tuple whose first item has `.parts`). Returns {label: build123d shape}."""
    path = REPO / module_rel
    for p in (str(path.parent), str(REPO / "cad"), str(REPO)):
        if p not in sys.path:
            sys.path.insert(0, p)
    name = f"daedalus_cad_{path.stem}"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    fn = getattr(mod, f"{path.stem}_parts", None) or getattr(mod, "build", None)
    if fn is None:
        raise SystemExit(f"{module_rel} has neither {path.stem}_parts() nor build(); sim/build.py needs one")
    # a module that builds several variants offers parts_for(robot_id) (e.g. humanoid vs humanoid_expressive)
    got = mod.parts_for(robot_id) if hasattr(mod, "parts_for") else fn()
    if isinstance(got, tuple):
        got = got[0]
    shapes = getattr(got, "parts", got)
    parts = {}
    for shape in shapes:
        if not shape.label:
            raise SystemExit(f"{module_rel}: a part has no label")
        parts[shape.label] = shape
    return parts


# ---------------------------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------------------------
def solid_props(shape):
    """Volume (mm^3), centre of mass (mm) and inertia tensor about it (mm^5, unit density) of a CAD solid."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape.wrapped, props)
    c = props.CentreOfMass()
    m = props.MatrixOfInertia()
    tensor = np.array([[m.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)])
    return props.Mass(), np.array([c.X(), c.Y(), c.Z()]), tensor


def tessellate(shape, tol, ang):
    import trimesh

    verts, faces = shape.tessellate(tol, ang)
    v = np.array([[p.X, p.Y, p.Z] for p in verts], dtype=float)
    f = np.array(faces, dtype=np.int64)
    mesh = trimesh.Trimesh(v, f, process=True)
    return mesh


def collision_pieces(mesh, coacd_args=None) -> list:
    """Convex collision meshes for a part: its hull, or a CoACD decomposition when it is concave."""
    import coacd
    import trimesh

    hull = mesh.convex_hull
    if hull.volume <= CONCAVE_RATIO * mesh.volume:
        return [hull]
    coacd.set_log_level("error")
    out = coacd.run_coacd(coacd.Mesh(mesh.vertices, mesh.faces), **(coacd_args or COACD))
    return [trimesh.Trimesh(v, f).convex_hull for v, f in out]


def _pieces_job(job):
    """collision_pieces() of one part in a worker process; returns [(vertices, faces)]."""
    import trimesh

    vertices, faces, coacd_args = job
    pieces = collision_pieces(trimesh.Trimesh(vertices, faces, process=False), coacd_args)
    return [(np.asarray(p.vertices), np.asarray(p.faces)) for p in pieces]


def flatten_sole(mesh_dir: Path, stems: list[str]) -> str:
    """Replace a foot's lowest collision hull (the sole plate) with its bounding box. Returns that hull's stem."""
    import trimesh

    hulls = {s: trimesh.load(mesh_dir / f"{s}.stl") for s in stems}
    sole = min(hulls, key=lambda s: hulls[s].bounds[0][2])
    trimesh.creation.box(bounds=hulls[sole].bounds).export(mesh_dir / f"{sole}.stl")
    return sole


def bbox_center(shape) -> np.ndarray:
    bb = shape.bounding_box()
    return np.array([(bb.min.X + bb.max.X) / 2, (bb.min.Y + bb.max.Y) / 2, (bb.min.Z + bb.max.Z) / 2])


# ---------------------------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------------------------
@dataclass
class Part:
    label: str
    spec: dict
    mass: float = 0.0                      # kg
    mass_source: str = ""
    com: np.ndarray = None                 # m, root frame
    inertia: np.ndarray = None             # kg m^2 about com, root axes


@dataclass
class Link:
    name: str
    parts: list[str] = field(default_factory=list)
    origin: np.ndarray = None              # m, root frame (built pose)
    parent_joint: dict | None = None
    parent: str | None = None
    children: list[str] = field(default_factory=list)
    mass: float = 0.0
    com: np.ndarray = None                 # m, link frame
    inertia: np.ndarray = None             # kg m^2 about com


def part_mass(p: dict, catalog: dict, volume_mm3: float) -> tuple[float, str]:
    if p.get("actuator"):
        return float(catalog[p["actuator"]]["mass_kg"]), f"catalog {p['actuator']}"
    if "mass_kg" in p:
        return float(p["mass_kg"]), "spec mass_kg"
    if p.get("printed", {}).get("grams") is not None:
        return p["printed"]["grams"] / 1000.0, "spec printed.grams"
    return FALLBACK_DENSITY * volume_mm3 * 1e-9, f"density {FALLBACK_DENSITY:g} kg/m^3 x CAD volume"


def build_tree(spec: dict) -> tuple[dict[str, Link], str, dict[str, str]]:
    labels = [p["label"] for p in spec["parts"]]
    group = {l: l for l in labels}

    def find(x):
        while group[x] != x:
            group[x] = group[group[x]]
            x = group[x]
        return x

    for j in spec["joints"]:
        if j["type"] == "fixed":
            group[find(j["child"])] = find(j["parent"])

    moving = [j for j in spec["joints"] if j["type"] != "fixed"]
    driven_heads = {j["child"]: j for j in moving}
    members: dict[str, list[str]] = {}
    for l in labels:
        members.setdefault(find(l), []).append(l)

    links: dict[str, Link] = {}
    part_link: dict[str, str] = {}
    roots = []
    for _, ps in members.items():
        heads = [p for p in ps if p in driven_heads]
        if len(heads) > 1:
            raise SystemExit(f"parts {heads} are fixed together but each is driven by its own joint")
        if heads:
            name = heads[0]
        else:
            # The root: the part no fixed joint makes a child.
            fixed_children = {j["child"] for j in spec["joints"] if j["type"] == "fixed"}
            cands = [p for p in ps if p not in fixed_children]
            name = cands[0]
            roots.append(name)
        links[name] = Link(name, parts=ps)
        for p in ps:
            part_link[p] = name
    if len(roots) != 1:
        raise SystemExit(f"expected one root link, found {roots}")
    for j in moving:
        child, parent = part_link[j["child"]], part_link[j["parent"]]
        links[child].parent_joint = j
        links[child].parent = parent
        links[parent].children.append(child)
    return links, roots[0], part_link


def joint_order(links, root):
    out, stack = [], [root]
    while stack:
        n = stack.pop(0)
        out.append(n)
        stack[0:0] = links[n].children
    return out


@dataclass
class Drive:
    joint: str
    type: str
    actuator: str | None
    force_limit: float                     # N*m or N
    rated: float | None
    peak: float | None
    kp: float
    armature: float
    damping: float
    velocity: float                        # rad/s or m/s
    lower: float                           # rad or m
    upper: float
    mimic_of: str | None = None
    mimic_ratio: float = 1.0               # SI: follower = ratio * leader + offset (rad or m)
    mimic_offset: float = 0.0
    mimic_source: str = ""                 # "spec" (joint.mimic) or "inferred" (gripper finger pair)


def armature_of(a: dict, published: bool = False) -> float:
    gear = a.get("gear_ratio") or SERVO_GEAR_DEFAULT
    if published and a.get("rotor_inertia_kgm2"):
        return a["rotor_inertia_kgm2"] * gear * gear
    r = ROTOR_RADIUS_FRACTION * a["size_mm"]["diameter"] / 1000.0
    return 0.5 * ROTOR_MASS_FRACTION * a["mass_kg"] * r * r * gear * gear


def transmission_drives(t, spec, catalog, torque_mode):
    """Equivalent joint drives for an rsu_ankle transmission (engine/ankle/rsu.py).

    force limit: the smallest pure roll / pitch torque the two motors hold anywhere in the joint limits (conservative:
    the real limit varies with pose and couples the axes); velocity: the joint speed at which the busier motor
    reaches its rated speed, worst case; armature: rotor inertias reflected through the Jacobian at neutral.
    """
    sys.path.insert(0, str(REPO / "engine" / "ankle"))
    import rsu
    if t.get("type") != "rsu_ankle":
        raise SystemExit(f"transmission {t.get('name')}: type {t.get('type')} is not supported")
    ank = rsu.from_transmission(t)
    acts = [catalog[l["actuator"]] for l in t["legs"]]
    lim_m = [(a.get("rated_torque_nm") if torque_mode == "rated" and a.get("rated_torque_nm") else a["peak_torque_nm"])
             for a in acts]
    peak_m = [a["peak_torque_nm"] for a in acts]
    rated_m = [a.get("rated_torque_nm") or a["peak_torque_nm"] for a in acts]
    omega_m = [a.get("rated_speed_rpm", 60) * 2 * math.pi / 60 for a in acts]
    arm_m = [armature_of(a, spec.get("id") in PUBLISHED_ROTOR_INERTIA) for a in acts]
    joints = {j["name"]: j for j in spec["joints"]}
    names = [t["joints"]["roll"], t["joints"]["pitch"]]
    lims = [joints[n].get("limits_deg", (-30, 30)) for n in names]
    cap, cap_peak, cap_rated, vel = [math.inf] * 2, [math.inf] * 2, [math.inf] * 2, [math.inf] * 2
    for r, p in ank.grid(lims[0], lims[1], 5.0):
        for k, motor_nm in ((0, lim_m), (1, peak_m), (2, rated_m)):
            c = ank.axis_capacity(r, p, motor_nm)
            tgt = (cap, cap_peak, cap_rated)[k]
            for i in range(2):
                tgt[i] = min(tgt[i], c[i])
        J = ank.jacobian(r, p)
        for i in range(2):
            vel[i] = min(vel[i], min(omega_m[m] / abs(J[m][i]) for m in range(2) if abs(J[m][i]) > 1e-9))
    J0 = ank.jacobian(0.0, 0.0)
    out = {}
    label = f"{t['name']}: " + " + ".join(l["actuator"] for l in t["legs"])
    for i, n in enumerate(names):
        j = joints[n]
        lo, hi = (math.radians(v) for v in j.get("limits_deg", (-180, 180)))
        armature = sum(arm_m[m] * J0[m][i] ** 2 for m in range(2))
        out[n] = Drive(n, "revolute", label, cap[i], cap_rated[i], cap_peak[i], kp=cap[i] / KP_SATURATION_RAD,
                       armature=armature, damping=DAMPING_FRACTION * cap_peak[i] / vel[i], velocity=vel[i],
                       lower=lo, upper=hi)
    return out


def make_drives(spec, catalog, torque_mode):
    drives: dict[str, Drive] = {}
    moving = [j for j in spec["joints"] if j["type"] != "fixed"]
    for j in moving:
        a = catalog.get(j.get("actuator")) if j.get("actuator") else None
        if j["type"] == "revolute":
            lo, hi = (math.radians(v) for v in j.get("limits_deg", (-180, 180)))
        else:
            lo, hi = (v / 1000.0 for v in j.get("limits_mm", (0, 0)))
        if a is None:
            drives[j["name"]] = Drive(j["name"], j["type"], None, 0.0, None, None, 0.0,
                                      FINGER_ARMATURE if j["type"] == "prismatic" else 0.001,
                                      FINGER_DAMPING if j["type"] == "prismatic" else 0.01, 0.0, lo, hi)
            continue
        peak = a.get("peak_torque_nm")
        rated = a.get("rated_torque_nm")
        limit = (rated if torque_mode == "rated" and rated else peak)
        omega = a.get("rated_speed_rpm", 60) * 2 * math.pi / 60
        if j["type"] == "revolute":
            drives[j["name"]] = Drive(j["name"], "revolute", a["id"], limit, rated, peak,
                                      kp=limit / KP_SATURATION_RAD,
                                      armature=armature_of(a, spec.get("id") in PUBLISHED_ROTOR_INERTIA),
                                      damping=DAMPING_FRACTION * peak / omega, velocity=omega, lower=lo, upper=hi)
        else:
            force = limit / PINION_RADIUS_M
            r2 = PINION_RADIUS_M ** 2       # rotary armature and damping reflected through the pinion
            drives[j["name"]] = Drive(j["name"], "prismatic", a["id"], force, rated, peak,
                                      kp=force / KP_SATURATION_M, armature=armature_of(a) / r2,
                                      damping=DAMPING_FRACTION * peak / omega / r2,
                                      velocity=omega * PINION_RADIUS_M, lower=lo, upper=hi)
    # Coupled joints, from the contract: joint.mimic = {joint, ratio, offset}, in the spec's units
    # (deg for revolute, mm for prismatic): follower = ratio * leader + offset. A follower gets no actuator.
    unit = {"revolute": math.pi / 180, "prismatic": 0.001}
    types = {j["name"]: j["type"] for j in moving}
    for j in moving:
        mim = j.get("mimic")
        if not mim:
            continue
        if mim["joint"] not in drives:
            raise SystemExit(f"joint {j['name']}: mimic leader {mim['joint']!r} is not a moving joint")
        d = drives[j["name"]]
        if d.actuator:
            print(f"warning: {j['name']} mimics {mim['joint']} and names an actuator; the actuator is dropped")
            d.actuator = None
        d.mimic_of, d.mimic_source = mim["joint"], "spec"
        d.mimic_ratio = mim["ratio"] * unit[j["type"]] / unit[types[mim["joint"]]]
        d.mimic_offset = mim.get("offset", 0.0) * unit[j["type"]]
        lead = drives[mim["joint"]]
        if lead.type == d.type:
            d.armature, d.damping = lead.armature, lead.damping
    # Joints driven through a linkage (spec `transmissions`, Wave 4): the tree keeps the joints; each gets a drive
    # whose limits are what the motors deliver through the linkage, everywhere in the joint limits.
    for t in spec.get("transmissions", []) or []:
        for name, d in transmission_drives(t, spec, catalog, torque_mode).items():
            drives[name] = d
    # Fallback for specs without joint.mimic: an undriven prismatic joint follows a driven prismatic
    # sibling on the same parent part 1:1 (the second finger of a one-servo gripper).
    for j in moving:
        d = drives[j["name"]]
        if d.actuator is None and d.mimic_of is None and j["type"] == "prismatic":
            sib = [k for k in moving if k is not j and k["type"] == "prismatic" and k["parent"] == j["parent"]
                   and drives[k["name"]].actuator]
            if sib:
                d.mimic_of, d.mimic_source = sib[0]["name"], "inferred"
                lead = drives[d.mimic_of]
                d.armature, d.damping = lead.armature, lead.damping
    return drives


# ---------------------------------------------------------------------------------------------
# Writers
# ---------------------------------------------------------------------------------------------
def f(x, nd=6):
    s = f"{x:.{nd}g}"
    return "0" if s in ("-0", "0") else s


def vec(v, nd=6):
    return " ".join(f(x, nd) for x in v)


def write_urdf(robot_id, links, order, drives, col, out: Path):
    L = [f'<?xml version="1.0"?>',
         f"<!-- Generated by sim/build.py from spec/examples/{robot_id}.robot.json: do not edit. -->",
         f'<robot name="{robot_id}">']
    for name in order:
        k = links[name]
        I = k.inertia
        L += [f'  <link name="{name}">',
              f'    <inertial><origin xyz="{vec(k.com)}" rpy="0 0 0"/><mass value="{f(k.mass)}"/>'
              f'<inertia ixx="{f(I[0,0])}" ixy="{f(I[0,1])}" ixz="{f(I[0,2])}" iyy="{f(I[1,1])}" '
              f'iyz="{f(I[1,2])}" izz="{f(I[2,2])}"/></inertial>']
        for p in k.parts:
            L.append(f'    <visual name="{p}"><geometry><mesh filename="meshes/{p}.stl"/></geometry></visual>')
        for p in k.parts:
            for c in col[p]:
                L.append(f'    <collision name="{c}"><geometry><mesh filename="meshes/{c}.stl"/></geometry></collision>')
        L.append("  </link>")
    for name in order:
        k = links[name]
        j = k.parent_joint
        if j is None:
            continue
        d = drives[j["name"]]
        xyz = k.origin - links[k.parent].origin
        jt = "revolute" if j["type"] == "revolute" else "prismatic"
        effort = d.force_limit if d.actuator else (drives[d.mimic_of].force_limit if d.mimic_of else 0)
        vel = d.velocity if d.actuator else (drives[d.mimic_of].velocity if d.mimic_of else 0)
        L += [f'  <joint name="{j["name"]}" type="{jt}">',
              f'    <parent link="{k.parent}"/><child link="{name}"/>',
              f'    <origin xyz="{vec(xyz)}" rpy="0 0 0"/><axis xyz="{vec(j["axis"])}"/>',
              f'    <limit lower="{f(d.lower)}" upper="{f(d.upper)}" effort="{f(effort)}" velocity="{f(vel)}"/>',
              f'    <dynamics damping="{f(d.damping)}"/>']
        if d.mimic_of:
            L.append(f'    <mimic joint="{d.mimic_of}" multiplier="{f(d.mimic_ratio)}" offset="{f(d.mimic_offset)}"/>')
        L.append("  </joint>")
    L.append("</robot>")
    out.write_text("\n".join(L) + "\n")


def write_mjcf(robot_id, links, order, root, drives, floating, excludes, col, out: Path):
    ind = "  "
    L = [f'<!-- Generated by sim/build.py from spec/examples/{robot_id}.robot.json: do not edit.',
         f'     Robot only (no floor): load scene.xml for a world. Units: m, kg, rad, N, N*m. -->',
         f'<mujoco model="{robot_id}">',
         f'{ind}<compiler angle="radian" meshdir="meshes" autolimits="true"/>',
         f'{ind}<option timestep="0.002" integrator="implicitfast"'
         + ('/>' if floating else ' cone="elliptic" impratio="10"/>'),   # manipulators: MuJoCo guide
         f'{ind}<default>',
         f'{ind*2}<default class="{robot_id}">',
         f'{ind*3}<geom friction="1.0 0.005 0.0001" solref="0.005 1"/>',
         f'{ind*3}<default class="visual"><geom type="mesh" contype="0" conaffinity="0" group="2" density="0"/></default>',
         f'{ind*3}<default class="collision"><geom type="mesh" group="3" density="0"/></default>',
         f'{ind*2}</default>',
         f'{ind}</default>',
         f'{ind}<asset>']
    for name in order:
        for p in links[name].parts:
            L.append(f'{ind*2}<mesh name="{p}" file="{p}.stl"/>')
            for c in col[p]:
                L.append(f'{ind*2}<mesh name="{c}" file="{c}.stl"/>')
    L += [f'{ind}</asset>', f'{ind}<worldbody>']

    def body(name, depth):
        k = links[name]
        pad = ind * depth
        pos = k.origin if k.parent is None else k.origin - links[k.parent].origin
        cls = f' childclass="{robot_id}"' if k.parent is None else ""
        out = [f'{pad}<body name="{name}" pos="{vec(pos)}"{cls}>']
        if k.parent is None and floating:
            out.append(f'{pad}{ind}<freejoint name="root"/>')
        j = k.parent_joint
        if j is not None:
            d = drives[j["name"]]
            jt = "hinge" if j["type"] == "revolute" else "slide"
            frc = f' actuatorfrcrange="{f(-d.force_limit)} {f(d.force_limit)}"' if d.actuator else ""
            out.append(f'{pad}{ind}<joint name="{j["name"]}" type="{jt}" axis="{vec(j["axis"])}" '
                       f'range="{f(d.lower)} {f(d.upper)}" armature="{f(d.armature)}" damping="{f(d.damping)}"{frc}/>')
        I = k.inertia
        out.append(f'{pad}{ind}<inertial pos="{vec(k.com)}" mass="{f(k.mass)}" '
                   f'fullinertia="{f(I[0,0])} {f(I[1,1])} {f(I[2,2])} {f(I[0,1])} {f(I[0,2])} {f(I[1,2])}"/>')
        for p in k.parts:
            out.append(f'{pad}{ind}<geom name="{p}_visual" class="visual" mesh="{p}"/>')
        for p in k.parts:
            for c in col[p]:
                name = p if len(col[p]) == 1 else c      # a single hull keeps the part's label as geom name
                out.append(f'{pad}{ind}<geom name="{name}" class="collision" mesh="{c}"/>')
        for c in k.children:
            out += body(c, depth + 1)
        out.append(f"{pad}</body>")
        return out

    L += body(root, 2)
    L.append(f"{ind}</worldbody>")
    if excludes:
        L.append(f"{ind}<contact>")
        for a, b in excludes:
            L.append(f'{ind*2}<exclude body1="{a}" body2="{b}"/>')
        L.append(f"{ind}</contact>")
    mimics = [d for d in drives.values() if d.mimic_of]
    if mimics:
        L.append(f"{ind}<equality>")
        for d in mimics:
            L.append(f'{ind*2}<joint joint1="{d.joint}" joint2="{d.mimic_of}" '
                     f'polycoef="{f(d.mimic_offset)} {f(d.mimic_ratio)} 0 0 0"/>')
        L.append(f"{ind}</equality>")
    L.append(f"{ind}<actuator>")
    for name in order:
        j = links[name].parent_joint
        if j is None or not drives[j["name"]].actuator:
            continue
        d = drives[j["name"]]
        L.append(f'{ind*2}<position name="{d.joint}" joint="{d.joint}" kp="{f(d.kp)}" dampratio="1" '
                 f'ctrlrange="{f(d.lower)} {f(d.upper)}" forcerange="{f(-d.force_limit)} {f(d.force_limit)}"/>')
    L.append(f"{ind}</actuator>")
    # Home: the built pose (every joint 0).
    if floating:
        r = links[root].origin
        nq_rest = sum(1 for n in order if links[n].parent_joint)
        qpos = list(r) + [1, 0, 0, 0] + [0] * nq_rest
        L.append(f'{ind}<keyframe><key name="home" qpos="{vec(qpos)}"/></keyframe>')
    else:
        L.append(f'{ind}<keyframe><key name="home" qpos="{vec([0] * sum(1 for n in order if links[n].parent_joint))}"/></keyframe>')
    L.append("</mujoco>")
    out.write_text("\n".join(L) + "\n")


def write_scene(robot_id, out: Path, floating: bool = False):
    # Legged robots: elliptic cone + noslip in the scene only. Without them, standing feet creep ~30 mm in 13 s on
    # MuJoCo's default soft contacts. Not in <robot>.xml: training/locomotion loads that file into MJX, which has no
    # noslip solver. (Manipulators already get cone/impratio in their own file.)
    legs = '\n  <option cone="elliptic" impratio="10" noslip_iterations="3"/>' if floating else ""
    out.write_text(f"""<!-- Generated by sim/build.py: a flat floor and a light around {robot_id}.xml. -->
<mujoco model="{robot_id}_scene">
  <include file="{robot_id}.xml"/>{legs}
  <statistic center="0 0 0.3" extent="1"/>
  <visual><headlight diffuse="0.6 0.6 0.6" ambient="0.3 0.3 0.3" specular="0 0 0"/><global azimuth="150" elevation="-20"/></visual>
  <asset>
    <texture type="skybox" builtin="gradient" rgb1="0.3 0.5 0.7" rgb2="0 0 0" width="512" height="3072"/>
    <texture type="2d" name="groundplane" builtin="checker" mark="edge" rgb1="0.2 0.3 0.4" rgb2="0.1 0.2 0.3" markrgb="0.8 0.8 0.8" width="300" height="300"/>
    <material name="groundplane" texture="groundplane" texuniform="true" texrepeat="5 5" reflectance="0.2"/>
  </asset>
  <worldbody>
    <light pos="0 0 2.5" dir="0 0 -1" directional="true"/>
    <geom name="floor" size="0 0 0.05" type="plane" material="groundplane" friction="1.0 0.005 0.0001"/>
  </worldbody>
</mujoco>
""")


# ---------------------------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------------------------
def contacts_in_built_pose(scene: Path):
    import mujoco

    m = mujoco.MjModel.from_xml_path(str(scene))
    d = mujoco.MjData(m)
    mujoco.mj_resetDataKeyframe(m, d, 0)
    mujoco.mj_forward(m, d)
    pairs = set()
    for c in d.contact[: d.ncon]:
        b1, b2 = m.geom_bodyid[c.geom1], m.geom_bodyid[c.geom2]
        if b1 == 0 or b2 == 0:
            continue
        n1, n2 = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, b1), mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, b2)
        pairs.add(tuple(sorted((n1, n2))))
    return sorted(pairs)


def build(robot_id: str, torque_mode: str = "peak", jobs: int = 1) -> dict:
    spec = load_spec(robot_id)
    catalog = load_catalog()
    floating = spec["morphology"] in FLOATING
    out_dir = SIM / robot_id
    mesh_dir = out_dir / "meshes"
    mesh_dir.mkdir(parents=True, exist_ok=True)
    for old in mesh_dir.glob("*.stl"):
        old.unlink()

    print(f"[{robot_id}] CAD {spec['assets']['cad_module']}")
    shapes = load_cad_parts(spec["assets"]["cad_module"], robot_id)
    labels = [p["label"] for p in spec["parts"]]
    missing = [l for l in labels if l not in shapes]
    extra = [l for l in shapes if l not in labels]
    if missing:
        raise SystemExit(f"[{robot_id}] spec parts missing from CAD: {missing}")
    warnings = [f"CAD parts not in the spec (ignored): {extra}"] if extra else []

    links, root, part_link = build_tree(spec)
    order = joint_order(links, root)
    drives = make_drives(spec, catalog, torque_mode)

    # Link origins (mm -> m).
    for name, k in links.items():
        if k.parent_joint is not None:
            k.origin = np.array(k.parent_joint["origin_mm"], float) / 1000.0
        elif floating:
            k.origin = bbox_center(shapes[name]) / 1000.0
        else:
            k.origin = np.zeros(3)

    # Parts: mass, inertia, meshes.
    parts: dict[str, Part] = {}
    col: dict[str, list[str]] = {}             # part label -> collision mesh stems
    coacd_used: dict[str, dict] = {}           # decomposed part label -> CoACD settings used

    def decompose(labels, coacd_args=None):
        """{label: collision pieces}, worked out on `jobs` processes."""
        import trimesh
        from concurrent.futures import ProcessPoolExecutor
        from multiprocessing import get_context

        todo = []
        for l in labels:
            # Visual mesh first, as the one-process path does: the CAD kernel keeps a part's finer triangulation and
            # reuses it for the coarser request, so the order decides the collision mesh.
            tessellate(shapes[l], VIS_TOL_MM, VIS_ANG)
            mesh = tessellate(shapes[l], COL_TOL_MM, COL_ANG)
            todo.append((np.asarray(mesh.vertices), np.asarray(mesh.faces), coacd_args))
        with ProcessPoolExecutor(jobs, mp_context=get_context("spawn")) as pool:
            done = list(pool.map(_pieces_job, todo))
        return {l: [trimesh.Trimesh(v, f, process=False) for v, f in ps] for l, ps in zip(labels, done)}

    def export_collision(label, coacd_args=None, pieces=None):
        for old in col.get(label, []):
            (mesh_dir / f"{old}.stl").unlink(missing_ok=True)
        origin = links[part_link[label]].origin * 1000.0
        if pieces is None:
            pieces = collision_pieces(tessellate(shapes[label], COL_TOL_MM, COL_ANG), coacd_args)
        col[label] = []
        for k, piece in enumerate(pieces):
            piece.apply_translation(-origin)
            piece.apply_scale(0.001)
            stem = f"{label}_hull" if len(pieces) == 1 else f"{label}_c{k}"
            piece.export(mesh_dir / f"{stem}.stl")
            col[label].append(stem)
        if len(pieces) > 1:
            coacd_used[label] = coacd_args or COACD

    ready = decompose(labels) if jobs > 1 else {}
    for p in spec["parts"]:
        shape = shapes[p["label"]]
        vol, com_mm, tensor = solid_props(shape)
        mass, src = part_mass(p, catalog, vol)
        rho = mass / vol                           # kg / mm^3
        parts[p["label"]] = Part(p["label"], p, mass, src, com_mm / 1000.0, tensor * rho * 1e-6)
        origin_mm = links[part_link[p["label"]]].origin * 1000.0
        vis = tessellate(shape, VIS_TOL_MM, VIS_ANG)
        vis.apply_translation(-origin_mm)
        vis.apply_scale(0.001)
        vis.export(mesh_dir / f"{p['label']}.stl")
        export_collision(p["label"], pieces=ready.get(p["label"]))

    # Link inertials.
    for name, k in links.items():
        ps = [parts[l] for l in k.parts]
        m = sum(p.mass for p in ps)
        c = sum(p.mass * p.com for p in ps) / m
        I = np.zeros((3, 3))
        for p in ps:
            d = p.com - c
            I += p.inertia + p.mass * (d @ d * np.eye(3) - np.outer(d, d))
        k.mass, k.com, k.inertia = m, c - k.origin, (I + I.T) / 2

    urdf = out_dir / f"{robot_id}.urdf"
    mjcf = out_dir / f"{robot_id}.xml"
    scene = out_dir / "scene.xml"
    write_scene(robot_id, scene, floating)
    write_mjcf(robot_id, links, order, root, drives, floating, [], col, mjcf)
    # Bodies touching in the built pose (beyond parent/child, which MuJoCo skips) would fight from the first
    # step. First refine the decomposition of their concave parts; exclude the pairs still touching.
    excludes = contacts_in_built_pose(scene)
    for args in COACD_REFINE:
        refine = sorted({l for pair in excludes for b in pair for l in links[b].parts if l in coacd_used})
        if not refine:
            break
        print(f"[{robot_id}] bodies touching in the built pose: {excludes}; refining {refine}")
        ready = decompose(refine, args) if jobs > 1 else {}
        for l in refine:
            export_collision(l, args, ready.get(l))
        write_mjcf(robot_id, links, order, root, drives, floating, [], col, mjcf)
        excludes = contacts_in_built_pose(scene)
    write_urdf(robot_id, links, order, drives, col, urdf)
    if excludes:
        write_mjcf(robot_id, links, order, root, drives, floating, excludes, col, mjcf)
        left = contacts_in_built_pose(scene)
        if left:
            warnings.append(f"contacts left in the built pose after excludes: {left}")

    soles = []
    if robot_id in FLAT_SOLES:
        soles = [flatten_sole(mesh_dir, stems) for l, stems in col.items() if l.startswith("foot_")]
        new = sorted(set(map(tuple, contacts_in_built_pose(scene))) - set(map(tuple, excludes)))
        if new:
            warnings.append(f"contacts in the built pose after flattening the soles: {new}")

    total = sum(p.mass for p in parts.values())
    act_mass = sum(p.mass for p in parts.values() if p.spec.get("actuator"))
    est = spec.get("estimates", {})
    report = {
        "robot": robot_id,
        "floating_base": floating,
        "torque_limit": torque_mode,
        "files": {"urdf": str(urdf.relative_to(REPO)), "mjcf": str(mjcf.relative_to(REPO)),
                  "scene": str(scene.relative_to(REPO)), "meshes": str(mesh_dir.relative_to(REPO))},
        "mass": {
            "total_kg": round(total, 4),
            "actuator_kg": round(act_mass, 4),
            "spec_estimate_total_kg": est.get("total_mass_kg"),
            "spec_estimate_actuator_kg": est.get("actuator_mass_kg"),
            "spec_mass_budget_kg": spec["requirements"].get("mass_budget_kg"),
        },
        "links": {n: {"parts": links[n].parts, "mass_kg": round(links[n].mass, 4),
                      "parent": links[n].parent,
                      "joint": links[n].parent_joint["name"] if links[n].parent_joint else None} for n in order},
        "parts": {l: {"mass_kg": round(p.mass, 4), "source": p.mass_source} for l, p in parts.items()},
        "drives": {n: {"type": d.type, "actuator": d.actuator, "force_limit": round(d.force_limit, 4),
                       "rated": d.rated, "peak": d.peak, "kp": round(d.kp, 4), "kv": "dampratio 1",
                       "armature": round(d.armature, 6), "damping": round(d.damping, 5),
                       "velocity": round(d.velocity, 4), "range": [round(d.lower, 5), round(d.upper, 5)],
                       "mimic_of": d.mimic_of, "mimic_ratio": d.mimic_ratio if d.mimic_of else None,
                       "mimic_offset": d.mimic_offset if d.mimic_of else None,
                       "mimic_source": d.mimic_source or None} for n, d in drives.items()},
        "collision_meshes": {l: len(c) for l, c in col.items()},
        "coacd_refined": {l: a["threshold"] for l, a in coacd_used.items() if a is not COACD},
        "contact_excludes": excludes,
        "warnings": warnings,
    }
    if soles:
        report["flat_soles"] = soles
    (out_dir / "build_report.json").write_text(json.dumps(report, indent=2) + "\n")
    e = f" (spec estimate {est['total_mass_kg']} kg)" if est.get("total_mass_kg") else " (no spec estimate)"
    print(f"[{robot_id}] {len(links)} links, {len(drives)} joints, {len(parts)} parts, mass {total:.3f} kg{e}")
    print(f"[{robot_id}] wrote {urdf.relative_to(REPO)}, {mjcf.relative_to(REPO)}, {scene.relative_to(REPO)}")
    for w in warnings:
        print(f"[{robot_id}] warning: {w}")
    if excludes:
        print(f"[{robot_id}] excluded {len(excludes)} body pairs touching in the built pose")
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("robot", help=f"robot id ({', '.join(ROBOTS)}) or 'all'")
    ap.add_argument("--torque", choices=("peak", "rated"), default="peak",
                    help="actuator force limit from the catalog (default: peak)")
    ap.add_argument("--jobs", type=int, default=1, help="processes for the collision decomposition (default: 1)")
    a = ap.parse_args()
    for r in (ROBOTS if a.robot == "all" else (a.robot,)):
        build(r, a.torque, a.jobs)


if __name__ == "__main__":
    main()
