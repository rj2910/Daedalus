"""Daedalus biped: a pelvis and two 6-joint legs (hip yaw, hip roll, hip pitch, knee, ankle pitch, ankle roll) with feet.

Every joint is a MyActuator proxy cylinder (catalog diameter and length, `cad_fidelity: "proxy"` in the spec)
whose case is bolted to the parent link; the child link is a U-yoke straddling the actuator's two faces, so
each joint turns on its actuator's axis. Brackets are pocketed plates (machined 6061 or printed PA-CF); thigh
and shank are box beams with lightening windows (printed PA-CF).

Frame: +X forward, +Y left, +Z up, sole on z = 0, built standing straight (every joint at 0). Joint signs
(right-hand rule about the axis): hip/knee/ankle pitch about +Y, so knee + flexes, hip - swings the leg
forward, ankle - lifts the toe; roll about +X, so + moves the foot towards +Y; yaw about +Z.
Units: millimetres, degrees.

    cad run cad/templates/biped.py
    cad model export <id> portal/public/models/biped.glb

Per-joint actuator overrides (e.g. a heavier robot on the same legs):

    biped_parts(actuators={"hip_roll": "myactuator-rh-25", "ankle_pitch": "myactuator-x10-200"})

Any catalog id works: diameters and lengths come from actuators/catalog.json, and every bracket, yoke, clearance and
axis height is derived from them (`geometry()`). Joints not named keep `ACTUATOR`'s choice. A larger ankle raises the
whole leg (thigh and shank lengths stay fixed), so read heights from `geometry(...)` rather than the module constants,
which describe the default legs only.

Parallel ankle (`ankle="parallel"`, Wave 4 prototype): an RSU ankle after Cervettini, Mauceri et al. (Humanoids 2025,
arXiv:2509.16469). The foot hangs on a passive universal joint (a cross: `ankle_pitch` about Y on the shank, then
`ankle_roll` about X on the foot, both through one point U0). Two motors (`ankle_a` above, `ankle_b` below, axes
along Y) sit in the shank; each turns a crank whose tip drives a rod down to a ball stud on the foot. Motor a's rod
runs outboard, motor b's inboard, so the two rods straddle the shank. Both motors share pitch and roll. The knee
stays at L_SHANK_PARALLEL above U0 (the humanoid's serial knee height), so everything above the knee is unchanged.
Kinematics, Jacobian and torque mapping: engine/ankle/rsu.py. In the CAD the crank joints (`ankle_a_*`, `ankle_b_*`)
and the rod joints (`ankle_rod_*`) are revolutes set from the IK at each named pose (`linkage_angles`); each rod
swings in its crank's plane, which is exact for pitch and leaves a small roll error at the rod's foot end.

    biped_parts(ankle="parallel")                            # default leg actuators, two X8-120 at the ankle
    biped_parts(actuators=HUMANOID_ACTUATORS_PARALLEL, ankle="parallel")

Dynamic legs (`leg_geom=LEG_GEOMETRY_DYNAMIC`, Wave 5; parallel ankle only): leg geometry parameters, all opt-in. Thigh
and shank length, and the staggered ankle-motor layout (motor a low, just behind the ankle line, with its crank pointing
forward; motor b higher, in front of it, with its crank pointing back; both ball studs ahead of the ankle). Numbers from
tools/feasibility/layout_search.py (CANDIDATE), which replaced the first layout (V0 there). `leg_geom=None` leaves every other leg exactly as it was.

    biped_parts(HUMANOID_ACTUATORS_DYNAMIC, "parallel", LEG_GEOMETRY_DYNAMIC)
"""
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import build123d as bd
from cad import model
from cad.build123d import configuration_sequence, free, mechanism_state

_ANKLE_LIB = Path(__file__).resolve().parents[2] / "engine" / "ankle"
if str(_ANKLE_LIB) not in sys.path:
    sys.path.insert(0, str(_ANKLE_LIB))
import rsu  # noqa: E402  (pure-Python RSU kinematics)

# ---- Proportions (mm) -------------------------------------------------------------------------
HIP_Y = 110.0        # half the distance between the two legs' centre planes
L_THIGH = 200.0      # hip pitch axis -> knee axis
L_SHANK = 200.0      # knee axis -> ankle pitch axis
FOOT_L, FOOT_W, FOOT_T = 220.0, 110.0, 12.0
FOOT_X = -25.0       # foot centre relative to the ankle axis: under the centre of mass (x = -30 mm standing)
GAP = 1.0            # running clearance between a yoke and the actuator it straddles
PLATE = 8.0          # yoke / bracket plate thickness
BEAM_X = 50.0        # thigh / shank beam depth (fore-aft)

# ---- Actuators: catalog id -> (diameter, length) from actuators/catalog.json ------------------
_CATALOG_PATH = Path(__file__).resolve().parents[2] / "actuators" / "catalog.json"
CATALOG = {a["id"]: (float(a["size_mm"]["diameter"]), float(a["size_mm"]["length"]))
           for a in json.loads(_CATALOG_PATH.read_text())["actuators"] if "size_mm" in a}
ACTUATOR = {  # default choice per joint (the plain biped)
    "hip_yaw": "myactuator-x10-200",
    "hip_roll": "myactuator-x10-200",
    "hip_pitch": "myactuator-x10-200",
    "knee": "myactuator-x10-200",
    "ankle_pitch": "myactuator-x8-120",
    "ankle_roll": "myactuator-x6-60",
}

# Joint limits (deg) for the LEFT leg; the right leg mirrors roll and yaw.
LIMITS = {
    "hip_yaw": (-30, 30),
    "hip_roll": (-25, 45),
    "hip_pitch": (-110, 30),
    "knee": (0, 135),
    "ankle_pitch": (-40, 40),
    "ankle_roll": (-25, 25),
}

C_STRUCT = "#1C2429"
C_LINK = "#DCE6EA"
C_MOTOR = "#2BA9BF"


HIP_ROLL_SETBACK = 8.0  # extra room so the thigh can swing back 30 deg under the roll bridge

# ---- Parallel (RSU) ankle --------------------------------------------------------------------
PARALLEL_ACTUATOR = {k: v for k, v in ACTUATOR.items() if k not in ("ankle_pitch", "ankle_roll")}
PARALLEL_ACTUATOR.update({"ankle_a": "myactuator-x8-120", "ankle_b": "myactuator-x8-120"})
ANKLE_U_H = 40.0          # universal-joint centre U0 above the sole's top face
L_SHANK_PARALLEL = 331.0  # knee axis -> U0: knee at 383 mm, as the humanoid's serial legs
CRANK = 75.0              # crank length = fore-aft offset of the rod's foot end (pitch lever 1:1)
ROD_Z = -10.0             # rod's foot end (ball stud centre) relative to U0
ROD_R = 4.0               # rod radius
CROSS = 12.0              # half-size of the universal joint's centre block
PIN_R = 6.0               # cross pin radius
SHANK_FORK_Y = (21.0, 29.0)   # |y| of the shank's fork plates (pitch pin), from the leg's centre plane
FOOT_FORK_X = (14.0, 22.0)    # |x| of the foot's fork plates (roll pin)
KNEE_FLANGE_R = 38.0      # parallel ankle: the shank's knee yoke discs (output-flange size), clear of crank a
C_LINKAGE = "#8A99A3"

