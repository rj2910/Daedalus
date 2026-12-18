"""Daedalus humanoid: the biped legs (imported from cad/templates/biped.py) plus a waist yaw, a torso with an
electronics bay, two 5-joint MyActuator arms with five-finger hands, and a head with a screen face on a neck yaw/pitch.

The legs are not copied: `biped.biped_parts()` builds the pelvis and both legs (with their joints), so any change to
biped.py (e.g. the Wave 2 leg revision) flows into the humanoid. Everything above the pelvis is placed from the
pelvis as built (its top and half-width are measured from the part), so the torso and arms follow the legs.

Joint layout (37 actuated DoF): legs 2 x 6 (biped.py), waist yaw, per arm shoulder pitch -> shoulder roll -> shoulder yaw ->
elbow -> wrist roll, then a five-finger hand (6 drives: four finger MCPs, thumb rotation and thumb MCP; PIP/DIP/IP coupled),
neck yaw -> neck pitch.

Frame and signs: +X forward, +Y left, +Z up, soles on z = 0, built standing with arms hanging straight down (every
joint at 0). Right-hand rule about each axis: pitch joints about +Y (shoulder pitch - raises the arm forward,
elbow - flexes the forearm forward, neck pitch + looks down; the legs: knee + flexes); roll about +X (+ moves the
hand / foot to +Y, so left + is abduction); yaw about +Z. The right side mirrors roll and yaw limits.

Actuators are proxy cylinders of the catalog's diameter and length (`cad_fidelity: "proxy"`); each case is bolted
to the parent link of its joint, and the child link straddles the actuator's faces (U-yoke) or sits on its output
face, with 1 mm running clearance. Units: millimetres, degrees.

    cad run cad/templates/humanoid.py
    cad model export <id> portal/public/models/humanoid.glb
    cad run cad/templates/humanoid.py --spec      # writes spec/examples/humanoid.robot.json
    cad run cad/templates/humanoid.py --mass      # mass table, centre of mass and support polygon
"""
import json
import math
import re
import sys
from pathlib import Path

import build123d as bd
from cad import model
from cad.build123d import configuration_sequence, free, gear_pair, mechanism_state

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import biped as legs  # noqa: E402  (the legs builder; never edited here)

REPO = _HERE.parent.parent

# Leg actuators for the humanoid (user-approved upgrades over the default biped: hip roll RH-25, ankle pitch X10-200,
# ankle roll X8-120), passed to biped.py's per-joint overrides; LEG_ACT is the full joint -> catalog id map.
LEG_OVERRIDES = getattr(legs, "HUMANOID_ACTUATORS", None)
LEG_ACT = legs.actuators_for(LEG_OVERRIDES) if hasattr(legs, "actuators_for") else dict(getattr(legs, "ACTUATOR", {}))
# Wave 4 prototype: the RSU parallel ankle (biped.py ankle="parallel"); its two ankle motors are "ankle_a" / "ankle_b".
LEG_OVERRIDES_PARALLEL = getattr(legs, "HUMANOID_ACTUATORS_PARALLEL", None)
LEG_ACT_PARALLEL = legs.actuators_for(LEG_OVERRIDES_PARALLEL, ankle="parallel") if hasattr(legs, "PARALLEL_ACTUATOR") else {}
# Wave 5: dynamic legs (X12-320 knee, hip pitch and hip roll; 275 mm shank, staggered ankle motors), opt-in through
# build(..., ankle="parallel", legs="dynamic").
LEG_OVERRIDES_DYNAMIC = getattr(legs, "HUMANOID_ACTUATORS_DYNAMIC", None)
LEG_GEOM_DYNAMIC = getattr(legs, "LEG_GEOMETRY_DYNAMIC", None)
LEG_ACT_DYNAMIC = legs.actuators_for(LEG_OVERRIDES_DYNAMIC, ankle="parallel") if LEG_OVERRIDES_DYNAMIC else {}
_ANKLE = {"mode": "serial", "legs": "standard"}   # set by build(): which leg map part -> catalog id lookups use

# ---- Proportions (mm) -------------------------------------------------------------------------
TORSO_H = 300.0       # torso shell height (waist flange to shoulder top)
TORSO_D = 160.0       # torso depth (fore-aft)
WALL = 4.0            # torso shell wall
ARM_CLEAR = 6.0       # hanging arm's inner face to the pelvis side
BOSS = 12.0           # shoulder boss: torso side -> shoulder pitch actuator case
SHOULDER_DROP = 45.0  # torso top -> shoulder pitch axis
L_UPPER = 290.0       # shoulder pitch axis -> elbow axis
L_FOREARM = 140.0     # elbow axis -> top of the wrist roll actuator
FOREARM_START = 54.0  # forearm beam starts this far below the elbow axis (clears the elbow cradle when flexed)
# Five-finger hand (per side): an underactuated, printable hand a little smaller than an adult's. Palm in the arm's
# plane (width along X, index forward), palm side facing the body; fingers hang down in a relaxed half-curl.
PALM = (78.0, 32.0, 88.0)       # width (x), thickness (y), length (z)
PALM_WALL = 3.0
JGAP = 1.5            # knuckle gap: a segment ends this far outside the next segment's knuckle radius
FINGERS = {           # x centre, axis-to-axis (proximal, middle, distal-to-tip-centre) mm, half-thickness r, width
    "index": (27.75, (38.0, 23.0, 18.0), 8.0, 16.0),
    "middle": (9.25, (41.0, 26.0, 19.0), 8.0, 16.0),
    "ring": (-9.25, (38.0, 24.0, 18.0), 8.0, 16.0),
    "little": (-27.75, (30.0, 19.0, 16.0), 7.0, 14.0),
}
FINGER_BUILT = (25.0, 30.0, 20.0)                       # MCP, PIP, DIP flexion in the built pose (deg from straight)
FINGER_LIMITS = {"mcp": (-35, 60), "pip": (-30, 60), "dip": (-20, 60)}   # relative to the built pose
FINGER_LIMITS_BY = {"little": {"mcp": (-35, 45)}}       # the short little finger's tip meets its palm past ~50
FINGER_RATIO = {"mcp": 1.0, "pip": 1.0, "dip": 0.75}   # PIP and DIP follow the MCP drive (linkage/tendon)
THUMB = dict(lengths=(25.0, 34.0, 27.0), r=8.0, w=16.0, below_top=48.0, built_rot=40.0, built=(20.0, 15.0))
THUMB_LIMITS = {"rotation": (-40, 50), "mcp": (-20, 50), "ip": (-15, 50)}
THUMB_RATIO = {"mcp": 1.0, "ip": 1.0}
# Hand actuators: no hand actuator in actuators/catalog.json yet -> proxy micro serial-bus servo (SCS0009 class,
# 23.2 x 12.1 x 25.25 mm, ~13.4 g, ~0.23 N.m); `id` stays None (no `actuator` in the spec) until the catalog has one.
HAND_SERVO = dict(id=None, size=(12.1, 23.2, 25.25), kg=0.0134)
HEAD = (-55.0, 65.0, 130.0, 130.0)  # back x, front x, width, height
HEAD_WALL = 3.0
HEAD_ROUND = 10.0     # vertical edge radius: the front stays flat across the bezel opening
CAMERA = (25.0, 90.0, 25.0)     # depth camera block (x, y, z), RealSense-D435-class size, behind the bezel's brow slot
# Face display: a 4.3-inch 800x480 IPS TFT module (the common 4.3" size class: active area 95.04 x 53.86 mm,
# outline 105.5 x 67.2 x 3.0 mm; confirm against the chosen vendor's datasheet), behind a printed bezel.
DISPLAY_AA = (95.04, 53.86)     # visible width (y) x height (z), mm: the texture the portal maps onto display_face
DISPLAY_OUTLINE = (105.5, 67.2, 3.0)
DISPLAY_PX = (800, 480)
DISPLAY_FACE_T = 0.8            # thin slab for the visible surface, front face flat, normal +X
DISPLAY_Z = 52.0                # display centre above the head's underside
BEZEL_T = 3.0
BEZEL_RIM = 10.0                # head shell rim round the bezel opening
CAM_SLOT = (80.0, 12.0)         # bezel slot for the camera lenses (y x z)
DRIVER = (12.0, 80.0, 60.0)     # display driver board (x, y, z) behind the panel
GAP = 1.0             # running clearance
PLATE = 8.0           # bracket / yoke plate thickness

# ---- Actuators (catalog ids; sizes and masses are read from actuators/catalog.json) --------------
ACT = {
    "waist_yaw": "myactuator-x6-60",
    "shoulder_pitch": "myactuator-x6-60",
    "shoulder_roll": "myactuator-x6-60",
    "shoulder_yaw": "myactuator-x4-36-l",
    "elbow": "myactuator-x4-36-l",
    "wrist_roll": "feetech-sts3250",
    "neck_yaw": "feetech-sts3250",
    "neck_pitch": "feetech-sts3250",
}
ACT_BASE = dict(ACT)
# Wave 4 (parallel-ankle humanoid): the sizing engine's recommendations for the arms, which fail with the heavier
# expressive head robot's arm loads (shoulder pitch 0.96x, shoulder roll 1.22x, elbow 1.20x on the realistic poses).
# The arm brackets, yokes and offsets follow the larger actuators (they are derived from the catalog sizes).
ARM_UPGRADES_PARALLEL = {
    "shoulder_pitch": "myactuator-x8-120",
    "shoulder_roll": "myactuator-x8-120",
    "elbow": "myactuator-x6-60",
}