# ---- Dynamic legs (Wave 5, opt-in: leg_geom=...) ------------------------------------------------
# Ankle motors per leg: axis (x, z) relative to U0, crank length, crank direction (+1 forward, -1 back), crank angle
# above horizontal in the built pose, and the ball stud's x on the foot. Motor a drives outboard, b inboard.
LEG_GEOMETRY_DYNAMIC = {
    "thigh": 200.0,           # hip pitch axis -> knee axis
    "shank": 275.0,           # knee axis -> U0
    "ankle_layout": "staggered",
    "motors": {
        "a": {"x": -22.3, "z": 102.2, "crank": 63.0, "dir": 1, "angle": 15.1, "stud_x": 73.7},
        "b": {"x": 79.8, "z": 146.9, "crank": 56.8, "dir": -1, "angle": 3.6, "stud_x": 51.0},
    },
    "rod_y": 58.75,           # rod planes |y| from the leg's centre plane (the X12-320 knee allows >= 56.5)
    "knee_flange_r": 42.0,    # X12-320 output flange: PCD 72 + M5 heads
    "limits": {"knee": (0, 110)},   # motor a meets the hip-roll bracket at 112 with the hip straight (CAD)
}


def actuators_for(overrides=None, ankle="serial"):
    """The joint -> catalog id map: ACTUATOR (or PARALLEL_ACTUATOR) with `overrides` applied. Unknown joints or ids raise."""
    ids = dict(PARALLEL_ACTUATOR if ankle == "parallel" else ACTUATOR)
    for joint, aid in (overrides or {}).items():
        if joint not in ids:
            raise KeyError(f"unknown joint {joint!r}; joints are {sorted(ids)}")
        if aid not in CATALOG:
            raise KeyError(f"actuator {aid!r} is not in {_CATALOG_PATH.name} (or has no size_mm)")
        ids[joint] = aid
    return ids


def geometry(actuators=None, ankle="serial", leg_geom=None):
    """Every actuator-dependent size and axis position, for a joint -> catalog id map (overrides of ACTUATOR).

    leg_geom: optional leg geometry parameters (keys of LEG_GEOMETRY_DYNAMIC; parallel ankle only)."""
    if ankle not in ("serial", "parallel"):
        raise ValueError(f"ankle must be 'serial' or 'parallel', not {ankle!r}")
    lg = leg_geom or {}
    if lg and (ankle != "parallel" or lg.get("ankle_layout") != "staggered"):
        raise ValueError("leg_geom needs ankle='parallel' and ankle_layout 'staggered'")
    ids = actuators_for(actuators, ankle)
    g = SimpleNamespace(ids=ids, ankle=ankle, layout=lg.get("ankle_layout", "stacked"), limits=lg.get("limits", {}))
    g.r = lambda joint: CATALOG[ids[joint]][0] / 2
    g.len = lambda joint: CATALOG[ids[joint]][1]
    _r, _len = g.r, g.len
    # Heights of each axis (sole at z = 0). Each stack leaves GAP+ between moving parts.
    if g.layout == "staggered":
        g.Z_ANKLE = g.Z_ANKLE_ROLL = FOOT_T + ANKLE_U_H          # both cross axes through U0
        g.Z_KNEE = g.Z_ANKLE + lg["shank"]
        g.MOTORS = lg["motors"]
        g.H_A, g.H_B = g.MOTORS["a"]["z"], g.MOTORS["b"]["z"]
        g.KNEE_FLANGE_R = lg["knee_flange_r"]
        g.LEN_M = max(_len("ankle_a"), _len("ankle_b"))
        g.ROD_Y = lg["rod_y"]
        g.CRANK_IN = g.ROD_Y - (PLATE + GAP + ROD_R)
        if g.CRANK_IN < max(g.LEN_M, _len("knee")) / 2 + GAP:
            raise ValueError(f"rod_y {g.ROD_Y} puts the cranks inside the knee or ankle actuators")
        g.FOOT_W = max(FOOT_W, 2 * (g.ROD_Y + 6))
        g.rsu = {s: _rsu_ankle(g, s) for s in ("left", "right")}
    elif ankle == "parallel":
        g.Z_ANKLE = g.Z_ANKLE_ROLL = FOOT_T + ANKLE_U_H          # both cross axes through U0
        g.Z_KNEE = g.Z_ANKLE + L_SHANK_PARALLEL
        # Motors in the shank, axes along Y: a just under the knee (its frame box between), b one motor below a.
        g.H_A = L_SHANK_PARALLEL - _r("knee") - 2 - 12 - 2 - _r("ankle_a")
        g.H_B = g.H_A - _r("ankle_a") - _r("ankle_b") - 8
        g.LEN_M = max(_len("ankle_a"), _len("ankle_b"))
        # Cranks run just outside the knee actuator's faces, in the same plane as the shank's knee yoke plates. Those
        # plates are cut down to the actuator's output flange (KNEE_FLANGE_R) with their struts behind the knee axis,
        # so motor a's crank can swing up (~66 deg) past them. Crank inner face from the leg's centre plane, then the
        # rod plane.
        g.CRANK_IN = max(g.LEN_M / 2 + GAP, _len("knee") / 2 + GAP)
        g.ROD_Y = g.CRANK_IN + PLATE + GAP + ROD_R
        g.FOOT_W = max(FOOT_W, 2 * (g.ROD_Y + 6))                 # the rods' ball studs stay on the sole
        g.rsu = {s: _rsu_ankle(g, s) for s in ("left", "right")}
    else:
        g.Z_ANKLE_ROLL = FOOT_T + 3.0 + _r("ankle_roll")
        g.Z_ANKLE = g.Z_ANKLE_ROLL + _r("ankle_roll") + PLATE + 2.0 + _r("ankle_pitch")
        g.Z_KNEE = g.Z_ANKLE + L_SHANK
    g.Z_HIP = g.Z_KNEE + lg.get("thigh", L_THIGH)
    # Spherical hip: the roll actuator sits behind the pitch actuator at the pitch axis's height, so the roll axis
    # (along X) crosses the pitch axis. The yaw bracket's arm reaches back over the roll actuator.
    g.Z_HIP_ROLL = g.Z_HIP
    g.THIGH_DISC = _r("hip_pitch") + 4            # thigh yoke disc radius round the pitch axis
    g.X_HIP_ROLL = -(g.THIGH_DISC + 2 + HIP_ROLL_SETBACK + PLATE + GAP + _len("hip_roll") / 2)   # roll actuator centre
    g.ROLL_SWEEP = ((_len("hip_pitch") / 2) ** 2 + (_r("hip_pitch") + PLATE) ** 2) ** 0.5   # saddle corner radius as it rolls
    g.Z_YAW_ARM = g.Z_HIP + g.ROLL_SWEEP + 3      # underside of the yaw bracket's arm
    g.Z_HIP_YAW = g.Z_YAW_ARM + PLATE + _len("hip_yaw") / 2
    # Yaw axis over the middle of the hip, so the hip swings less when it yaws. A roll actuator longer than the default
    # moves the axis back by 1.5x the extra half-length, keeping the rear overhang (and toes-out clearance) as built.
    extra = max(0.0, _len("hip_roll") / 2 - CATALOG[ACTUATOR["hip_roll"]][1] / 2)
    g.X_HIP_YAW = g.X_HIP_ROLL / 2 - 1.5 * extra
    g.PELVIS_TOP = g.Z_HIP_YAW + _len("hip_yaw") / 2 + 20.0
    return g


def _crank_tip0(m):
    """(x, z) of a staggered motor's crank tip in the built pose, relative to U0."""
    a = math.radians(m["angle"])
    return m["x"] + m["dir"] * m["crank"] * math.cos(a), m["z"] + m["crank"] * math.sin(a)


def _rsu_legs(g, side):
    """The two RSU legs in the shank frame relative to U0 (mm), as engine/ankle/rsu.py takes them."""
    s = 1 if side == "left" else -1
    y = g.ROD_Y
    if g.layout == "staggered":
        out = []
        for name, o in (("a", s), ("b", -s)):
            m = g.MOTORS[name]
            tx, tz = _crank_tip0(m)
            a, b = [m["x"], o * y, m["z"]], [m["stud_x"], o * y, ROD_Z]
            psi, rod = (-90.0 if m["dir"] > 0 else 90.0), math.hypot(tx - b[0], tz - b[2])
            # the IK branch that has the crank at its built angle in the neutral pose
            branch = min((1, -1), key=lambda br: abs(math.degrees(
                rsu.Leg(tuple(a), tuple(b), psi, m["crank"], rod, br).alpha(0.0, 0.0)) - m["angle"]))
            out.append({"name": name, "a_mm": a, "b_mm": b, "psi_deg": psi, "crank_mm": m["crank"],
                        "rod_mm": round(rod, 4), "branch": branch})
        return out
    # psi = -90: motor axis along -Y; alpha = 0 puts the crank horizontal, pointing forward (+X).
    return [
        {"name": "a", "a_mm": [0.0, s * y, g.H_A], "b_mm": [CRANK, s * y, ROD_Z], "psi_deg": -90.0,
         "crank_mm": CRANK, "rod_mm": g.H_A - ROD_Z},
        {"name": "b", "a_mm": [0.0, -s * y, g.H_B], "b_mm": [CRANK, -s * y, ROD_Z], "psi_deg": -90.0,
         "crank_mm": CRANK, "rod_mm": g.H_B - ROD_Z},
    ]


def _rsu_ankle(g, side):
    return rsu.from_transmission({"legs": _rsu_legs(g, side)})


def _motor_range(g, side, i, margin=5.0):
    """Crank (motor) angle range in deg over the ankle's pitch x roll limits, plus a margin."""
    ank = g.rsu[side]
    vals = [math.degrees(ank.ik(r, p)[i]) for r, p in ank.grid(limits("ankle_roll", side), limits("ankle_pitch", side), 5)]
    if g.layout == "staggered":                   # the crank joint is 0 in the built pose, not at alpha = 0
        vals = [v - g.MOTORS["ab"[i]]["angle"] for v in vals]
    return (math.floor(min(vals) - margin), math.ceil(max(vals) + margin))


def linkage_angles(g, q):
    """Crank and rod joint angles (deg) for the ankle angles in `q` (joint name -> deg; missing = 0)."""
    out = {}
    if g.ankle != "parallel":
        return out
    for side in ("left", "right"):
        roll = math.radians(q.get(f"ankle_roll_{side}", 0.0))
        pitch = math.radians(q.get(f"ankle_pitch_{side}", 0.0))
        ank = g.rsu[side]
        for (name, lg), al in zip((("a", ank.legs[0]), ("b", ank.legs[1])), ank.ik(roll, pitch)):
            s_tip, u = lg.crank_tip(al), lg.rod_end(roll, pitch)
            dx, dz = u[0] - s_tip[0], u[2] - s_tip[2]
            if g.layout == "staggered":           # joint axis -dir * Y, zero at the built pose
                d = g.MOTORS[name]["dir"]
                a0, t0, u0 = lg.alpha(0.0, 0.0), lg.crank_tip(lg.alpha(0.0, 0.0)), lg.rod_end(0.0, 0.0)
                turn = d * (math.atan2(dz, dx) - math.atan2(u0[2] - t0[2], u0[0] - t0[0]))
                out[f"ankle_{name}_{side}"] = round(math.degrees(al - a0), 4)
                out[f"ankle_rod_{name}_{side}"] = round(math.degrees(rsu._wrap(turn - (al - a0))), 4)
                continue
            beta = math.atan2(dx, -dz)            # rod direction in the crank plane, about -Y like the crank
            out[f"ankle_{name}_{side}"] = round(math.degrees(al), 4)
            out[f"ankle_rod_{name}_{side}"] = round(math.degrees(beta - al), 4)
    return out


def with_linkage(g, q):
    """`q` plus the crank and rod angles its ankle angles need (parallel ankle only)."""
    return {**q, **linkage_angles(g, q)}


def transmissions(g, origin_of):
    """Spec `transmissions` records for a parallel-ankle geometry. origin_of(side) -> U0 in the robot frame (mm)."""
    if g.ankle != "parallel":
        return []
    out = []
    for side in ("left", "right"):
        legs_ = []
        for lg in _rsu_legs(g, side):
            joint = f"ankle_{lg['name']}"
            legs_.append({**lg, "actuator_part": f"actuator_{joint}_{side}", "actuator": g.ids[joint],
                          "motor_joint": f"{joint}_{side}"})
        out.append({
            "name": f"ankle_{side}", "type": "rsu_ankle",
            "joints": {"roll": f"ankle_roll_{side}", "pitch": f"ankle_pitch_{side}"},
            "origin_mm": [round(v, 3) + 0.0 for v in origin_of(side)],
            "frame": "shank frame at the built pose (robot axes), origin at the universal joint U0; foot frame "
                     "= Ry(pitch) Rx(roll) of it; motor axis Rz(psi) x_hat, crank Rz(psi) Rx(alpha) [0, crank, 0]",
            "legs": legs_,
            "source": "cad/templates/biped.py (ankle='parallel'); kinematics engine/ankle/rsu.py; after arXiv:2509.16469",
        })
    return out


# Module constants: the default legs (ACTUATOR). Kept for importers; use geometry(overrides) for other actuators.
_G = geometry()
_r, _len = _G.r, _G.len
Z_ANKLE_ROLL, Z_ANKLE, Z_KNEE, Z_HIP = _G.Z_ANKLE_ROLL, _G.Z_ANKLE, _G.Z_KNEE, _G.Z_HIP
Z_HIP_ROLL, THIGH_DISC, X_HIP_ROLL, ROLL_SWEEP = _G.Z_HIP_ROLL, _G.THIGH_DISC, _G.X_HIP_ROLL, _G.ROLL_SWEEP
Z_YAW_ARM, Z_HIP_YAW, X_HIP_YAW, PELVIS_TOP = _G.Z_YAW_ARM, _G.Z_HIP_YAW, _G.X_HIP_YAW, _G.PELVIS_TOP
SQUAT = {"hip_pitch": -95, "knee": 130, "ankle_pitch": -35}
SQUAT_DYNAMIC = {"hip_pitch": -70, "knee": 105, "ankle_pitch": -35}     # within the dynamic legs' knee range


def _tag(shape, label, color):
    shape.label = label
    shape.color = color
    return shape