# Joint limits (deg) for the LEFT side; the right mirrors roll and yaw.
LIMITS = {
    "waist_yaw": (-90, 90),
    "shoulder_pitch": (-180, 60),
    "shoulder_roll": (0, 90),
    "shoulder_yaw": (-90, 90),
    "elbow": (-120, 0),
    "wrist_roll": (-150, 150),
    "neck_yaw": (-80, 80),
    "neck_pitch": (-30, 30),
}
MIRRORED = ("shoulder_roll", "shoulder_yaw", "wrist_roll")

# Electronics bay (x, y, z size in mm; mass kg). Assumed parts, not catalog items.
ELECTRONICS = {
    "battery": ((90.0, 150.0, 60.0), 1.40, "electronics", "Battery, 48 V 5 Ah Li-ion pack (assumed)"),
    "driver_board": ((80.0, 120.0, 25.0), 0.25, "electronics", "Power distribution and CAN bus board"),
    "compute": ((90.0, 110.0, 35.0), 0.35, "electronics", "Onboard computer (Jetson-class module + carrier)"),
    "imu": ((30.0, 30.0, 10.0), 0.02, "sensors", "IMU"),
    # head (not in the torso stack)
    "display_face": (None, 0.005, "electronics",
                     "Face display visible area, 95.0 x 53.9 mm (800 x 480 px), front face +X"),
    "display_panel": (None, 0.055, "electronics", "Face display module, 4.3 in 800 x 480 IPS TFT, 105.5 x 67.2 x 3 mm"),
    "display_driver": (None, 0.030, "electronics", "Display driver board (RGB/MIPI to HDMI or USB-C), in the head"),
}
CAMERA_KG = 0.075

C_STRUCT = "#1C2429"
C_LINK = "#DCE6EA"
C_MOTOR = "#2BA9BF"
C_GRIP = "#A8EDE4"
C_ELEC = "#6E7F73"     # muted sage
C_SENSOR = "#B89A6A"   # muted brass

PRINT_G_PER_CM3 = 0.575  # PA12-CF at ~50 % effective fill (as the biped estimate)
PRINT_G_PER_H = 18.0
MISC_FRACTION = 0.10     # fasteners, bearings, wiring


def _catalog():
    data = json.loads((REPO / "actuators" / "catalog.json").read_text())
    return {a["id"]: a for a in data["actuators"]}


CATALOG = _catalog()


def _d(joint):
    return CATALOG[ACT[joint]]["size_mm"]["diameter"]


def _r(joint):
    return _d(joint) / 2


def _len(joint):
    return CATALOG[ACT[joint]]["size_mm"]["length"]


# ---- Geometry helpers -------------------------------------------------------------------------
def _tag(shape, label, color):
    shape.label = label
    shape.color = color
    return shape


def _box(x0, x1, y0, y1, z0, z1):
    x0, x1 = min(x0, x1), max(x0, x1)
    y0, y1 = min(y0, y1), max(y0, y1)
    z0, z1 = min(z0, z1), max(z0, z1)
    return bd.Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * bd.Box(x1 - x0, y1 - y0, z1 - z0)


def _cyl(r, length, at, axis):
    rot = {"x": bd.Rot(0, 90, 0), "y": bd.Rot(90, 0, 0), "z": bd.Rot(0, 0, 0)}[axis]
    return bd.Pos(*at) * rot * bd.Cylinder(r, length)


def _round_z(shape, r):
    try:
        return bd.fillet(shape.edges().filter_by(bd.Axis.Z), r)
    except Exception:
        return shape


AXIS_VEC = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}


class Rig:
    """Collects parts and the joints between them (build123d joints plus a record for the spec)."""

    def __init__(self, x0=0.0):
        self.parts = []
        self.joints = []     # spec records, in tree order
        self.couplings = []  # (name, {joint: ratio}) for cad.build123d.gear_pair
        self.x0 = x0         # the upper body is drawn about x = 0 and placed over the pelvis centre, x = x0

    def _at(self, at):
        return (at[0] + self.x0, at[1], at[2])

    def add(self, part):
        if self.x0:
            moved = bd.Pos(self.x0, 0, 0) * part
            moved.label, moved.color = part.label, part.color
            part = moved
        self.parts.append(part)
        return part

    def fasten(self, name, parent, child, origin=None, axis=(0, 0, 1)):
        bd.RigidJoint(name, parent, bd.Location())
        bd.RigidJoint(name, child, bd.Location())
        parent.joints[name].connect_to(child.joints[name])
        c = child.center()
        self.joints.append(dict(name=name, type="fixed", parent=parent.label, child=child.label, axis=list(axis),
                                origin_mm=list(origin) if origin else [c.X, c.Y, c.Z]))

    def revolute(self, name, parent, child, at, axis, rng, actuator=None, driven=None, mimic=None):
        at = self._at(at)
        vec = tuple(AXIS_VEC[axis]) if isinstance(axis, str) else tuple(axis)
        ax = bd.Axis(at, vec)
        j = bd.RevoluteJoint(name, parent, axis=ax, angular_range=rng)
        bd.RigidJoint(name, child, j.location)
        j.connect_to(child.joints[name], angle=0)
        rec = dict(name=name, type="revolute", parent=parent.label, child=child.label, axis=list(vec),
                   origin_mm=list(at), limits_deg=list(rng))
        if actuator:
            rec["actuator"] = actuator
        if mimic:
            rec["mimic"] = mimic
        rec["_driven"] = bool(actuator) if driven is None else driven
        self.joints.append(rec)

    def slide(self, name, parent, child, at, direction, rng, actuator=None):
        at = self._at(at)
        ax = bd.Axis(at, direction)
        j = bd.LinearJoint(name, parent, axis=ax, linear_range=rng)
        bd.RigidJoint(name, child, bd.Location(at))
        j.connect_to(child.joints[name], position=0)
        rec = dict(name=name, type="prismatic", parent=parent.label, child=child.label, axis=list(direction),
                   origin_mm=list(at), limits_mm=list(rng))
        if actuator:
            rec["actuator"] = actuator
        self.joints.append(rec)

    def actuator(self, joint, label_joint, at, axis, parent):
        """Proxy actuator body for `joint` (label actuator_<label_joint>), case fastened to `parent`."""
        a = self.add(_tag(_cyl(_r(joint), _len(joint), at, axis), f"actuator_{label_joint}", C_MOTOR))
        self.fasten(f"{label_joint}_mount", parent, a, origin=self._at(at), axis=AXIS_VEC[axis])
        return a


def limits(joint, side):
    lo, hi = LIMITS[joint]
    if side == "right" and joint in MIRRORED:
        lo, hi = -hi, -lo
    return (lo, hi)


# ---- Layout derived from the legs ---------------------------------------------------------------
def layout(pelvis):
    bb = pelvis.bounding_box()
    L = {}
    L["pelvis_top"] = bb.max.Z
    L["pelvis_half_w"] = max(bb.max.Y, -bb.min.Y)
    L["x0"] = (bb.min.X + bb.max.X) / 2          # waist axis over the pelvis centre (biped rev 2: x = X_HIP_YAW)
    L["z_torso0"] = L["pelvis_top"] + _len("waist_yaw") + GAP
    L["z_torso1"] = L["z_torso0"] + TORSO_H
    # Arm line: the hanging forearm (elbow yoke, half-width l_el/2 + GAP + PLATE, discs r_el + 4 fore and aft) stays
    # outside the pelvis's largest radius about the waist axis, so the waist turns with the arms hanging; and the
    # shoulder roll yoke disc (r_roll + 4) clears the pelvis side.
    pts = [e.position_at(t) for e in pelvis.edges() for t in (0, 0.25, 0.5, 0.75, 1)]
    L["pelvis_r"] = max(math.hypot(p.X - L["x0"], p.Y) for p in pts)
    y_in = math.sqrt((L["pelvis_r"] + ARM_CLEAR) ** 2 + (_r("elbow") + 4) ** 2)
    L["y_arm"] = max(y_in + _len("elbow") / 2 + GAP + PLATE, L["pelvis_half_w"] + ARM_CLEAR + _r("shoulder_roll") + 4)
    # Torso side: BOSS inside the shoulder pitch case, and clear of the shoulder roll yoke discs (r_roll + 4 about the
    # arm line); a larger roll actuator narrows the torso and lengthens the boss, so the arm line stays put.
    L["torso_half_w"] = min(L["y_arm"] - BOSS - _len("shoulder_pitch") / 2,
                            L["y_arm"] - _r("shoulder_roll") - 4 - 1.5)   # 1.5 mm: the X6-60 build had 1.75
    L["boss"] = L["y_arm"] - _len("shoulder_pitch") / 2 - L["torso_half_w"]
    L["z_sp"] = L["z_torso1"] - SHOULDER_DROP
    L["z_sr"] = L["z_sp"] - _r("shoulder_pitch") - GAP - PLATE - _r("shoulder_roll")
    L["z_el"] = L["z_sp"] - L_UPPER
    L["z_wt"] = L["z_el"] - L_FOREARM
    L["z_palm_top"] = L["z_wt"] - _len("wrist_roll") - GAP
    L["z_np"] = L["z_torso1"] + GAP + 2 * PLATE + _r("neck_pitch")
    L["z_head0"] = L["z_np"] + _r("neck_pitch") + 4
    return L