def _box(x0, x1, y0, y1, z0, z1):
    return bd.Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * bd.Box(x1 - x0, y1 - y0, z1 - z0)


def _cyl(r, length, at, axis):
    """Cylinder centred at `at` with its axis along 'x', 'y' or 'z'."""
    rot = {"x": bd.Rot(0, 90, 0), "y": bd.Rot(90, 0, 0), "z": bd.Rot(0, 0, 0)}[axis]
    return bd.Pos(*at) * rot * bd.Cylinder(r, length)


def _round_z(shape, r):
    """Round the vertical edges of a box-like solid."""
    try:
        return bd.fillet(shape.edges().filter_by(bd.Axis.Z), r)
    except Exception:
        return shape


def _yoke_plates(axis, at, half_gap, disc_r, rect_w, rect_down):
    """Two plates either side of an actuator: each a disc round the axis plus a strip running down.

    axis 'y': plates normal to Y at +/- half_gap from `at`; axis 'x': normal to X.
    """
    x, y, z = at
    plates = []
    for s in (1, -1):
        off = half_gap + PLATE / 2
        if axis == "y":
            c = (x, y + s * off, z)
            disc = _cyl(disc_r, PLATE, c, "y")
            strip = _box(x - rect_w / 2, x + rect_w / 2, c[1] - PLATE / 2, c[1] + PLATE / 2, z - rect_down, z)
        else:
            c = (x + s * off, y, z)
            disc = _cyl(disc_r, PLATE, c, "x")
            strip = _box(c[0] - PLATE / 2, c[0] + PLATE / 2, y - rect_w / 2, y + rect_w / 2, z - rect_down, z)
        plates.append(disc + strip)
    return plates[0] + plates[1]


def _beam(y0, z_bot, z_top, width):
    """A printed box beam with rounded corners and two lightening windows through X."""
    beam = _round_z(_box(-BEAM_X / 2, BEAM_X / 2, y0 - width / 2, y0 + width / 2, z_bot, z_top), 8)
    h = z_top - z_bot
    if h > 90:
        win_h = (h - 3 * 14) / 2
        for k in range(2):
            zc = z_bot + 14 + win_h / 2 + k * (win_h + 14)
            beam -= bd.extrude(bd.Pos(-BEAM_X, y0, zc) * bd.Plane.YZ * bd.SlotCenterToCenter(win_h - 24, 24, rotation=90),
                               amount=2 * BEAM_X)
    return beam


def _actuator(g, joint, side, at, axis):
    a = _cyl(g.r(joint), g.len(joint), at, axis)
    return _tag(a, f"actuator_{joint}_{side}", C_MOTOR)


def leg(side, g=None):
    """One leg's parts and the world placement of each joint axis, standing straight. `g`: geometry() (default legs)."""
    g = g or _G
    _r, _len = g.r, g.len
    Z_ANKLE_ROLL, Z_ANKLE, Z_KNEE, Z_HIP = g.Z_ANKLE_ROLL, g.Z_ANKLE, g.Z_KNEE, g.Z_HIP
    Z_HIP_ROLL, X_HIP_ROLL, Z_YAW_ARM = g.Z_HIP_ROLL, g.X_HIP_ROLL, g.Z_YAW_ARM
    Z_HIP_YAW, X_HIP_YAW = g.Z_HIP_YAW, g.X_HIP_YAW
    s = 1 if side == "left" else -1
    y0 = s * HIP_Y
    p = {}

    # Actuators (cases fixed to the parent link of their joint).
    at = {
        "hip_yaw": ((X_HIP_YAW, y0, Z_HIP_YAW), "z"),
        "hip_roll": ((X_HIP_ROLL, y0, Z_HIP_ROLL), "x"),
        "hip_pitch": ((0, y0, Z_HIP), "y"),
        "knee": ((0, y0, Z_KNEE), "y"),
    }
    if g.ankle == "parallel":
        xa, xb = (g.MOTORS["a"]["x"], g.MOTORS["b"]["x"]) if g.layout == "staggered" else (0, 0)
        at["ankle_a"] = ((xa, y0, Z_ANKLE + g.H_A), "y")
        at["ankle_b"] = ((xb, y0, Z_ANKLE + g.H_B), "y")
    else:
        at["ankle_pitch"] = ((0, y0, Z_ANKLE), "y")
        at["ankle_roll"] = ((0, y0, Z_ANKLE_ROLL), "x")
    act = {j: _actuator(g, j, side, *at[j]) for j in at}
    cut = {j: _cyl(_r(j) + 0.0, _len(j) + 0.0, *at[j]) for j in at}          # exact fit: bolted case
    clear = {j: _cyl(_r(j) + GAP, _len(j) + 2 * GAP, *at[j]) for j in at}   # running clearance

    # Hip yaw bracket: disc on the yaw output, an arm back to a cradle hugging the top of the hip roll actuator.
    hr_r, hr_half = _r("hip_roll"), _len("hip_roll") / 2
    xr = X_HIP_ROLL
    yb = _cyl(_r("hip_yaw"), PLATE, (X_HIP_YAW, y0, Z_YAW_ARM + PLATE / 2), "z")
    yb += _round_z(_box(xr - (hr_half - 1), X_HIP_YAW, y0 - 30, y0 + 30, Z_YAW_ARM, Z_YAW_ARM + PLATE), 6)
    cradle = _round_z(_box(xr - (hr_half - 1), xr + hr_half - 1, y0 - (hr_r - 2), y0 + (hr_r - 2), Z_HIP_ROLL, Z_YAW_ARM + PLATE), 6)
    yb = yb + cradle - cut["hip_roll"]
    p["hip_yaw_bracket"] = _tag(yb, f"hip_yaw_bracket_{side}", C_STRUCT)

    # Hip roll bracket: yoke plates fore and aft of the roll actuator joined by a bridge under it, and a saddle
    # from the front plate over the hip pitch actuator.
    hp_r, hp_half = _r("hip_pitch"), _len("hip_pitch") / 2
    x_out = hr_half + GAP + PLATE
    bridge_top = Z_HIP_ROLL - hr_r - GAP
    rb = _yoke_plates("x", (xr, y0, Z_HIP_ROLL), hr_half + GAP, hr_r + 4, 70, Z_HIP_ROLL - (bridge_top - PLATE))
    rb += _box(xr - x_out, xr + x_out, y0 - 35, y0 + 35, bridge_top - PLATE, bridge_top)
    saddle = _box(xr + hr_half + GAP, hp_r - 12, y0 - hp_half, y0 + hp_half, Z_HIP, Z_HIP + hp_r + PLATE)
    rb = (rb + saddle) - cut["hip_pitch"]
    p["hip_roll_bracket"] = _tag(rb, f"hip_roll_bracket_{side}", C_STRUCT)

    # Thigh: yoke round the hip pitch actuator, beam, collar on the knee actuator (front and top).
    kn_r, kn_half = _r("knee"), _len("knee") / 2
    yoke_half = hp_half + GAP
    full_w = 2 * (yoke_half + PLATE)
    th = _yoke_plates("y", (0, y0, Z_HIP), yoke_half, hp_r + 4, BEAM_X, hp_r + 4)
    th += _beam(y0, Z_KNEE + kn_r + PLATE, Z_HIP - hp_r - 2, full_w)
    collar = _box(-BEAM_X / 2, kn_r + 4, y0 - kn_half, y0 + kn_half, Z_KNEE, Z_KNEE + kn_r + PLATE)
    th = th + collar - cut["knee"]
    p["thigh"] = _tag(th, f"link_thigh_{side}", C_LINK)

    axes = {
        "hip_yaw": bd.Axis((X_HIP_YAW, y0, Z_HIP_YAW), (0, 0, 1)),
        "hip_roll": bd.Axis((X_HIP_ROLL, y0, Z_HIP_ROLL), (1, 0, 0)),
        "hip_pitch": bd.Axis((0, y0, Z_HIP), (0, 1, 0)),
        "knee": bd.Axis((0, y0, Z_KNEE), (0, 1, 0)),
    }
    if g.ankle == "parallel":
        (_lower_leg_staggered if g.layout == "staggered" else _lower_leg_parallel)(g, side, p, axes, cut)
        return p, act, axes, cut

    # Shank: yoke round the knee actuator, beam, collar on the ankle pitch actuator.
    ap_r, ap_half = _r("ankle_pitch"), _len("ankle_pitch") / 2
    yoke_half = kn_half + GAP
    full_w = 2 * (yoke_half + PLATE)
    sh = _yoke_plates("y", (0, y0, Z_KNEE), yoke_half, kn_r + 4, BEAM_X, kn_r + 4)
    sh += _beam(y0, Z_ANKLE + ap_r + PLATE, Z_KNEE - kn_r - 2, full_w)
    collar = _box(-(ap_r + 4), ap_r + 4, y0 - ap_half, y0 + ap_half, Z_ANKLE, Z_ANKLE + ap_r + PLATE)
    sh = sh + collar - cut["ankle_pitch"]
    p["shank"] = _tag(sh, f"link_shank_{side}", C_LINK)

    # Ankle bracket: yoke round the ankle pitch actuator, cradle over the ankle roll actuator.
    ar_r, ar_half = _r("ankle_roll"), _len("ankle_roll") / 2
    ab_half = ap_half + GAP
    ab_bot = Z_ANKLE_ROLL + ar_r
    ab = _yoke_plates("y", (0, y0, Z_ANKLE), ab_half, ap_r + 4, 2 * (ar_half - 0.5), Z_ANKLE - ab_bot)
    ab += _box(-(ar_half - 0.5), ar_half - 0.5, y0 - ab_half - PLATE, y0 + ab_half + PLATE, ab_bot, ab_bot + PLATE)
    ab += _box(-(ar_half - 0.5), ar_half - 0.5, y0 - ab_half - PLATE, y0 + ab_half + PLATE, Z_ANKLE_ROLL, ab_bot)
    ab = ab - cut["ankle_roll"]
    p["ankle_bracket"] = _tag(ab, f"ankle_bracket_{side}", C_STRUCT)

    # Foot: sole plate plus a yoke fore and aft of the ankle roll actuator.
    sole = _round_z(_box(FOOT_X - FOOT_L / 2, FOOT_X + FOOT_L / 2, y0 - FOOT_W / 2, y0 + FOOT_W / 2, 0, FOOT_T), 20)
    fy = _yoke_plates("x", (0, y0, Z_ANKLE_ROLL), ar_half + GAP, ar_r + 6, 52, Z_ANKLE_ROLL - FOOT_T + 0.01)
    p["foot"] = _tag(sole + fy, f"foot_{side}", C_LINK)

    axes["ankle_pitch"] = bd.Axis((0, y0, Z_ANKLE), (0, 1, 0))
    axes["ankle_roll"] = bd.Axis((0, y0, Z_ANKLE_ROLL), (1, 0, 0))
    return p, act, axes, cut


def _sphere(r, at):
    return bd.Pos(*at) * bd.Sphere(r)


def _rod(p0, p1, r):
    """Cylinder from p0 to p1."""
    v = bd.Vector(*p1) - bd.Vector(*p0)
    plane = bd.Plane(origin=p0, z_dir=v)
    return plane * bd.Pos(0, 0, v.length / 2) * bd.Cylinder(r, v.length)


def _lower_leg_parallel(g, side, p, axes, cut):
    """Shank with two ankle motors, cranks, rods, the universal joint's cross and the foot (RSU ankle)."""
    s = 1 if side == "left" else -1
    y0 = s * HIP_Y
    zu = g.Z_ANKLE                                  # U0 height
    kn_r, kn_half = g.r("knee"), g.len("knee") / 2
    za, zb = zu + g.H_A, zu + g.H_B
    ra, rb = g.r("ankle_a"), g.r("ankle_b")
    half = g.LEN_M / 2 - 2                          # frame stays inside the motors' faces (cranks run on the faces)
    x_front = max(ra, rb) + 2                       # front spine, ahead of the motors
    spine_t = 12.0

    # Shank: knee yoke, a frame box under it, a front spine, a clamp round the front of each motor, a cradle under
    # motor b and the fork that carries the cross's pitch pin.
    yoke_half = kn_half + GAP
    z_box = g.Z_KNEE - kn_r - 2
    sh = None
    for sy in (1, -1):   # knee yoke: flange-size discs, struts behind the axis down to the frame box
        yc = y0 + sy * (yoke_half + PLATE / 2)
        plate = _cyl(KNEE_FLANGE_R, PLATE, (0, yc, g.Z_KNEE), "y")
        plate += _box(-BEAM_X / 2, 0, yc - PLATE / 2, yc + PLATE / 2, z_box - 12, g.Z_KNEE)
        sh = plate if sh is None else sh + plate
    sh += _box(-BEAM_X / 2, x_front + spine_t, y0 - half, y0 + half, z_box - 12, z_box)
    sh += _round_z(_box(x_front, x_front + spine_t, y0 - 30, y0 + 30, zb - 30, z_box), 4)
    for zc, rm in ((za, ra), (zb, rb)):
        sh += _box(0, x_front + spine_t, y0 - half, y0 + half, zc - 0.7 * rm, zc + 0.7 * rm)
    cradle_bot = zu + 41
    sh += _box(-30, 30, y0 - half, y0 + half, cradle_bot, zb - 0.3 * rb)
    f_in, f_out = SHANK_FORK_Y
    for sy in (1, -1):
        yc = y0 + sy * (f_in + f_out) / 2
        disc = _cyl(17, f_out - f_in, (0, yc, zu), "y")
        strip = _box(-17, 17, yc - (f_out - f_in) / 2, yc + (f_out - f_in) / 2, zu, cradle_bot + 1)
        sh += disc + strip
    sh -= cut["ankle_a"]
    sh -= cut["ankle_b"]
    sh -= _cyl(PIN_R, 2 * f_out + 2, (0, y0, zu), "y")            # pitch pin bore
    p["shank"] = _tag(sh, f"link_shank_{side}", C_LINK)

    # Universal joint: centre block with the pitch pin (Y, into the shank fork) and the roll pin (X, into the foot fork).
    cross = _box(-CROSS, CROSS, y0 - CROSS, y0 + CROSS, zu - CROSS, zu + CROSS)
    cross += _cyl(PIN_R, 2 * f_out, (0, y0, zu), "y")
    cross += _cyl(PIN_R, 2 * FOOT_FORK_X[1], (0, y0, zu), "x")
    p["ankle_cross"] = _tag(cross, f"ankle_cross_{side}", C_STRUCT)

    # Cranks (on each motor's output face) and rods (crank tip -> ball stud on the foot), built at alpha = 0.
    out_sign = {"a": s, "b": -s}                    # motor a drives outboard, b inboard
    for name, zc in (("a", za), ("b", zb)):
        o = out_sign[name]
        y_face = y0 + o * (g.len(f"ankle_{name}") / 2 + 0.5)
        y_crank = y0 + o * (g.CRANK_IN + PLATE / 2)
        y_rod = y0 + o * g.ROD_Y
        hub = _cyl(16, PLATE, (0, y_crank, zc), "y")
        hub += _cyl(16, abs(y_crank - y_face), (0, (y_crank + y_face) / 2, zc), "y")   # spacer on the motor output
        arm = _box(0, CRANK, y_crank - PLATE / 2, y_crank + PLATE / 2, zc - 9, zc + 9)
        tip = _cyl(10, PLATE, (CRANK, y_crank, zc), "y")
        stud = _cyl(4, abs(y_rod - y_crank), (CRANK, (y_rod + y_crank) / 2, zc), "y")
        p[f"crank_{name}"] = _tag(hub + arm + tip + stud + _sphere(6, (CRANK, y_rod, zc)),
                                  f"ankle_crank_{name}_{side}", C_STRUCT)
        top, bot = (CRANK, y_rod, zc - 6.5), (CRANK, y_rod, zu + ROD_Z + 7.5)
        p[f"rod_{name}"] = _tag(_rod(top, bot, ROD_R), f"ankle_rod_{name}_{side}", C_LINKAGE)
        axes[f"ankle_{name}"] = bd.Axis((0, y0, zc), (0, -1, 0))
        axes[f"ankle_rod_{name}"] = bd.Axis((CRANK, y_rod, zc), (0, -1, 0))

    # Foot: sole, fork plates fore and aft of the cross (roll pin), and the two ball studs for the rods.
    sole = _round_z(_box(FOOT_X - FOOT_L / 2, FOOT_X + FOOT_L / 2, y0 - g.FOOT_W / 2, y0 + g.FOOT_W / 2, 0, FOOT_T), 20)
    x_in, x_out = FOOT_FORK_X
    foot = sole
    for sx in (1, -1):
        xc = sx * (x_in + x_out) / 2
        foot += _cyl(15, x_out - x_in, (xc, y0, zu), "x")
        foot += _box(xc - (x_out - x_in) / 2, xc + (x_out - x_in) / 2, y0 - 14, y0 + 14, FOOT_T - 0.01, zu)
    foot -= _cyl(PIN_R, 2 * x_out + 2, (0, y0, zu), "x")             # roll pin bore
    for o in (1, -1):
        yb = y0 + o * g.ROD_Y
        foot += _cyl(6, zu + ROD_Z - FOOT_T + 0.01, (CRANK, yb, (FOOT_T + zu + ROD_Z) / 2), "z")
        foot += _sphere(7, (CRANK, yb, zu + ROD_Z))
    p["foot"] = _tag(foot, f"foot_{side}", C_LINK)

    axes["ankle_pitch"] = bd.Axis((0, y0, zu), (0, 1, 0))
    axes["ankle_roll"] = bd.Axis((0, y0, zu), (1, 0, 0))