# ---- Upper body ----------------------------------------------------------------------------------
def torso_part(L):
    hw, z0, z1 = L["torso_half_w"], L["z_torso0"], L["z_torso1"]
    x = TORSO_D / 2
    shell = _round_z(_box(-x, x, -hw, hw, z0, z1), 20)
    shell -= _round_z(_box(-x + WALL, x - WALL, -hw + WALL, hw - WALL, z0 + WALL, z1 - WALL), 16)
    shell -= _cyl(12, 3 * WALL, (0, 0, z1 - WALL / 2), "z")               # neck shaft hole
    rb = _r("shoulder_pitch") - 5
    for s in (1, -1):
        boss = L.get("boss", BOSS)
        shell += _cyl(rb, boss + WALL, (0, s * (hw - WALL + (boss + WALL) / 2), L["z_sp"]), "y")
    return _tag(shell, "torso", C_STRUCT)


def electronics_parts(L):
    zb = L["z_torso0"] + WALL
    out = {}
    stack = [("battery", 1.0), ("driver_board", 10.0), ("compute", 10.0), ("imu", 10.0)]
    z = zb
    for name, gap in stack:
        (sx, sy, sz), _, layer, _ = ELECTRONICS[name]
        z += gap
        out[name] = _tag(_box(-sx / 2, sx / 2, -sy / 2, sy / 2, z, z + sz), name,
                         C_ELEC if layer == "electronics" else C_SENSOR)
        z += sz
    neck_bottom = L["z_torso1"] - WALL - _len("neck_yaw")
    assert z < neck_bottom - 5, f"electronics stack ({z:.0f}) runs into the neck servo ({neck_bottom:.0f})"
    return out


def arm(rig, torso, side, L):
    s = 1 if side == "left" else -1
    y = s * L["y_arm"]
    z_sp, z_sr, z_el, z_wt = L["z_sp"], L["z_sr"], L["z_el"], L["z_wt"]
    hw = L["torso_half_w"]
    r_sp, l_sp = _r("shoulder_pitch"), _len("shoulder_pitch")
    r_sr, l_sr = _r("shoulder_roll"), _len("shoulder_roll")
    r_sy, l_sy = _r("shoulder_yaw"), _len("shoulder_yaw")
    r_el, l_el = _r("elbow"), _len("elbow")
    r_wr, l_wr = _r("wrist_roll"), _len("wrist_roll")

    def Y(a, b):           # a y-interval given as distances out from the body's mid-plane
        return s * a, s * b

    # Shoulder pitch: case on the torso boss.
    boss = L.get("boss", BOSS)
    sp_at = (0, s * (hw + boss + l_sp / 2), z_sp)
    a_sp = rig.actuator("shoulder_pitch", f"shoulder_pitch_{side}", sp_at, "y", torso)

    # Shoulder bracket (turns with shoulder pitch): disc on the pitch output face, outer strip, cradle over the roll actuator.
    sr_at = (0, y, z_sr)
    cut_sr = _cyl(r_sr, l_sr, sr_at, "x")
    yo = hw + boss + l_sp + GAP
    xw = l_sr / 2 - 1
    br = _cyl(r_sp + 4, PLATE, (0, s * (yo + PLATE / 2), z_sp), "y")
    br += _box(-xw, xw, *Y(yo, yo + PLATE), z_sr, z_sp)
    br += _box(-xw, xw, *Y(L["y_arm"] - 30, yo + PLATE), z_sr, z_sp - r_sp - GAP)
    br -= cut_sr
    bracket = rig.add(_tag(br, f"shoulder_bracket_{side}", C_STRUCT))
    rig.revolute(f"shoulder_pitch_{side}", torso, bracket, sp_at, "y", limits("shoulder_pitch", side),
                 ACT["shoulder_pitch"])
    a_sr = rig.actuator("shoulder_roll", f"shoulder_roll_{side}", sr_at, "x", bracket)

    # Upper arm (turns with shoulder roll): yoke fore and aft of the roll actuator, beam down to the shoulder yaw actuator.
    z_elb_top = z_el + r_el + 2 * PLATE                       # elbow bracket top
    z_sy_bot = z_elb_top + GAP
    z_sy_top = z_sy_bot + l_sy
    beam_top = z_sr - r_sr - 4
    assert beam_top - z_sy_top >= 10, f"upper arm too short for its actuators ({beam_top - z_sy_top:.1f} mm beam)"
    xo = l_sr / 2 + GAP
    ua = None
    for sx in (1, -1):
        disc = _cyl(r_sr + 4, PLATE, (sx * (xo + PLATE / 2), y, z_sr), "x")
        strip = _box(sx * xo, sx * (xo + PLATE), y - 30, y + 30, beam_top, z_sr)
        ua = disc + strip if ua is None else ua + disc + strip
    ua += _round_z(_box(-(xo + PLATE), xo + PLATE, y - 30, y + 30, z_sy_top, beam_top), 6)
    upper = rig.add(_tag(ua, f"link_upper_{side}", C_LINK))
    rig.revolute(f"shoulder_roll_{side}", bracket, upper, sr_at, "x", limits("shoulder_roll", side),
                 ACT["shoulder_roll"])
    sy_at = (0, y, (z_sy_bot + z_sy_top) / 2)
    rig.actuator("shoulder_yaw", f"shoulder_yaw_{side}", sy_at, "z", upper)

    # Elbow bracket (turns with shoulder yaw): disc under the yaw output, cradle over the elbow actuator.
    el_at = (0, y, z_el)
    cut_el = _cyl(r_el, l_el, el_at, "y")
    eb = _cyl(r_sy, PLATE, (0, y, z_el + r_el + 1.5 * PLATE), "z")
    eb += _box(-(r_el + 3), r_el + 3, y - (l_el / 2 - 1), y + (l_el / 2 - 1), z_el, z_el + r_el + PLATE)
    eb -= cut_el
    elbow_br = rig.add(_tag(eb, f"elbow_bracket_{side}", C_STRUCT))
    rig.revolute(f"shoulder_yaw_{side}", upper, elbow_br, (0, y, z_sy_bot), "z", limits("shoulder_yaw", side),
                 ACT["shoulder_yaw"])
    rig.actuator("elbow", f"elbow_{side}", el_at, "y", elbow_br)

    # Forearm (turns with the elbow): yoke either side of the elbow actuator, beam down to the wrist roll actuator.
    yh = l_el / 2 + GAP
    fa = None
    fbeam_top = z_el - FOREARM_START
    for sy_ in (1, -1):
        disc = _cyl(r_el + 4, PLATE, (0, y + sy_ * (yh + PLATE / 2), z_el), "y")
        strip = _box(-20, 20, y + sy_ * yh, y + sy_ * (yh + PLATE), fbeam_top, z_el)
        fa = disc + strip if fa is None else fa + disc + strip
    fa += _round_z(_box(-20, 20, y - yh - PLATE, y + yh + PLATE, z_wt, fbeam_top), 6)
    forearm = rig.add(_tag(fa, f"link_forearm_{side}", C_LINK))
    rig.revolute(f"elbow_{side}", elbow_br, forearm, el_at, "y", limits("elbow", side), ACT["elbow"])
    wr_at = (0, y, z_wt - l_wr / 2)
    rig.actuator("wrist_roll", f"wrist_roll_{side}", wr_at, "z", forearm)

    hand(rig, forearm, side, s, y, z_wt - l_wr - GAP, (0, y, z_wt - l_wr))
    return a_sp