def _lower_leg_staggered(g, side, p, axes, cut):
    """Shank, cross, cranks, rods and foot for the staggered ankle-motor layout (Wave 5 dynamic legs)."""
    s = 1 if side == "left" else -1
    y0 = s * HIP_Y
    zu = g.Z_ANKLE
    kn_r, kn_half = g.r("knee"), g.len("knee") / 2
    ma, mb = g.MOTORS["a"], g.MOTORS["b"]
    ra, rb = g.r("ankle_a"), g.r("ankle_b")
    half = g.LEN_M / 2 - 2                          # frame stays inside the motors' faces (cranks run on the faces)
    f_in, f_out = SHANK_FORK_Y

    def prism(pts, half_w):
        """Polygon in (x, z relative to U0), extruded to |y - y0| <= half_w."""
        wire = bd.Polyline(*[(x, y0 + half_w, zu + z) for x, z in pts], close=True)
        return bd.extrude(bd.make_face(wire), amount=2 * half_w, dir=(0, -1, 0))

    # Shank body: one printed web between and above the motors, up to a deck under the knee. It holds motor a by its
    # front half and motor b by its rear half; a's rear stays bare, because it nears the hip bracket when the knee flexes.
    top = g.Z_KNEE - kn_r - 2 - zu                  # deck top, 2 mm under the knee actuator
    deck = 9.0
    body = [(-20, top), (66, top), (mb["x"], mb["z"] + rb + 9), (mb["x"], mb["z"]), (mb["x"], mb["z"] - rb - 9),
            (34, 41), (-22, 41), (ma["x"], ma["z"] - ra - 6), (ma["x"], ma["z"]), (ma["x"], ma["z"] + ra + 9)]
    sh = prism(body, half)
    for sy in (1, -1):   # knee yoke: output-flange discs and struts down to the deck, above crank a's sweep
        yc = y0 + sy * (kn_half + GAP + PLATE / 2)
        plate = _cyl(g.KNEE_FLANGE_R, PLATE, (0, yc, g.Z_KNEE), "y")
        plate += _box(-16, 40, yc - PLATE / 2, yc + PLATE / 2, zu + top - deck, g.Z_KNEE)
        ya, yb = sorted((y0 + sy * (half - 1), yc + sy * PLATE / 2))
        sh += plate + _box(-16, 40, ya, yb, zu + top - deck, zu + top)
        fc = y0 + sy * (f_in + f_out) / 2           # fork for the cross's pitch pin
        sh += _cyl(17, f_out - f_in, (0, fc, zu), "y")
        sh += _box(-17, 17, fc - (f_out - f_in) / 2, fc + (f_out - f_in) / 2, zu, zu + 42)
    sh -= cut["ankle_a"]
    sh -= cut["ankle_b"]
    sh -= _cyl(PIN_R, 2 * f_out + 2, (0, y0, zu), "y")            # pitch pin bore
    p["shank"] = _tag(sh, f"link_shank_{side}", C_LINK)

    cross = _box(-CROSS, CROSS, y0 - CROSS, y0 + CROSS, zu - CROSS, zu + CROSS)
    cross += _cyl(PIN_R, 2 * f_out, (0, y0, zu), "y")
    cross += _cyl(PIN_R, 2 * FOOT_FORK_X[1], (0, y0, zu), "x")
    p["ankle_cross"] = _tag(cross, f"ankle_cross_{side}", C_STRUCT)

    # Foot: tighter toe corners (r 12, not 20) because stud a sits near the sole's front outboard corner.
    x_rear, x_toe = FOOT_X - FOOT_L / 2, FOOT_X + FOOT_L / 2
    foot = _box(x_rear, x_toe, y0 - g.FOOT_W / 2, y0 + g.FOOT_W / 2, 0, FOOT_T)
    vert = foot.edges().filter_by(bd.Axis.Z).sort_by(bd.Axis.X)
    foot = bd.fillet(vert[:2], 20)
    foot = bd.fillet(foot.edges().filter_by(bd.Axis.Z).sort_by(bd.Axis.X)[-2:], 12)
    x_in, x_out = FOOT_FORK_X
    for sx in (1, -1):
        xc = sx * (x_in + x_out) / 2
        foot += _cyl(15, x_out - x_in, (xc, y0, zu), "x")
        foot += _box(xc - (x_out - x_in) / 2, xc + (x_out - x_in) / 2, y0 - 14, y0 + 14, FOOT_T - 0.01, zu)
    foot -= _cyl(PIN_R, 2 * x_out + 2, (0, y0, zu), "x")             # roll pin bore

    for name, o in (("a", s), ("b", -s)):           # motor a drives outboard, b inboard
        m = g.MOTORS[name]
        xm, zm = m["x"], zu + m["z"]
        tx, tz = _crank_tip0(m)
        tz += zu
        y_face = y0 + o * (g.len(f"ankle_{name}") / 2 + 0.5)
        y_crank, y_rod = y0 + o * (g.CRANK_IN + PLATE / 2), y0 + o * g.ROD_Y
        hub = _cyl(16, PLATE, (xm, y_crank, zm), "y")
        hub += _cyl(16, abs(y_crank - y_face), (xm, (y_crank + y_face) / 2, zm), "y")   # spacer on the motor output
        arm = bd.Pos((xm + tx) / 2, y_crank, (zm + tz) / 2) * bd.Rot(0, -math.degrees(math.atan2(tz - zm, tx - xm)), 0) \
            * bd.Box(m["crank"], PLATE, 18)
        tip = _cyl(10, PLATE, (tx, y_crank, tz), "y")
        stud = _cyl(4, abs(y_rod - y_crank), (tx, (y_rod + y_crank) / 2, tz), "y")
        p[f"crank_{name}"] = _tag(hub + arm + tip + stud + _sphere(6, (tx, y_rod, tz)),
                                  f"ankle_crank_{name}_{side}", C_STRUCT)
        bx, bz = m["stud_x"], zu + ROD_Z
        ln = math.hypot(bx - tx, bz - tz)
        ux, uz = (bx - tx) / ln, (bz - tz) / ln     # from the crank tip to the ball stud
        p[f"rod_{name}"] = _tag(_rod((tx + 6.5 * ux, y_rod, tz + 6.5 * uz), (bx - 7.5 * ux, y_rod, bz - 7.5 * uz), ROD_R),
                                f"ankle_rod_{name}_{side}", C_LINKAGE)
        axes[f"ankle_{name}"] = bd.Axis((xm, y0, zm), (0, -m["dir"], 0))
        axes[f"ankle_rod_{name}"] = bd.Axis((tx, y_rod, tz), (0, -m["dir"], 0))
        foot += _cyl(6, bz - FOOT_T + 0.01, (bx, y_rod, (FOOT_T + bz) / 2), "z") + _sphere(7, (bx, y_rod, bz))
    p["foot"] = _tag(foot, f"foot_{side}", C_LINK)

    axes["ankle_pitch"] = bd.Axis((0, y0, zu), (0, 1, 0))
    axes["ankle_roll"] = bd.Axis((0, y0, zu), (1, 0, 0))


# Kinematic chain: joint -> (parent key, child key); actuator case fixed to the parent.
CHAIN = [
    ("hip_yaw", "pelvis", "hip_yaw_bracket"),
    ("hip_roll", "hip_yaw_bracket", "hip_roll_bracket"),
    ("hip_pitch", "hip_roll_bracket", "thigh"),
    ("knee", "thigh", "shank"),
    ("ankle_pitch", "shank", "ankle_bracket"),
    ("ankle_roll", "ankle_bracket", "foot"),
]
# Parallel ankle: the foot on the cross (pitch, then roll); motors a/b turn the cranks; rods hang from the crank tips.
CHAIN_PARALLEL = CHAIN[:4] + [
    ("ankle_pitch", "shank", "ankle_cross"),
    ("ankle_roll", "ankle_cross", "foot"),
    ("ankle_a", "shank", "crank_a"),
    ("ankle_b", "shank", "crank_b"),
    ("ankle_rod_a", "crank_a", "rod_a"),
    ("ankle_rod_b", "crank_b", "rod_b"),
]
LINKAGE_JOINTS = ("ankle_a", "ankle_b", "ankle_rod_a", "ankle_rod_b")   # set from the IK, not free in a tree model


# Exploded view (spec `explode_dir` / `explode_mm`): each part's own move, relative to its parent in the joint chain
# (the portal adds the parent's move). Directions are for the left leg; the right leg mirrors Y. Keys as in leg().
EXPLODE = {
    "pelvis": ((0, 0, 1), 60),
    "actuator_hip_yaw": ((0, 0, -1), 30),       # slides down out of the pelvis
    "hip_yaw_bracket": ((0, 0, -1), 60),
    "actuator_hip_roll": ((-1, 0, 0), 70),      # slides back out of its cradle
    "hip_roll_bracket": ((0, 0.3, -1), 60),
    "actuator_hip_pitch": ((0, 1, 0), 80),      # slides outboard along its axis
    "thigh": ((0, 0.2, -1), 70),
    "actuator_knee": ((0, 1, 0), 80),
    "shank": ((0, 0.2, -1), 70),
    "actuator_ankle_pitch": ((0, 1, 0), 70),
    "ankle_bracket": ((0, 0, -1), 60),
    "actuator_ankle_roll": ((1, 0, 0), 70),     # slides forward out of its cradle
    "foot": ((0, 0, -1), 60),
    # parallel ankle
    "actuator_ankle_a": ((0, 1, 0), 70),
    "actuator_ankle_b": ((0, -1, 0), 70),
    "crank_a": ((0, 1, 0), 40),
    "crank_b": ((0, -1, 0), 40),
    "rod_a": ((1, 0, 0), 40),
    "rod_b": ((1, 0, 0), 40),
    "ankle_cross": ((0, 0, -1), 40),
}


def explode(key, side="left"):
    """(unit direction, mm) of a part's exploded-view move; key as in EXPLODE (no side suffix)."""
    (x, y, z), mm = EXPLODE[key]
    if side == "right":
        y = -y
    n = (x * x + y * y + z * z) ** 0.5
    return (round(x / n, 3), round(y / n, 3), round(z / n, 3)), mm


def limits(joint, side):
    lo, hi = LIMITS[joint]
    if side == "right" and joint in ("hip_roll", "hip_yaw", "ankle_roll"):
        lo, hi = -hi, -lo
    return lo, hi


def pelvis_part(cuts, g=None):
    g = g or _G
    w = HIP_Y + g.r("hip_yaw") + 12
    z0 = g.Z_HIP_YAW - g.len("hip_yaw") / 2 + 2
    x0 = g.X_HIP_YAW
    body = _round_z(_box(x0 - 80, x0 + 80, -w, w, z0, g.PELVIS_TOP), 24)
    body -= _round_z(_box(x0 - 55, x0 + 55, -38, 38, z0, g.PELVIS_TOP - 10), 10)     # centre pocket (battery / electronics bay)
    for c in cuts:
        body -= c
    return _tag(body, "pelvis", C_STRUCT)