def _v(a, b, k=1.0):
    return (a[0] + k * b[0], a[1] + k * b[1], a[2] + k * b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _rot(u, a, deg):
    """Rotate u (perpendicular to the unit axis a) about a by deg (right-hand rule)."""
    c, sn = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    w = _cross(a, u)
    return (u[0] * c + w[0] * sn, u[1] * c + w[1] * sn, u[2] * c + w[2] * sn)


def _seg(origin, u, a, length, r, w, tip=False):
    """A finger segment: knuckle cylinder (radius r, width w along the joint axis a) on its own joint, and a bar of
    thickness 2r along u that stops r + JGAP short of the next knuckle (or, for a tip, ends in a rounded cap)."""
    loc = bd.Location(bd.Plane(origin=origin, x_dir=u, z_dir=a))
    body = loc * bd.Cylinder(r, w)
    blen = length if tip else length - r - JGAP
    body += loc * bd.Pos(blen / 2, 0, 0) * bd.Box(blen, 2 * r, w)
    if tip:
        body += loc * bd.Pos(length, 0, 0) * bd.Cylinder(r, w)
    return body


def hand(rig, forearm, side, s, y, z_top, wrist_at):
    """Five-finger hand on the wrist roll: hollow palm holding six micro servos, four fingers (MCP driven, PIP and DIP
    coupled) and a thumb (rotation driven, MCP driven, IP coupled). Joint positive = flexion / opposition."""
    px, py, pz = PALM
    zp1, zp0 = z_top, z_top - pz
    w = PALM_WALL
    shell = _round_z(_box(-px / 2, px / 2, y - py / 2, y + py / 2, zp0, zp1), 6)
    shell -= _box(-px / 2 + w, px / 2 - w, y - py / 2 + w, y + py / 2 - w, zp0 + w, zp1 - w)
    palm = rig.add(_tag(shell, f"palm_{side}", C_GRIP))
    rig.revolute(f"wrist_roll_{side}", forearm, palm, wrist_at, "z", limits("wrist_roll", side), ACT["wrist_roll"])

    sx, sy, sz = HAND_SERVO["size"]

    def servo(joint, cx, z0):
        b = rig.add(_tag(_box(cx - sx / 2, cx + sx / 2, y - sy / 2, y + sy / 2, z0, z0 + sz), f"actuator_{joint}",
                         C_MOTOR))
        rig.fasten(f"{joint}_mount", palm, b)

    zf = zp0 + w + 1.0                       # finger servos in a row over the knuckles
    zt = zf + sz + 4.0                       # thumb servos above them, on the thumb side
    assert zt + sz <= zp1 - w - 1, "hand servos do not fit the palm"
    down = (0.0, 0.0, -1.0)
    for f, (xf, lengths, r, fw) in FINGERS.items():
        servo(f"finger_{f}_mcp_{side}", xf, zf)
        a = (-float(s), 0.0, 0.0)            # + flexes toward the palm side (towards the body)
        o = (xf, y, zp0 - r - JGAP)
        parent, cum = palm, 0.0
        lead = f"finger_{f}_mcp_{side}"
        for k, (jn, sn) in enumerate((("mcp", "proximal"), ("pip", "middle"), ("dip", "distal"))):
            cum += FINGER_BUILT[k]
            u = _rot(down, a, cum)
            seg = rig.add(_tag(_seg(o, u, a, lengths[k], r, fw, tip=(k == 2)), f"finger_{f}_{sn}_{side}", C_GRIP))
            name = f"finger_{f}_{jn}_{side}"
            mim = None if jn == "mcp" else dict(joint=lead, ratio=FINGER_RATIO[jn], offset=0)
            lim = FINGER_LIMITS_BY.get(f, {}).get(jn, FINGER_LIMITS[jn])
            rig.revolute(name, parent, seg, o, a, lim, actuator=HAND_SERVO["id"], driven=(jn == "mcp"),
                         mimic=mim)
            parent, o = seg, _v(o, u, lengths[k])
        rig.couplings.append((f"curl_{f}_{side}", {f"finger_{f}_{jn}_{side}": FINGER_RATIO[jn]
                                                   for jn in ("mcp", "pip", "dip")}))

    # Thumb: rotation (opposition) about a vertical axis just ahead of the palm's index edge, then MCP and IP.
    th = THUMB
    r, tw = th["r"], th["w"]
    servo(f"thumb_rotation_{side}", FINGERS["index"][0], zt)
    servo(f"thumb_mcp_{side}", FINGERS["middle"][0], zt)
    ar = (0.0, 0.0, -float(s))                # + swings the thumb from forward (+X) towards the palm side
    p0 = (px / 2 + r + JGAP, y - s * (py / 2 - r), zp1 - th["below_top"])
    d = _rot((1.0, 0.0, 0.0), ar, th["built_rot"])
    meta = rig.add(_tag(_seg(p0, d, (0.0, 0.0, 1.0), th["lengths"][0], r, tw), f"finger_thumb_metacarpal_{side}",
                        C_GRIP))
    rig.revolute(f"thumb_rotation_{side}", palm, meta, p0, ar, THUMB_LIMITS["rotation"], actuator=HAND_SERVO["id"],
                 driven=True)
    fdir = _cross(ar, d)                      # thumb flexion direction: across the palm when opposed
    at = (fdir[1], -fdir[0], 0.0)             # axis with at x down = fdir
    o = _v(p0, d, th["lengths"][0])
    parent, cum = meta, 0.0
    for k, (jn, sn) in enumerate((("mcp", "proximal"), ("ip", "distal"))):
        cum += th["built"][k]
        u = _rot(down, at, cum)
        seg = rig.add(_tag(_seg(o, u, at, th["lengths"][k + 1], r, tw, tip=(k == 1)), f"finger_thumb_{sn}_{side}",
                           C_GRIP))
        mim = None if jn == "mcp" else dict(joint=f"thumb_mcp_{side}", ratio=THUMB_RATIO[jn], offset=0)
        rig.revolute(f"thumb_{jn}_{side}", parent, seg, o, at, THUMB_LIMITS[jn], actuator=HAND_SERVO["id"],
                     driven=(jn == "mcp"), mimic=mim)
        parent, o = seg, _v(o, u, th["lengths"][k + 1])
    rig.couplings.append((f"curl_thumb_{side}", {f"thumb_{jn}_{side}": THUMB_RATIO[jn] for jn in ("mcp", "ip")}))


def neck_and_head(rig, torso, L, head="screen"):
    z1, z_np = L["z_torso1"], L["z_np"]
    r_ny, l_ny = _r("neck_yaw"), _len("neck_yaw")
    r_np, l_np = _r("neck_pitch"), _len("neck_pitch")
    ny_at = (0, 0, z1 - WALL - l_ny / 2)                     # hangs inside the torso from its top wall
    rig.actuator("neck_yaw", "neck_yaw", ny_at, "z", torso)

    np_at = (0, 0, z_np)
    cut_np = _cyl(r_np, l_np, np_at, "y")
    nb = _cyl(10, WALL, (0, 0, z1 - WALL / 2 + GAP), "z")                      # shaft hub through the top wall
    nb += _cyl(25, PLATE, (0, 0, z1 + GAP + PLATE / 2), "z")
    nb += _box(-(r_np + 3), r_np + 3, -(l_np / 2 - 1), l_np / 2 - 1, z1 + GAP + PLATE, z_np)
    nb -= cut_np
    neck = rig.add(_tag(nb, "neck_bracket", C_STRUCT))
    rig.revolute("neck_yaw", torso, neck, (0, 0, z1 - WALL + GAP), "z", LIMITS["neck_yaw"], ACT["neck_yaw"])
    rig.actuator("neck_pitch", "neck_pitch", np_at, "y", neck)
    HEAD_MODULES[head](rig, neck, L)


def neck_interface(L):
    """Where a head module mounts (root frame, built pose). A head is the child of `neck_pitch`: parent part
    `neck_bracket`, axis +Y through `origin` (the STS3250 neck pitch servo, case on the bracket). The head's yoke
    straddles the servo's two faces with `yoke_gap` mm between its inner faces; everything else of the head must stay
    above `clear_z` (top of the neck bracket's disc) and outside `servo_r` of the axis."""
    return dict(parent="neck_bracket", joint="neck_pitch", origin=(L["x0"], 0.0, L["z_np"]), axis=(0, 1, 0),
                yoke_gap=_len("neck_pitch") + 2 * GAP, servo_r=_r("neck_pitch"), clear_z=L["z_torso1"] + GAP + PLATE,
                limits_deg=LIMITS["neck_pitch"])


def screen_head(rig, neck, L):
    """The screen-face head module: yoke on the neck pitch servo, shell, bezel, display, driver and camera."""
    z_np = L["z_np"]
    r_np, l_np = _r("neck_pitch"), _len("neck_pitch")
    np_at = (0, 0, z_np)
    hx0, hx1, hw, hh = HEAD
    zh0 = L["z_head0"]
    yh = l_np / 2 + GAP
    hd = None
    for sy_ in (1, -1):
        disc = _cyl(r_np + 4, PLATE, (0, sy_ * (yh + PLATE / 2), z_np), "y")
        strip = _box(-20, 20, sy_ * yh, sy_ * (yh + PLATE), z_np, zh0 + HEAD_WALL)
        hd = disc + strip if hd is None else hd + disc + strip
    shell = _round_z(_box(hx0, hx1, -hw / 2, hw / 2, zh0, zh0 + hh), HEAD_ROUND)
    shell -= _round_z(_box(hx0 + HEAD_WALL, hx1 - HEAD_WALL, -hw / 2 + HEAD_WALL, hw / 2 - HEAD_WALL,
                           zh0 + HEAD_WALL, zh0 + hh - HEAD_WALL), HEAD_ROUND - HEAD_WALL)
    # Front opening for the bezel (inside the flat part of the front face).
    oy, oz0, oz1 = hw / 2 - BEZEL_RIM, zh0 + BEZEL_RIM, zh0 + hh - BEZEL_RIM
    assert oy <= hw / 2 - HEAD_ROUND, "bezel opening runs into the head's rounded corners"
    shell -= _box(hx1 - HEAD_WALL - 0.5, hx1 + 1, -oy, oy, oz0, oz1)
    head = rig.add(_tag(hd + shell, "head", C_LINK))
    rig.revolute("neck_pitch", neck, head, np_at, "y", LIMITS["neck_pitch"], ACT["neck_pitch"])

    # Face: bezel in the opening (flush with the head front), display module behind it, visible area in its window.
    aw, ah = DISPLAY_AA
    pw, ph, pt = DISPLAY_OUTLINE
    zd = zh0 + DISPLAY_Z
    cx, cy, cz = CAMERA
    zc = zd + ph / 2 + 6 + cz / 2                                   # camera brow above the panel
    assert zc + cz / 2 <= oz1 and zd - ph / 2 >= oz0, "display + camera do not fit the bezel opening"
    assert pw / 2 <= oy, "display module wider than the bezel opening"
    bz = _box(hx1 - BEZEL_T, hx1, -oy, oy, oz0, oz1)
    bz -= _box(hx1 - BEZEL_T - 1, hx1 + 1, -(aw / 2 + 0.5), aw / 2 + 0.5, zd - ah / 2 - 0.5, zd + ah / 2 + 0.5)
    bz -= _box(hx1 - BEZEL_T - 1, hx1 + 1, -CAM_SLOT[0] / 2, CAM_SLOT[0] / 2, zc - CAM_SLOT[1] / 2, zc + CAM_SLOT[1] / 2)
    bezel = rig.add(_tag(bz, "face_bezel", C_STRUCT))
    rig.fasten("face_bezel_mount", head, bezel)
    xb = hx1 - BEZEL_T                                               # bezel back face
    panel = rig.add(_tag(_box(xb - pt, xb, -pw / 2, pw / 2, zd - ph / 2, zd + ph / 2), "display_panel", C_ELEC))
    rig.fasten("display_panel_mount", head, panel)
    face = rig.add(_tag(_box(xb, xb + DISPLAY_FACE_T, -aw / 2, aw / 2, zd - ah / 2, zd + ah / 2), "display_face", "#0B1114"))
    rig.fasten("display_face_mount", panel, face)
    dx, dy, dz = DRIVER
    drv = rig.add(_tag(_box(xb - pt - 15 - dx, xb - pt - 15, -dy / 2, dy / 2, zd - dz / 2, zd + dz / 2),
                       "display_driver", C_ELEC))
    rig.fasten("display_driver_mount", head, drv)
    cam = rig.add(_tag(_box(xb - cx, xb, -cy / 2, cy / 2, zc - cz / 2, zc + cz / 2), "camera_head", C_SENSOR))
    rig.fasten("camera_head_mount", head, cam)


EXT = {}   # label -> (kg, layer, spec entry) for parts that come from the expressive head module


def _head_module():
    path = _HERE.parent / "modules"
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
    import expressive_head as mod
    return mod


def expressive_head(rig, neck, L):
    """The expressive head module (cad/modules/expressive_head.py, never edited): built in its own frame (origin on the
    neck-pitch axis), moved onto the humanoid's neck_pitch axis, with its `neck_adapter` as the child of `neck_pitch`."""
    mod = _head_module()
    mrig = mod.build()
    mspec, _, _ = mod.spec(mrig)                      # module frame (explode directions etc.)
    kinds = {"actuators": "actuator", "electronics": "electronics", "sensors": "sensors"}
    EXT.clear()
    spec_parts = {e["label"]: e for e in mspec["parts"]}
    for r in mod.mass_rows(mrig):
        EXT[r["label"]] = (r["kg"], kinds.get(r["layer"], "printed"), spec_parts[r["label"]])
    off = (L["x0"], 0.0, L["z_np"])
    adapter = mrig.parts["neck_adapter"]
    # Connect first, with the adapter still at the module origin: connect_to puts that origin on the neck-pitch axis.
    jt = bd.RevoluteJoint("neck_pitch", neck, axis=bd.Axis(off, (0, 1, 0)), angular_range=LIMITS["neck_pitch"])
    bd.RigidJoint("neck_pitch", adapter, bd.Location((0, 0, 0), tuple(jt.location.orientation)))
    jt.connect_to(adapter.joints["neck_pitch"], angle=0)
    d = adapter.location.position
    assert max(abs(d.X - off[0]), abs(d.Y), abs(d.Z - off[2])) < 1e-3, f"adapter landed at {d}, expected {off}"
    for lab, part in mrig.parts.items():
        if part is not adapter:
            part.move(bd.Location(off))               # joints are relative to the part, so they come along
        rig.parts.append(part)
    for j in mrig.joints:
        j = dict(j)
        j["origin_mm"] = [a + b for a, b in zip(j["origin_mm"], off)]
        rig.joints.append(j)
    np_at = off
    rig.joints.append(dict(name="neck_pitch", type="revolute", parent=neck.label, child="neck_adapter", axis=[0, 1, 0],
                           origin_mm=list(np_at), limits_deg=list(LIMITS["neck_pitch"]), actuator=ACT["neck_pitch"],
                           _driven=True))
    rig.head_rig, rig.head_mod, rig.head_spec = mrig, mod, mspec


HEAD_MODULES = {"screen": screen_head, "expressive": expressive_head}
HEAD_MODULE = screen_head   # kept for older callers; build(head=...) picks from HEAD_MODULES


# ---- Legs: joints recorded from the parts biped.py built -----------------------------------------
def _leg_joint_records(parts):
    by_label = {p.label: p for p in parts}
    recs = []
    parallel = any(p.label.startswith("ankle_cross_") for p in parts)
    leg_act = (LEG_ACT_DYNAMIC if _ANKLE["legs"] == "dynamic" else LEG_ACT_PARALLEL) if parallel else LEG_ACT
    linkage = getattr(legs, "LINKAGE_JOINTS", ())
    for p in parts:
        for name, j in p.joints.items():
            if not isinstance(j, bd.RevoluteJoint):
                continue
            child = next(q for q in parts if q is not p and name in q.joints)
            ax = j.relative_axis.located(p.location)
            base = name.rsplit("_", 1)[0]
            o, d = ax.position, ax.direction
            rec = dict(name=name, type="revolute", parent=p.label, child=child.label,
                       axis=[round(d.X, 4) + 0.0, round(d.Y, 4) + 0.0, round(d.Z, 4) + 0.0],
                       origin_mm=[o.X, o.Y, o.Z], limits_deg=list(j.angular_range))
            if base in linkage:
                # Crank and rod of the parallel ankle: a closed loop, which the spec's tree cannot hold. They are
                # recorded fixed (built pose); the loop lives in the spec's `transmissions` (engine/ankle/rsu.py).
                rec = {k: v for k, v in rec.items() if k != "limits_deg"}
                rec["type"] = "fixed"
            elif base in leg_act:
                rec["actuator"] = leg_act[base]
            act = by_label.get(f"actuator_{name}")
            if act is not None:
                recs.append(dict(name=f"{name}_mount", type="fixed", parent=p.label, child=act.label,
                                 axis=rec["axis"], origin_mm=rec["origin_mm"]))
            recs.append(rec)
    return recs


# ---- Assembly -------------------------------------------------------------------------------------
def build(head="screen", ankle="serial", legs="standard"):
    """All parts (legs first) and the spec joint records, standing as built. ankle: "serial" or "parallel" (RSU);
    legs: "standard" or "dynamic" (Wave 5: X12-320 legs with a 275 mm shank; needs ankle="parallel")."""
    if legs not in ("standard", "dynamic") or (legs == "dynamic" and ankle != "parallel"):
        raise ValueError(f"legs must be 'standard', or 'dynamic' with ankle='parallel'; got {legs!r}, ankle {ankle!r}")
    return _build(head, ankle, legs)


def _build(head, ankle, leg_set):     # apart from build(), whose `legs` argument hides the legs module
    dynamic = leg_set == "dynamic"
    _ANKLE["mode"], _ANKLE["legs"] = ankle, leg_set
    ACT.clear()                      # module-level helpers read ACT at call time
    ACT.update(ACT_BASE)
    if ankle == "parallel":
        ACT.update(ARM_UPGRADES_PARALLEL)
    if dynamic:
        leg_parts = legs.biped_parts(actuators=LEG_OVERRIDES_DYNAMIC, ankle="parallel", leg_geom=LEG_GEOM_DYNAMIC)
    elif ankle == "parallel":
        leg_parts = legs.biped_parts(actuators=LEG_OVERRIDES_PARALLEL, ankle="parallel")
    else:
        leg_parts = legs.biped_parts(actuators=LEG_OVERRIDES) if LEG_OVERRIDES else legs.biped_parts()
    pelvis = next(p for p in leg_parts if p.label == "pelvis")
    L = layout(pelvis)
    rig = Rig(L["x0"])
    rig.parts = list(leg_parts)
    rig.joints = _leg_joint_records(leg_parts)

    w_at = (0, 0, L["pelvis_top"] + _len("waist_yaw") / 2)
    rig.actuator("waist_yaw", "waist_yaw", w_at, "z", pelvis)
    torso = rig.add(torso_part(L))
    rig.revolute("waist_yaw", pelvis, torso, (0, 0, L["pelvis_top"] + _len("waist_yaw")), "z",
                 LIMITS["waist_yaw"], ACT["waist_yaw"])
    for name, part in electronics_parts(L).items():
        part = rig.add(part)
        rig.fasten(f"{name}_mount", torso, part)
    for side in ("left", "right"):
        arm(rig, torso, side, L)
    neck_and_head(rig, torso, L, head)
    rig.ankle, rig.legs = ankle, leg_set
    if dynamic:
        rig.leg_g = legs.geometry(LEG_OVERRIDES_DYNAMIC, ankle, LEG_GEOM_DYNAMIC)
        return rig, L
    rig.leg_g = legs.geometry(LEG_OVERRIDES_PARALLEL if ankle == "parallel" else LEG_OVERRIDES, ankle) \
        if hasattr(legs, "PARALLEL_ACTUATOR") else None
    return rig, L


def parts_for(robot_id):
    """Parts of the spec `robot_id` (used by sim/build.py): humanoid, humanoid_expressive, or either with the
    `_parallel_ankle` suffix; or humanoid_dynamic (Wave 5)."""
    if robot_id == "humanoid_dynamic":
        return build("expressive", "parallel", "dynamic")[0]
    ankle = "parallel" if robot_id.endswith("_parallel_ankle") else "serial"
    base = robot_id[: -len("_parallel_ankle")] if ankle == "parallel" else robot_id
    return build("expressive" if base.endswith("_expressive") else "screen", ankle)[0]


def _both(**v):
    return {f"{j}_{side}": a for side in ("left", "right") for j, a in v.items()}


SQUAT_LEGS = getattr(legs, "SQUAT", {"hip_pitch": -95, "knee": 130, "ankle_pitch": -35})
POSES = {
    "squat": {**_both(**SQUAT_LEGS), **_both(shoulder_pitch=-60, elbow=-40)},
    "arms_raised": _both(shoulder_pitch=-175),
    "t_pose": {"shoulder_roll_left": 90, "shoulder_roll_right": -90},
    "reach": {"shoulder_pitch_left": -90, "elbow_left": -30,
              "shoulder_pitch_right": -45, "elbow_right": -100, "shoulder_yaw_right": -30,
              "waist_yaw": 20, "neck_pitch": 25, "neck_yaw": 20},
}


def _hands(curl, thumb_rot, thumb_curl, sides=("left", "right"), **per_finger):
    """Hand pose by coupling value (deg of MCP from the built half-curl) per finger, plus thumb rotation and curl."""
    out = {}
    for side in sides:
        for f in FINGERS:
            out[f"curl_{f}_{side}"] = per_finger.get(f, curl)
        out[f"thumb_rotation_{side}"] = thumb_rot
        out[f"curl_thumb_{side}"] = thumb_curl
    return out


SQUAT_LEGS_DYNAMIC = getattr(legs, "SQUAT_DYNAMIC", SQUAT_LEGS)     # the dynamic legs' knee stops at 110 deg


HAND_POSES = {
    "hands_open": _hands(-25, -40, -15),
    "fist": _hands(60, 0, 45, little=45),         # thumb curls over the fingers, 4 mm clear
    "pinch": _hands(45, 30, 0, index=20),        # index and thumb tips ~2 mm apart
}


def _assemble(head, ankle="serial", leg_set="standard"):
    rig, L = build(head, ankle, leg_set)
    labels = [p.label for p in rig.parts]
    assert len(labels) == len(set(labels)), "part labels must be unique"
    label = "daedalus_humanoid" if head == "screen" else "daedalus_humanoid_expressive"
    if ankle == "parallel":
        label += "_parallel_ankle"
    poses = POSES
    if leg_set == "dynamic":
        label = "daedalus_humanoid_dynamic"
        poses = {**POSES, "squat": {**POSES["squat"], **_both(**SQUAT_LEGS_DYNAMIC)}}
    assembly = bd.Compound(children=rig.parts, label=label)
    bb = assembly.bounding_box()
    assert abs(bb.min.Z) < 0.05, f"soles must sit on z = 0, got {bb.min.Z}"
    free(assembly)
    for name, ratios in rig.couplings:
        gear_pair(assembly, name, **ratios)
    mechanism_state(assembly, "standing")
    for name, values in {**poses, **HAND_POSES}.items():
        mechanism_state(assembly, name, **(legs.with_linkage(rig.leg_g, values) if ankle == "parallel" else values))
    configuration_sequence(assembly, "squat_cycle", [(0, "standing"), (2, "squat"), (4, "standing")])
    configuration_sequence(assembly, "reach_cycle", [(0, "standing"), (2, "reach"), (3.5, "arms_raised"),
                                                     (5.5, "standing")])
    configuration_sequence(assembly, "grasp_cycle", [(0, "standing"), (1.5, "hands_open"), (3, "fist"),
                                                     (4.5, "pinch"), (6, "standing")])
    if head == "expressive":
        mod, mrig = rig.head_mod, rig.head_rig
        for emo, aus in mod.EMOTIONS.items():
            if aus:
                mechanism_state(assembly, emo, **mod.pose_values(mrig, aus))
        seq = [(0, "standing")]
        for i, emo in enumerate(["joy", "surprise", "fear", "sadness", "disgust", "anger"]):
            seq += [(1.5 + 2.5 * i, emo), (2.5 + 2.5 * i, emo)]
        seq.append((seq[-1][0] + 1.5, "standing"))
        configuration_sequence(assembly, "emotion_cycle", seq)
    return assembly


@model
def humanoid():
    return _assemble("screen")


@model
def humanoid_expressive():
    return _assemble("expressive")


@model
def humanoid_expressive_parallel_ankle():
    """The expressive humanoid on the RSU parallel ankle (Wave 4 prototype)."""
    return _assemble("expressive", "parallel")


@model
def humanoid_dynamic():
    """The expressive, parallel-ankle humanoid on the dynamic legs (Wave 5)."""
    return _assemble("expressive", "parallel", "dynamic")


# ---- Mass, centre of mass and spec ------------------------------------------------------------------
def _side(label):
    for s in ("left", "right"):
        if label.endswith("_" + s):
            return s
    return "center"


def _actuator_id(label):
    joint = label[len("actuator_"):]
    side = _side(label)
    base = joint[: -len(side) - 1] if side != "center" else joint
    if _ANKLE["legs"] == "dynamic":
        return ACT.get(base) or LEG_ACT_DYNAMIC.get(base)
    return ACT.get(base) or (LEG_ACT_PARALLEL if _ANKLE["mode"] == "parallel" else LEG_ACT).get(base)


def layer_of(label):
    if label.startswith("actuator_"):
        return "actuators"
    if label in ELECTRONICS:
        return ELECTRONICS[label][2]
    if label == "camera_head":
        return "sensors"
    if label.startswith(("palm_", "finger_")):
        return "gripper"
    if label.startswith(("link_", "foot_")) or label == "head":
        return "links"
    return "structure"


def mass_table(parts):
    rows = []
    for p in parts:
        lab = p.label
        c = p.center(bd.CenterOf.MASS) if p.volume > 0 else p.center()
        if lab in EXT:
            kg, kind = EXT[lab][0], EXT[lab][1]
        elif lab.startswith("actuator_"):
            aid = _actuator_id(lab)
            kg, kind = (CATALOG[aid]["mass_kg"] if aid else HAND_SERVO["kg"]), "actuator"
        elif lab in ELECTRONICS:
            kg, kind = ELECTRONICS[lab][1], ELECTRONICS[lab][2]
        elif lab == "camera_head":
            kg, kind = CAMERA_KG, "sensors"
        else:
            kg, kind = p.volume / 1000.0 * PRINT_G_PER_CM3 / 1000.0, "printed"
        rows.append(dict(label=lab, kg=kg, kind=kind, c=(c.X, c.Y, c.Z)))
    return rows


def mass_summary(parts):
    rows = mass_table(parts)
    m = sum(r["kg"] for r in rows)
    com = tuple(sum(r["kg"] * r["c"][i] for r in rows) / m for i in range(3))
    by = {}
    for r in rows:
        by[r["kind"]] = by.get(r["kind"], 0) + r["kg"]
    feet = [p.bounding_box() for p in parts if p.label.startswith("foot_")]
    poly = (min(b.min.X for b in feet), max(b.max.X for b in feet), min(b.min.Y for b in feet),
            max(b.max.Y for b in feet))
    return dict(total_kg=m * (1 + MISC_FRACTION), parts_kg=m, by_kind=by, com=com, support_box=poly, rows=rows)


NAMES = {
    "pelvis": "Pelvis", "torso": "Torso shell", "neck_bracket": "Neck bracket", "head": "Head",
    "camera_head": "Head camera (depth), brow above the face display", "face_bezel": "Face bezel",
}


def _name(label, layer):
    side = _side(label)
    base = label if side == "center" else label[: -len(side) - 1]
    if label in ELECTRONICS:
        return ELECTRONICS[label][3]
    if base in NAMES:
        text = NAMES[base]
    elif base.startswith("actuator_"):
        text = base[len("actuator_"):].replace("_", " ").capitalize() + " actuator"
    else:
        text = base.replace("_", " ").capitalize()
    return text + ("" if side == "center" else f" ({side})")


def _unit(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [round(x / n, 4) + 0.0 for x in v]


def explode(part, L):
    lab = part.label
    side = _side(lab)
    s = {"left": 1, "right": -1}.get(side, 0)
    c = part.center()
    head_face = {"face_bezel": 80, "display_panel": 140, "display_face": 200, "camera_head": 120}
    if lab in head_face:
        return [1.0, 0.0, 0.0], head_face[lab]
    if lab == "display_driver":
        return [0.0, 0.0, 1.0], 380
    if lab in ELECTRONICS:
        return [1.0, 0.0, 0.0], 250
    if lab in ("torso", "actuator_waist_yaw"):
        return [0.0, 0.0, 1.0], (160 if lab == "torso" else 60)
    if lab in ("neck_bracket", "actuator_neck_yaw", "actuator_neck_pitch", "head", "camera_head"):
        if lab == "camera_head":
            return [1.0, 0.0, 0.0], 120
        return [0.0, 0.0, 1.0], 300
    if lab == "pelvis":
        return [0.0, 0.0, -1.0], None
    base = lab[len("actuator_"):] if lab.startswith("actuator_") else lab
    if lab.startswith("actuator_") and base.startswith(("finger_", "thumb_")):
        return [0.0, float(s), 0.0], 70                        # hand servos slide out of the back of the palm
    if lab.startswith("finger_"):                              # each finger comes apart along itself
        knuckles = (L["x0"], s * L["y_arm"], L["z_palm_top"] - PALM[2])
        step = {"metacarpal": 25, "proximal": 35, "middle": 60, "distal": 85}[lab.split("_")[2]]
        return _unit((c.X - knuckles[0], c.Y - knuckles[1], c.Z - knuckles[2])), step
    arm_roles = ("shoulder", "link_upper", "elbow", "link_forearm", "wrist", "palm")
    if any(base.startswith(r) for r in arm_roles):
        if base.startswith("shoulder_pitch"):
            return [0.0, float(s), 0.0], None
        root = (L["x0"], s * L["y_arm"], L["z_sp"])
        return _unit((c.X - root[0], c.Y - root[1] + s * 40, c.Z - root[2])), None
    # leg parts: out from the hip, mostly downward
    root = (0, s * getattr(legs, "HIP_Y", 100.0), L["pelvis_top"])
    return _unit((c.X - root[0], c.Y - root[1] + s * 30, c.Z - root[2])), None


def spec(rig, L, head="screen"):
    summ = mass_summary(rig.parts)
    rows = {r["label"]: r for r in summ["rows"]}
    parts = []
    for p in rig.parts:
        lab = p.label
        if lab in EXT:
            parts.append(dict(EXT[lab][2]))
            continue
        layer = layer_of(lab)
        e = {"label": lab, "name": _name(lab, layer), "layer": layer, "side": _side(lab)}
        if layer == "actuators":
            aid = _actuator_id(lab)
            if aid:
                e["actuator"] = aid
            else:
                e["name"] += " (micro serial-bus servo, proxy; no catalog id yet)"
                e["mass_kg"] = HAND_SERVO["kg"]
            e["cad_fidelity"] = "proxy"
            e["drives"] = lab[len("actuator_"):]
        elif lab in ELECTRONICS or lab == "camera_head":
            e["cad_fidelity"] = "proxy"
            e["mass_kg"] = rows[lab]["kg"]
        else:
            g = round(rows[lab]["kg"] * 1000)
            e["printed"] = {"material": "PA12-CF", "grams": g, "hours": round(g / PRINT_G_PER_H, 1)}
        d, mm = explode(p, L)
        e["explode_dir"] = d
        if mm:
            e["explode_mm"] = mm
        parts.append(e)
    joints = []
    driven = {j["name"] for j in rig.joints
              if j["type"] != "fixed" and "mimic" not in j and j.get("_driven", True)}
    for j in rig.joints:
        j = {k: v for k, v in j.items() if not k.startswith("_")}
        j["origin_mm"] = [round(x, 1) + 0.0 for x in j["origin_mm"]]
        j["axis"] = [round(x, 4) + 0.0 for x in j["axis"]]
        for k in ("limits_deg", "limits_mm"):
            if k in j:
                j[k] = [round(x, 1) + 0.0 for x in j[k]]
        joints.append(j)
    dof = len(driven)
    hand_dof = sum(1 for n in driven if n.endswith("_left") and n.startswith(("finger_", "thumb_")))
    f_len = FINGERS["middle"]
    reach = L["z_sp"] - (L["z_palm_top"] - PALM[2] - f_len[2] - JGAP - sum(f_len[1]) - f_len[2])
    bb = bd.Compound(children=rig.parts).bounding_box()
    act_kg = summ["by_kind"].get("actuator", 0)
    x0, x1, y0, y1 = summ["support_box"]
    com = summ["com"]
    out = {
        "spec_version": "0.2",
        "id": "humanoid",
        "name": "Daedalus humanoid",
        "summary": f"A {bb.max.Z / 1000:.2f} m humanoid: the biped legs plus a turning waist, torso, two arms with "
                   f"five-finger hands and a head whose screen face shows expressions.",
        "morphology": "humanoid",
        "description": (
            f"Assembled in cad/templates/humanoid.py from the biped legs (imported from cad/templates/biped.py) plus "
            f"a waist yaw, a torso shell with an electronics bay (battery, driver board, compute, IMU), two 5-joint "
            f"arms (shoulder pitch, roll, yaw, elbow, wrist roll) with five-finger hands, and a head on neck "
            f"yaw and pitch whose face is a display: {dof} actuated DoF. Face display: 4.3-inch 800 x 480 IPS TFT "
            f"module (outline {DISPLAY_OUTLINE[0]} x {DISPLAY_OUTLINE[1]} x {DISPLAY_OUTLINE[2]} mm; common size class, "
            f"confirm against the chosen vendor), RGB/MIPI panel driven by display_driver (HDMI or USB-C from compute), "
            f"set behind face_bezel. display_face is its visible area, {DISPLAY_AA[0]} mm wide x {DISPLAY_AA[1]} mm "
            f"high (Y x Z), a {DISPLAY_FACE_T} mm slab whose front face is flat and points +X: map the animated face "
            f"texture there (800 x 480 px, 15:9). The depth camera (camera_head) sits behind a slot in the bezel above "
            f"the screen, at eye-brow height. "
            f"Hands: underactuated five-finger hands on the wrist roll, palm {PALM[0]:.0f} x {PALM[1]:.0f} x {PALM[2]:.0f} mm, "
            f"middle finger {sum(FINGERS['middle'][1]) + FINGERS['middle'][2]:.0f} mm; {hand_dof} actuators per hand "
            f"(one MCP flexion drive per finger, thumb rotation and thumb MCP), micro serial-bus servo proxies in the "
            f"palm with no catalog id yet. Each finger's PIP and DIP and the thumb's IP follow their drive by a "
            f"linkage/tendon (joint `mimic`: PIP 1.0, DIP 0.75, thumb IP 1.0 x the leader). Finger joint + flexes "
            f"toward the palm; thumb_rotation + opposes; built pose is a relaxed half-curl (MCP 25, PIP 30, DIP 20 deg "
            f"from straight), so 'open' is about -25 on each finger drive. Head module interface: the head mounts on the "
            f"neck_pitch output (parent neck_bracket, axis +Y at the neck_pitch origin), straddling the STS3250 faces "
            f"with a {_len('neck_pitch') + 2 * GAP:.1f} mm inner yoke gap, so a screen head or an expressive head can "
            f"be swapped there. Built standing, arms hanging straight down, "
            f"every joint at 0. Frame: +X forward, +Y left, +Z up, soles on z=0; joint origins and axes in that frame "
            f"and pose. Signs (right-hand rule): pitch about +Y (shoulder - raises the arm forward, elbow - flexes, "
            f"knee + flexes, neck + looks down); roll about +X (+ moves the hand/foot to +Y); yaw about +Z. The right "
            f"side mirrors roll and yaw limits. Arm and leg actuators are catalog-size proxy cylinders; electronics and camera are proxy boxes with "
            f"assumed masses. Standing centre of mass ({com[0]:.0f}, {com[1]:.0f}, {com[2]:.0f}) mm; support box "
            f"x {x0:.0f}..{x1:.0f}, y {y0:.0f}..{y1:.0f} mm."),
        "requirements": {
            "task": "Stand, walk, squat and pick up light objects with two five-finger hands; full-body Wave 2 robot",
            "payload_kg": 0.5,
            "reach_mm": round(reach),
            "height_mm": round(bb.max.Z),
            "mass_budget_kg": 45,
            "torque_margin_target": 1.5,
        },
        "parts": parts,
        "joints": joints,
        "assets": {"cad_module": "cad/templates/humanoid.py", "glb": "portal/public/models/humanoid.glb"},
        "expressions": {"screen": {"part": "display_face", "width_mm": DISPLAY_AA[0], "height_mm": DISPLAY_AA[1],
                                   "resolution_px": list(DISPLAY_PX)}},
        "estimates": {
            "total_mass_kg": round(summ["total_kg"], 1),
            "actuator_mass_kg": round(act_kg, 2),
            "notes": (f"Catalog actuator masses ({act_kg:.2f} kg) + PA12-CF printed parts at "
                      f"{PRINT_G_PER_CM3} g/cm3 of modelled volume ({summ['by_kind'].get('printed', 0):.2f} kg) + "
                      f"electronics and sensors as assumed ({summ['by_kind'].get('electronics', 0) + summ['by_kind'].get('sensors', 0):.2f} kg), "
                      f"+{MISC_FRACTION:.0%} for fasteners, bearings and wiring. Computed by "
                      f"`cad run cad/templates/humanoid.py --mass`."),
        },
    }
    if head == "expressive":
        mspec = rig.head_spec
        out["id"] = "humanoid_expressive"
        out["name"] = "Daedalus humanoid with expressive face"
        out["summary"] = "The humanoid with a lifelike expressive face instead of a screen"
        desc = re.sub(r"Face display:.*?eye-brow height\. ",
                      "Head: the Eva-inspired expressive head of cad/modules/expressive_head.py (silicone mask pulled by "
                      "12 wire muscles, two-servo jaw, eyes with cameras and eyelids, microphones, speaker, Pi 5), "
                      "moved onto the neck_pitch axis, its neck_adapter the child of neck_pitch in place of the screen "
                      "head; its joint names are unchanged and its expressions block is carried over below. ", out["description"])
        desc = desc.replace("whose face is a display", "carrying the expressive head")
        desc = desc.replace("so a screen head or an expressive head can be swapped there", "where the expressive head is mounted")
        desc += (" Expressive-head signs: jaw + opens, eyelid_upper + closes, eye_pitch + looks down, eye_yaw + looks "
                 "left; muscle slides move the skin along their axis.")
        out["description"] = desc
        out["requirements"]["task"] = ("Stand, walk, squat and pick up light objects with two five-finger hands, and show "
                                       "the six basic emotions on a silicone face; full-body Wave 3 robot")
        out["assets"] = {"cad_module": "cad/templates/humanoid.py", "glb": "portal/public/models/humanoid_expressive.glb"}
        out["expressions"] = mspec["expressions"]
        out["estimates"]["notes"] = out["estimates"]["notes"].replace("humanoid.py --mass`", "humanoid.py --head expressive --mass`") + \
            f" Head parts come from cad/modules/expressive_head.py (head module {mspec['estimates']['total_mass_kg']} kg standalone)."
    if getattr(rig, "ankle", "serial") == "parallel":
        g = rig.leg_g
        out["id"] += "_parallel_ankle"
        out["name"] += " (parallel ankle)"
        out["summary"] += "; RSU parallel ankles (Wave 4 prototype)"
        out["description"] += (
            " Ankles (Wave 4 prototype): RSU parallel mechanism after Cervettini, Mauceri et al., Humanoids 2025 "
            "(arXiv:2509.16469). The foot hangs on a passive universal joint (ankle_pitch then ankle_roll, both through "
            f"U0, {g.Z_ANKLE:.0f} mm above the ground); two {g.ids['ankle_a']} motors in the shank (axes along Y, "
            f"{g.H_A:.0f} and {g.H_B:.0f} mm above U0) turn {legs.CRANK:.0f} mm cranks that drive rods down to ball "
            f"studs on the foot ({legs.CRANK:.0f} mm ahead of U0, {g.ROD_Y:.0f} mm either side). ankle_pitch and "
            "ankle_roll carry no actuator: the `transmissions` block maps their torques to the two motors "
            "(tau_motor = J^-T tau_joint, engine/ankle/rsu.py). The cranks and rods are recorded as fixed joints "
            "(a closed loop is not a tree). The knee stays at the serial legs' height, so everything above the knee "
            f"is unchanged; feet are {g.FOOT_W:.0f} mm wide so the rods' studs stay on the sole.")
        out["requirements"]["task"] = out["requirements"]["task"].replace("Wave 3 robot", "Wave 4 prototype (parallel ankle)")
        out["assets"] = {"cad_module": "cad/templates/humanoid.py",
                         "glb": f"portal/public/models/{out['id']}.glb"}
        out["estimates"]["notes"] = out["estimates"]["notes"].replace("--mass`", "--ankle parallel --mass`")
        out["transmissions"] = legs.transmissions(g, lambda side: (0.0, (1 if side == "left" else -1) * legs.HIP_Y,
                                                                    g.Z_ANKLE))
    if getattr(rig, "legs", "standard") == "dynamic":
        _dynamic_spec(out, rig.leg_g)
    return out, summ, dof


def _dynamic_spec(out, g):
    """Turn the parallel-ankle humanoid's spec into humanoid_dynamic's (id, texts, mass budget, assets)."""
    ma, mb = g.MOTORS["a"], g.MOTORS["b"]
    out["id"] = "humanoid_dynamic"
    out["name"] = "Daedalus humanoid, dynamic legs"
    out["summary"] = ("The expressive humanoid on faster, impact-tolerant legs for running, jumping and landing "
                      "(Wave 5, simulation only)")
    head, _ = out["description"].split(" Ankles (Wave 4 prototype):")
    out["description"] = head + (
        f" Legs (Wave 5, dynamic): {g.ids['knee']} at the knee, hip pitch and hip roll (20:1 planetary, back-drivable; no "
        f"harmonic drives in the legs), {g.ids['hip_yaw']} at hip yaw. Thigh {g.Z_HIP - g.Z_KNEE:.0f} mm, shank "
        f"{g.Z_KNEE - g.Z_ANKLE:.0f} mm (knee axis to U0). Ankles: RSU parallel mechanism after Cervettini, Mauceri et al., "
        "Humanoids 2025 (arXiv:2509.16469), motors staggered: the foot hangs on a passive universal joint (ankle_pitch then "
        f"ankle_roll, both through U0, {g.Z_ANKLE:.0f} mm above the ground); two {g.ids['ankle_a']} motors (axes along Y): a at "
        f"x {ma['x']:+.0f}, {ma['z']:.0f} mm above U0, {ma['crank']:.0f} mm crank pointing forward, outboard rod to a stud at x "
        f"{ma['stud_x']:.0f}; b at x {mb['x']:+.0f}, {mb['z']:.0f} mm above U0, {mb['crank']:.0f} mm crank pointing back, "
        f"inboard rod to a stud at x {mb['stud_x']:.0f}; rod planes {g.ROD_Y:.2f} mm either side. ankle_pitch and ankle_roll "
        "carry no actuator: the `transmissions` block maps their torques to the two motors (tau_motor = J^-T tau_joint, "
        "engine/ankle/rsu.py). The cranks and rods are recorded as fixed joints (a closed loop is not a tree). Knee flexion "
        f"stops at {g.limits['knee'][1]} deg; with the hip extended, motor a meets the hip roll bracket "
        f"earlier. Feet are {g.FOOT_W:.1f} mm wide.")
    out["requirements"]["task"] = ("Stand, walk, run at 1.5 m/s, jump 0.25 m and land from 0.3 m (targets, not yet shown), "
                                   "pick up light objects with two five-finger hands, and show the six basic emotions on a "
                                   "silicone face")
    out["requirements"]["mass_budget_kg"] = 48
    out["assets"] = {"cad_module": "cad/templates/humanoid.py", "glb": "portal/public/models/humanoid_dynamic.glb"}
    out["estimates"]["notes"] = out["estimates"]["notes"].replace("--ankle parallel --mass`", "--ankle parallel --legs dynamic --mass`")
    for tr in out["transmissions"]:
        tr["source"] = "cad/templates/biped.py (LEG_GEOMETRY_DYNAMIC); kinematics engine/ankle/rsu.py; after arXiv:2509.16469"


if __name__ == "__main__":
    HEAD = sys.argv[sys.argv.index("--head") + 1] if "--head" in sys.argv else "screen"
    ANKLE = sys.argv[sys.argv.index("--ankle") + 1] if "--ankle" in sys.argv else "serial"
    LEGS = sys.argv[sys.argv.index("--legs") + 1] if "--legs" in sys.argv else "standard"
    if "--spec" in sys.argv or "--mass" in sys.argv:
        rig, L = build(HEAD, ANKLE, LEGS)
        data, summ, dof = spec(rig, L, HEAD)
        if "--spec" in sys.argv:
            path = REPO / "spec" / "examples" / f"{data['id']}.robot.json"
            path.write_text(json.dumps(data, indent=2) + "\n")
            print(f"wrote {path.relative_to(REPO)}: {len(data['parts'])} parts, {len(data['joints'])} joints, {dof} DoF")
        print(json.dumps({k: v for k, v in summ.items() if k != "rows"}, indent=1, default=float))
        print(json.dumps({k: round(v, 3) for k, v in L.items()}, indent=1))
        for r in sorted(summ["rows"], key=lambda r: -r["kg"])[:15]:
            print(f"  {r['label']:32s} {r['kg']:.3f} kg  {r['kind']}")
    elif LEGS == "dynamic":
        humanoid_dynamic()
    elif ANKLE == "parallel":
        humanoid_expressive_parallel_ankle()
    elif HEAD == "expressive":
        humanoid_expressive()
    else:
        humanoid()