def _joint_range(g, joint, side):
    if joint in ("ankle_a", "ankle_b"):
        return _motor_range(g, side, 0 if joint == "ankle_a" else 1)
    if joint.startswith("ankle_rod_"):
        return (-120, 120)
    if joint in g.limits:                    # leg_geom limits (pitch joints: the same on both sides)
        return g.limits[joint]
    return limits(joint, side)


def biped_parts(actuators=None, ankle="serial", leg_geom=None):
    """Pelvis and both legs with their joints, standing as built.

    actuators: optional joint -> catalog id overrides, e.g. {"hip_roll": "myactuator-rh-25"}; joints are the keys of
    ACTUATOR (PARALLEL_ACTUATOR for ankle="parallel"). Labels and joint names do not change; the actuator bodies,
    brackets and axis heights follow the ids. ankle: "serial" (pitch and roll actuators in series) or "parallel" (RSU).
    leg_geom: optional leg geometry (LEG_GEOMETRY_DYNAMIC; parallel ankle only).
    """
    g = geometry(actuators, ankle, leg_geom)
    legs = {side: leg(side, g) for side in ("left", "right")}
    pelvis = pelvis_part([legs[s][3]["hip_yaw"] for s in legs], g)
    parts = [pelvis]
    chain = CHAIN_PARALLEL if ankle == "parallel" else CHAIN
    for side, (p, act, axes, _) in legs.items():
        p["pelvis"] = pelvis
        for joint, parent, child in chain:
            if joint in act:
                # Actuator case bolted to the parent link.
                fix = f"mount_{joint}_{side}"
                bd.RigidJoint(fix, p[parent], bd.Location())
                bd.RigidJoint(fix, act[joint], bd.Location())
                p[parent].joints[fix].connect_to(act[joint].joints[fix])
            # The joint itself.
            name = f"{joint}_{side}"
            j = bd.RevoluteJoint(name, p[parent], axis=axes[joint], angular_range=_joint_range(g, joint, side))
            bd.RigidJoint(name, p[child], j.location)
            j.connect_to(p[child].joints[name], angle=0)
        keys = ["hip_yaw_bracket", "hip_roll_bracket", "thigh", "shank"]
        keys += (["ankle_cross", "foot", "crank_a", "crank_b", "rod_a", "rod_b"] if ankle == "parallel"
                 else ["ankle_bracket", "foot"])
        parts += [p[k] for k in keys]
        parts += list(act.values())
    return parts


def _both(**v):
    out = {}
    for side in ("left", "right"):
        for j, a in v.items():
            out[f"{j}_{side}"] = a
    return out


def biped_assembly(actuators=None, label="daedalus_biped", ankle="serial", leg_geom=None):
    """biped_parts() as a free-floating assembly with the named poses and the squat motion."""
    parts = biped_parts(actuators, ankle, leg_geom)
    g = geometry(actuators, ankle, leg_geom)
    assembly = bd.Compound(children=parts, label=label)
    bb = assembly.bounding_box()
    assert abs(bb.min.Z) < 0.05, f"soles must sit on z = 0, got {bb.min.Z}"
    free(assembly)

    def state(name, **q):
        mechanism_state(assembly, name, **with_linkage(g, q))

    state("standing")
    state("squat", **_both(**(SQUAT_DYNAMIC if leg_geom else SQUAT)))
    state("swing", hip_pitch_left=-60, knee_left=70, ankle_pitch_left=-10, hip_pitch_right=20, ankle_pitch_right=-20)
    state("splay", hip_roll_left=30, hip_roll_right=-30, hip_yaw_left=30, hip_yaw_right=-30,
          ankle_roll_left=-25, ankle_roll_right=25)
    if ankle == "parallel":   # the ankle's corners: the linkage at full pitch and roll
        state("ankle_toe_up", ankle_pitch_left=-40, ankle_pitch_right=-40)
        state("ankle_toe_down", ankle_pitch_left=40, ankle_pitch_right=40)
        # The four pitch x roll corners, two per state (left, right).
        state("ankle_corner", ankle_pitch_left=-40, ankle_roll_left=25, ankle_pitch_right=40, ankle_roll_right=-25)
        state("ankle_corner_b", ankle_pitch_left=-40, ankle_roll_left=-25, ankle_pitch_right=40, ankle_roll_right=25)
        state("ankle_corner_c", ankle_pitch_left=40, ankle_roll_left=25, ankle_pitch_right=-40, ankle_roll_right=-25)
        state("ankle_corner_d", ankle_pitch_left=40, ankle_roll_left=-25, ankle_pitch_right=-40, ankle_roll_right=25)
        configuration_sequence(assembly, "ankle_cycle", [(0, "standing"), (1, "ankle_toe_up"), (2.5, "ankle_toe_down"),
                                                         (3.5, "standing"), (4.5, "splay"), (5.5, "standing")])
    configuration_sequence(assembly, "squat_cycle", [(0, "standing"), (2, "squat"), (4, "standing")])
    return assembly


# The humanoid's leg actuators (user-approved upgrades for a 36 kg humanoid carrying 2 kg).
HUMANOID_ACTUATORS = {
    "hip_roll": "myactuator-rh-25",
    "ankle_pitch": "myactuator-x10-200",
    "ankle_roll": "myactuator-x8-120",
}


# The humanoid's legs with the parallel ankle: hip roll upgrade kept; two X8-120 replace the X10-200 + X8-120 pair.
# Knee RH-25 (108 N m rated, verified): the two stacked ankle motors need a 331 mm shank, which loads the knee more
# than the serial legs' 200 mm one (X10-200 gave 1.09x; X12-320 1.36x once the arm upgrades raised the mass).
HUMANOID_ACTUATORS_PARALLEL = {"hip_roll": "myactuator-rh-25", "knee": "myactuator-rh-25"}


# Dynamic legs (Wave 5): back-drivable 20:1 planetary X12-320 at the knee, hip pitch and hip roll instead of the 100:1
# RH-25 / X10-200; hip yaw X10-200 and the two X8-120 ankle motors unchanged. Used with LEG_GEOMETRY_DYNAMIC.
HUMANOID_ACTUATORS_DYNAMIC = {"hip_roll": "myactuator-x12-320", "hip_pitch": "myactuator-x12-320",
                              "knee": "myactuator-x12-320"}


@model
def biped():
    return biped_assembly()


@model
def biped_humanoid_legs():
    """The same legs with HUMANOID_ACTUATORS: a check model for the overrides (no spec or GLB of its own)."""
    return biped_assembly(HUMANOID_ACTUATORS)


@model
def biped_parallel_ankle():
    """The humanoid's legs with the RSU parallel ankle (Wave 4 prototype; no spec or GLB of its own)."""
    return biped_assembly(HUMANOID_ACTUATORS_PARALLEL, label="daedalus_biped_parallel_ankle", ankle="parallel")


@model
def biped_dynamic():
    """The dynamic legs (Wave 5 check model; no spec or GLB of its own)."""
    return biped_assembly(HUMANOID_ACTUATORS_DYNAMIC, label="daedalus_biped_dynamic", ankle="parallel",
                          leg_geom=LEG_GEOMETRY_DYNAMIC)


if __name__ == "__main__":
    if "--dynamic" in sys.argv:
        biped_dynamic()
    elif "--parallel" in sys.argv:
        biped_parallel_ankle()
    else:
        biped()
        biped_humanoid_legs()
        biped_parallel_ankle()
