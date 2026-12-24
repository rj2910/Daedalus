"""Daedalus streamlined humanoid, phase 1: the skeleton (joint positions, motor cylinders, simple links; no covers).

A slim humanoid with the proportions of current 1.3 m machines (docs/plans/STREAMLINED_HUMANOID_PLAN.md). What differs
from humanoid.py: the hip runs pitch -> roll -> yaw, so the hip pitch motors lie inside a narrow pelvis and the yaw
motor sits in the thigh; the shoulder pitch motors lie inside the torso; the two ankle motors of the RSU parallel
ankle drive rods behind the ankle. The waist has yaw, then roll and pitch on the
same kind of linkage; the wrist has roll, pitch and yaw. biped.py and humanoid.py are not edited: the five-finger hand, the rig and the
geometry helpers are imported from humanoid.py.

Frame and signs as humanoid.py: +X forward, +Y left, +Z up, soles on z = 0. Pitch about +Y (hip - swings the leg
forward, knee + flexes, ankle - lifts the toe, shoulder - raises the arm, elbow - flexes), roll about +X (+ moves the
left limb out), yaw about +Z. Every joint is 0 as built. The built arms lean ARM_TILT out from the vertical so that the
hands hang outside the hips: shoulder_roll is measured from there, and the arm's other axes lean with it.
Units: millimetres, degrees.

    cad run cad/templates/streamlined.py
    cad run cad/templates/streamlined.py --spec     # writes spec/examples/humanoid_streamlined.robot.json
"""
import json
import math
import os
import sys
from pathlib import Path

import build123d as bd
from cad import model
from cad.build123d import free, gear_pair, mechanism_state

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import humanoid as H  # noqa: E402  (hand, rig and helpers; never edited here)
_MODULES = _HERE.parent / "modules"           # converter_bracket.py and relay_mount.py: imported where used, as they import this file
if str(_MODULES) not in sys.path:
    sys.path.insert(0, str(_MODULES))
import streamlined_bolts  # noqa: E402

rsu = H.legs.rsu
REPO = H.REPO
_box, _cyl, _tag, _round_z = H._box, H._cyl, H._tag, H._round_z
CATALOG = H.CATALOG

# ---- Motors ---------------------------------------------------------------------------------------
MOTOR = {
    "hip_pitch": "myactuator-x10-200", "hip_roll": "myactuator-rh-25", "hip_yaw": "myactuator-x8-120",
    "knee": "myactuator-x10-200", "ankle_a": "myactuator-x8-120", "ankle_b": "myactuator-x8-120",
    "waist_yaw": "myactuator-x6-60", "waist_a": "myactuator-x8-120", "waist_b": "myactuator-x8-120",
    "shoulder_pitch": "myactuator-x6-60", "shoulder_roll": "myactuator-x6-60", "shoulder_yaw": "myactuator-x4-36-l",
    "elbow": "myactuator-x4-36-l", "wrist_roll": "feetech-sts3250",
    "wrist_pitch": "feetech-sts3250", "wrist_yaw": "feetech-sts3250",       # these two through WRIST_BELT
    "neck_yaw": "feetech-sts3250", "neck_pitch": "feetech-sts3250",
}


def R(j):
    return CATALOG[MOTOR[j]]["size_mm"]["diameter"] / 2


def flange(j, r):
    """Radius of a plate bolted to joint j's output, refused if the motor's bolt circle (catalog `mount`) would miss it."""
    m = CATALOG[MOTOR[j]]["mount"]
    need = m["output_bolt_circle_mm"] / 2 + 1.1 * float(m["bolt_size"][1:])
    assert r >= need, f"{j}: output plate radius {r} mm, its bolts need {need:.1f} mm"
    return r


def LEN(j):
    return CATALOG[MOTOR[j]]["size_mm"]["length"]


# Limits (deg), left side; the right mirrors roll and yaw.
LIMITS = {
    "hip_pitch": (-110, 40), "hip_roll": (-20, 45), "hip_yaw": (-45, 45), "knee": (0, 150),
    "ankle_pitch": (-40, 40), "ankle_roll": (-20, 20), "waist_yaw": (-150, 150),
    "waist_roll": (-30, 30), "waist_pitch": (-30, 40),            # + pitch leans forward
    "shoulder_pitch": (-180, 60), "shoulder_roll": (0, 90), "shoulder_yaw": (-90, 90), "elbow": (-120, 0),
    "wrist_roll": (-150, 150), "wrist_pitch": (-90, 90), "wrist_yaw": (-90, 90),
    "neck_yaw": (-80, 80), "neck_pitch": (-30, 30),
}
# Leaning back and sideways together: the controller keeps |roll| / 30 + |back| / 30 <= 1.5 (a rod meets its motor beyond).
WAIST_BACK = 1.5

# ---- Proportions (mm) -----------------------------------------------------------------------------
BORE = 0.2                          # radial clearance of a pocket round a motor (housings are +/-0.1 mm)
TUBE_X = (-12.0, 46.0)              # thigh tube, fore and aft of the knee and yaw axes
REAR_ROOM = 12.0                    # behind the hip roll motor, whose connectors are on its rear face
GAP, PLATE = 1.0, 8.0
Z_U0 = 52.0                         # ankle universal joint
Z_KNEE = Z_U0 + 300.0               # shank 300
Z_HIP = Z_KNEE + 330.0              # thigh 330; hip pitch and roll axes cross at this height
PELVIS_R = R("hip_pitch") + 4       # the pelvis is a barrel round the two hip pitch motors
PELVIS_HW = 1 + LEN("hip_pitch")    # motors back to back, 2 mm apart, output faces outboard
Y_PLATE = PELVIS_HW + GAP + PLATE   # outer face of the hip pitch bracket's plate
Y_LEG = Y_PLATE + R("hip_roll")     # leg centre plane: the roll motor sits against that plate
YAW_DROP = 92.0                     # hip roll axis -> top of the yaw motor (room for the thigh to swing in under the pelvis)
WAIST_TOP = 5.0                     # waist flange thickness on top of the barrel
Z_WAIST = Z_HIP + PELVIS_R + WAIST_TOP
Z_YAW = Z_WAIST + LEN("waist_yaw")  # waist yaw output face
# Waist roll and pitch: the ankle's two-motor linkage upside down. The torso tilts on a universal joint just above the yaw
# motor; two motors back to back in the lower torso pull on rods down to the yaw bracket, behind the joint.
Z_UW = Z_YAW + 27.0                 # waist universal joint
Z_TORSO0 = Z_UW + 10.0
W_CRANK, W_BX, W_Y = 68.0, 50.0, 64.0   # crank; ball studs behind and beside the joint
W_BZ, W_H = -12.0, 68.8             # ball studs and motor axis, from the joint
Z_SHOULDER = 1085.0
Z_TORSO1 = 1130.0
TORSO_HW = 105.0                    # chest half-width
TORSO_LOW = (146.0, 180.0)          # waist section (x, y)
TORSO_CHEST = (150.0, 2 * TORSO_HW)
WALL = 4.0
Y_ARM = TORSO_HW + GAP + PLATE + R("shoulder_roll")
ARM_TILT = 16.0                     # built abduction of the arm
L_UPPER, L_FOREARM = 200.0, 108.0   # elbow to the end of the forearm tube, which holds the wrist roll servo
# Wrist pitch and yaw: HTD-3M toothed belts, 9 mm wide: teeth on the servo, teeth on the joint, teeth on the belt. The
# servo-to-joint distance follows from them; the servo's screws run in slots, +/-1 mm, to tension the belt.
WRIST_TEETH = {"wrist_pitch": (14, 35, 64), "wrist_yaw": (15, 30, 47)}
WRIST_BELT = {k: b / a for k, (a, b, _) in WRIST_TEETH.items()}        # reduction (the sizing engine sees the joint, not the servo)
BELT_W, BELT_T = 9.0, 2.4


def belt_radii(joint):
    return [n * 3.0 / (2 * math.pi) for n in WRIST_TEETH[joint][:2]]


def belt_centres(joint):
    """Pulley distance at which an open belt of this many teeth is taut."""
    (r1, r2), ln = belt_radii(joint), 3.0 * WRIST_TEETH[joint][2]
    c = ln / 4
    for _ in range(50):
        a = math.asin((r2 - r1) / c)
        c += (ln - (2 * c * math.cos(a) + math.pi * (r1 + r2) + 2 * a * (r2 - r1))) / 2
    return c


def belt_part(joint, small, large, off, axis):
    """The belt round both pulleys (teeth not drawn): `small` and `large` are their z, `off` the belt's middle along `axis`."""
    r1, r2 = belt_radii(joint)
    c, up = abs(small - large), 1 if small > large else -1

    def loop(e):
        a = math.asin((r2 - r1) / c)
        pts = [(math.cos(a) * r, math.sin(a) * r + d) for r, d in ((r2 + e, 0), (r1 + e, c))]
        poly = bd.make_face(bd.Polyline(pts[0], pts[1], (-pts[1][0], pts[1][1]), (-pts[0][0], pts[0][1]), close=True))
        return bd.extrude(poly + bd.Circle(r2 + e) + bd.Pos(0, c) * bd.Circle(r1 + e), BELT_W / 2, both=True)
    b = loop(BELT_T / 2) - bd.Pos(0, 0, 0) * loop(0.05)
    b = bd.Rot(90 * up, 0, 0) * b                         # belt plane x-z, its thickness along y
    if axis == "x":
        b = bd.Rot(0, 0, 90) * b
    return b


WRIST_Y = belt_centres("wrist_yaw")                       # pitch axis -> yaw axis (the yaw servo lies on the pitch axis)
P_OFF = 5.0                                               # the pitch servo's shaft sits this far forward; more, and its belt meets the bent hand
P_DZ = math.sqrt(belt_centres("wrist_pitch") ** 2 - P_OFF ** 2)
WRIST_P, PALM_D = 18.0 + P_DZ, 17.0                       # tube end -> pitch axis; yaw axis -> palm
CRANK = 60.0                        # ankle crank = fore-aft offset of the ball studs, behind the ankle
CRANK_IN, CRANK_T = 40.0, 7.0       # crank plate from the leg's centre plane
ROD_Y = CRANK_IN + CRANK_T + 5.0
ROD_Z = -10.0
BALL_R = 6.5                        # ankle and waist rod balls, 13 mm: DIN 71802 size 13 ball joints, M8
FOOT_X0, FOOT_X1, FOOT_T, FOOT_W = -85.0, 130.0, 12.0, 2 * (ROD_Y + 6)
KNEE_BOX_TOP = Z_KNEE - R("knee") - 2
H_A = KNEE_BOX_TOP - PLATE - 1 - R("ankle_a") - Z_U0          # ankle motors stacked under the knee
H_B = H_A - R("ankle_a") - R("ankle_b") - 1
HEAD_TOP = 1320.0
# Shin cover: a printed shell over the open front of the carbon shin channel (x 56-82, +/-30 about the leg), 2 mm thick, held by four M3 screws
# into rivet nuts in the channel's side flanges. The only cover the robot carries (the owner left the covers above the knee off, 22 Dec 2026).
COVER_X, COVER_HW, COVER_T = (64.0, 85.5), 33.5, 2.0       # 1.5 mm clear of the channel all round (its corners, the rivet nuts' heads)
COVER_Z = (Z_U0 + 32.0, KNEE_BOX_TOP + 14.0)                # the channel runs from z_fork (Z_U0 + 28) to KNEE_BOX_TOP + 18
COVER_SCREW_Z = (Z_U0 + 70.0, Z_U0 + 240.0)
C_COVER = "#D9DDE2"

# size (x, y, z), kg, centre (x, y), bottom z: as humanoid.py, re-proportioned to lie over the waist motors. The battery's space is 33 mm high
# (the 12S1P pack of 21700 cells is 22 mm of cells, plus wrap and its board): 1.2 mm under it for the straps, above the waist frame. The boards
# stand on 3 mm spacers over the tray, so the straps pass under them.
ELEC = {
    "battery": ((130.0, 168.0, 33.0), 1.40, (0.0, 0.0), 968.8),
    # layout C (owner, 23 Dec): the computer turned so its I/O edge faces +y (the robot's left), 2.5 mm back to clear the relay coil
    # converter's bracket, its fan between the shoulder motors; the IMU upright on a printed bracket at the tray's front right corner
    "compute": ((103.0, 90.9, 34.8), 0.175, (-2.5, 0.0), 1007.3), "imu": ((10.0, 30.0, 30.0), 0.02, (61.0, -67.0), 1010.0),
}
# Bus adapters (ODrive USB-CAN, 36.14 x 40.16 x 13.65 mm cased, 11.8 g, M2.5 holes on 25 x 32 mm: ODrive's datasheet page; USB-C at one
# short end, CAN (screw terminal, JST-GH beside it) at the other: ODrive's datasheet images) and the USB hubs (Adafruit 5997, 20.32 x
# 31.59 mm, M2.5 holes on 15.24 x 25.4 mm: Adafruit's STEP). Layout C option 1 (owner, 23 Dec): three stand upright on a printed plate on
# the lower back panel, plugs up and down (11 mm of cable room each way); three stand on edge, side by side, in a printed rack on the
# tray where the computer was, plugs fore and aft (13.7 mm each way), with the two hubs flat on the rack in front of them.
# name: (size x, y, z), kg, centre (x, y), bottom z. The hubs' height (4.5 mm) is ours; their mass is an estimate.
BUS_PANEL = {f"bus_adapter_{i + 1}": ((13.65, 36.14, 40.16), 0.0118, (-56.175, y), 917.0) for i, y in enumerate((-36.4, 0.0, 36.4))}
BUS_TRAY = {f"bus_adapter_{i + 4}": ((40.16, 13.65, 36.14), 0.0118, (-24.22, y), 1006.2) for i, y in enumerate((-80.05, -66.25, -52.45))}   # top 0.26 under the torso's rail cut
HUBS = {f"usb_hub_{i + 1}": ((31.59, 20.32, 4.5), 0.004, (26.3, y), 1009.2) for i, y in enumerate((-76.6, -56.0))}
ELEC.update(BUS_PANEL); ELEC.update(BUS_TRAY); ELEC.update(HUBS)
AL_G_CM3 = 2.70                     # 6061 / 7075
CF_G_CM3 = 1.60                     # carbon-fibre laminate, about 60 % fibre
C_CARBON, C_STEEL = "#2A2D31", "#B9BEC4"
STEEL_G_CM3, BUSH_G_CM3 = 7.85, 1.46   # hardened pins; iglidur G bushings
PRINT_G_CM3 = H.PRINT_G_PER_CM3
PRINTED = ("torso", "head", "palm_", "finger_", "converter_bracket", "relay_mount", "cable_drum", "drum_hub", "imu_bracket", "bus_plate", "bus_rack",
           "brake_guard")
CARBON = ("thigh_tube_", "shank_plate_", "forearm_tube_", "electronics_tray")         # every other structural part is aluminium
PAYLOAD_KG = 1.0                    # per hand, as engine/sizing/poses/humanoid.realistic.json describes it
# Allowance for covers that are not drawn (kg per part, left and right alike). None is left: the owner left the covers above the knee off on
# 22 Dec 2026 (1.5 kg, for the knee's margin; handoff/streamlined/CAD_OPEN_ITEMS.md), and the shin covers are drawn (cover_shank_*, about
# 0.05 kg each, in place of the 0.25 kg each allowed until then). Was torso 0.60, pelvis 0.10, head 0.06, link_thigh 0.25, link_shank 0.25,
# link_upper 0.07, link_forearm 0.05.
COVERS = {}
COVER_G_CM3 = 1.01                  # PA12, printed solid (MJF): the covers are thin shells, no infill
NYLON_G_CM3 = 1.14                  # nylon spacers; the straps' webbing is counted at the same density (it is lighter)


# Front of each motor, from the maker's 3D files: the housing's screw face lies `back` mm behind the output face, round a turning
# boss of radius `boss`. A ring `thk` mm thick, from radius `rin`, fits in that step.
RING = {"myactuator-x8-120": dict(back=3.0, boss=32.0, rin=33.5, thk=3.0), "myactuator-x6-60": dict(back=3.0, boss=26.5, rin=27.8, thk=3.0),
        "myactuator-x10-200": dict(back=9.5, boss=53.5, rin=54.5, thk=5.0), "myactuator-x4-36-l": dict(back=3.0, boss=17.5, rin=18.6, thk=3.0),
        "myactuator-rh-25": dict(back=17.5, boss=42.5, rin=43.6, thk=6.0)}


def out_sign(joint, label=""):
    """Which way along its axis a motor's output faces (+1 / -1)."""
    s = -1 if label.endswith("_right") else 1
    return {"hip_roll": 1, "hip_yaw": -1, "waist_yaw": 1, "waist_a": 1, "waist_b": -1, "shoulder_roll": 1, "shoulder_yaw": -1, "ankle_b": -s}.get(joint, s)


def lip(joint, at, axis, sg, r=None):
    """The ring a motor's housing screws to; `at` is the motor's centre, `r` its outer radius (default: flush with the motor)."""
    m, c = RING[MOTOR[joint]], list(at)
    c["xyz".index(axis)] += sg * (LEN(joint) / 2 - m["back"] + m["thk"] / 2)
    return _cyl(r or R(joint), m["thk"], c, axis) - _cyl(m["rin"], m["thk"] + 1, c, axis)


def limits(joint, side):
    lo, hi = LIMITS[joint]
    return (-hi, -lo) if side == "right" and joint.endswith(("roll", "yaw")) and not joint.startswith(("neck", "waist")) \
        else (lo, hi)


# Feetech STS3250, measured in the maker's 3D file. Local frame: z = output direction, from the mounting face; x = away from the
# body, from the shaft's axis. (x0, x1, half width, z0, z1): case, ridge round the shaft, covers of the motor end.
STS = ((-35.6, 9.6, 12.36, -32.0, 0.0), (-15.5, 9.6, 8.0, 0.0, 1.1), (-35.5, -21.0, 10.0, 0.0, 2.8), (-21.0, -15.5, 7.3, 0.0, 2.8),
       (-35.1, -15.9, 9.6, -33.8, -32.0), (-5.0, 5.0, 7.0, -33.8, -32.0))
STS_SCREWS = [(x, w) for x in (3.5, -17.2) for w in (10.25, -10.25)]             # M2, 4 mm deep, on the mounting face


def _servo_frame(at, out, body):
    return bd.Plane(bd.Vector(*at), x_dir=-bd.Vector(*body), z_dir=bd.Vector(*out))


def servo_shape(at, out, body, c=0.0):
    b = None
    for x0, x1, w, z0, z1 in STS:
        q = _box(x0 - c, x1 + c, -w - c, w + c, z0 - (0.0 if z0 == 0 else c), z1 + (0 if z1 == 0 else c))
        b = q if b is None else b + q
    b += _cyl(2.95 + c, 34.6, (0, 0, -34.6 / 2), "z")                             # idler stub behind
    b += _cyl(SPLINE["sts3250"][0] / 2 - 0.25 + c, 2.8, (0, 0, 1.4), "z")      # spline in front, drawn at its tooth roots (spline_cut)
    return _servo_frame(at, out, body) * b


def servo_mount_cut(at, out, body, t):
    """What a plate `t` mm thick on the mounting face must leave free: the covers, the output hub and four M2 screws."""
    q = _cyl(8, t + 1, (0, 0, t / 2), "z")
    for x0, x1, w, z0, z1 in STS[1:4]:
        q += _box(x0 - 0.3, x1 + 0.3, -w - 0.3, w + 0.3, -0.5, z1 + 0.3 if z1 < 2 else t + 0.5)
    for x, w in STS_SCREWS:
        q += _cyl(1.1, t + 1, (x, w, t / 2), "z")
    return _servo_frame(at, out, body) * q


# Servo outputs: our hubs take the torque on the servo's 25-tooth spline, in an internal spline cut by wire EDM, and an M3 (M2.3 on
# the STS3032) screw into the shaft holds them on. The maker's horn does not fit here: each servo is screwed to a plate on its output
# face, which leaves only about 1 mm of the spline above the plate, and the horn would sit over the servo's own mounting screws.
# Spline outside diameter from the makers' sheets (STS3250 5.9 mm, STS3032 4.95 mm). The tooth depth (0.25 mm) is not on them:
# check it on a real servo before the cut.
SPLINE = {"sts3250": (5.9, 25, "M3"), "sts3032": (4.95, 25, "M2.3")}
SCREW_HOLE = {"M3": (1.65, 2.9), "M2.3": (1.3, 2.3)}      # clearance and head counterbore radius


def spline_cut(kind, length, at, axis):
    """What the hub loses where the servo's spline goes in: the spline's teeth with 0.05 mm clearance, `length` long, centred at `at`."""
    od, n, _ = SPLINE[kind]
    ro, ri = od / 2 + 0.05, od / 2 - 0.25 + 0.05
    pts = [bd.Vector((ro if k % 2 == 0 else ri) * math.cos(math.pi * k / n), (ro if k % 2 == 0 else ri) * math.sin(math.pi * k / n), 0)
           for k in range(2 * n)]
    prism = bd.Pos(0, 0, -length / 2) * bd.extrude(bd.Face(bd.Wire.make_polygon(pts, close=True)), length)
    rot = {"x": bd.Rot(0, 90, 0), "y": bd.Rot(90, 0, 0), "z": bd.Rot(0, 0, 0)}[axis]
    return bd.Pos(*at) * rot * prism


def screw_path(kind, a, b, at, axis, head_at_b=True):
    """Clearance hole for the retaining screw along `axis` from `a` to `b` (coordinates on that axis), with its head sunk 3 mm at `b`."""
    r, rh = SCREW_HOLE[SPLINE[kind][2]]
    i = "xyz".index(axis)

    def c(u):
        q = list(at)
        q[i] = u
        return tuple(q)
    hole = _cyl(r, abs(b - a), c((a + b) / 2), axis)
    if head_at_b:
        d = 3.0 if b > a else -3.0
        hole += _cyl(rh, 3.2, c(b - d / 2 + (0.1 if b > a else -0.1)), axis)
    return hole


class Rig(H.Rig):
    def servo(self, label_joint, at, out, body, parent):
        """`at`: shaft axis at the mounting face; `out`: output direction; `body`: where the case extends."""
        a = self.add(_tag(servo_shape(at, out, body), f"actuator_{label_joint}", H.C_MOTOR))
        self.fasten(f"{label_joint}_mount", parent, a, origin=at, axis=out)
        return a

    def actuator(self, joint, label_joint, at, axis, parent):
        if MOTOR[joint] in RING:                          # housing, then the turning boss
            m, i, sg = RING[MOTOR[joint]], "xyz".index(axis), out_sign(joint, label_joint)
            c, b = list(at), list(at)
            c[i] -= sg * m["back"] / 2
            b[i] += sg * (LEN(joint) - m["back"]) / 2
            body = _cyl(R(joint), LEN(joint) - m["back"], c, axis) + _cyl(m["boss"], m["back"], b, axis)
        else:
            body = _cyl(R(joint), LEN(joint), at, axis)
        a = self.add(_tag(body, f"actuator_{label_joint}", H.C_MOTOR))
        self.fasten(f"{label_joint}_mount", parent, a, origin=at, axis=H.AXIS_VEC[axis])
        return a

    def revolute(self, name, parent, child, at, axis, rng, actuator=None, **kw):
        if child.label.startswith("palm_"):               # H.hand hangs the palm on the wrist roll; here it hangs on the yaw
            side = child.label[5:]
            name, axis, rng, actuator = f"wrist_yaw_{side}", "x", limits("wrist_yaw", side), MOTOR["wrist_yaw"]
        super().revolute(name, parent, child, at, axis, rng, actuator, **kw)


# ---- Pelvis and legs ------------------------------------------------------------------------------
def pelvis_part():
    hw = PELVIS_HW
    p = _cyl(PELVIS_R, 2 * hw, (0, 0, Z_HIP), "y")
    p += _round_z(_box(-44, 44, -44, 44, Z_HIP + 45, Z_WAIST), 12)
    p -= _round_z(_box(-38, 38, -38, 38, Z_HIP, Z_WAIST - WAIST_TOP), 8)
    p -= _cyl(R("hip_pitch") + BORE, 2 * hw + 2, (0, 0, Z_HIP), "y")
    p += _cyl(R("hip_pitch") + 1, 2, (0, 0, Z_HIP), "y") - _cyl(40, 3, (0, 0, Z_HIP), "y")   # web between the motors
    p -= _box(-PELVIS_R - 5, -40, -26, 26, Z_HIP - 18, Z_HIP + 18)      # rear window: plugs and cables of both hip pitch motors
    return _tag(p, "pelvis", H.C_STRUCT)


def rsu_legs(side):
    s = 1 if side == "left" else -1
    # psi = +90: motor axis along +Y, alpha = 0 puts the crank horizontal, pointing back (-X).
    return [{"name": n, "a_mm": [0.0, o * s * ROD_Y, h], "b_mm": [-CRANK, o * s * ROD_Y, ROD_Z], "psi_deg": 90.0,
             "crank_mm": CRANK, "rod_mm": h - ROD_Z} for n, o, h in (("a", 1, H_A), ("b", -1, H_B))]


ANKLE = {side: rsu.from_transmission({"legs": rsu_legs(side)}) for side in ("left", "right")}


def waist_legs():
    # In the torso's frame turned 180 deg about z. The torso moves over the linkage's foot here, so the foot turns by minus
    # the waist's angles; in the turned frame that reads as plus, which is what rsu.py and the sizing engine expect.
    return [{"name": n, "a_mm": [-(W_CRANK - W_BX), -o * W_Y, W_H], "b_mm": [W_BX, -o * W_Y, W_BZ], "psi_deg": -90.0,
             "crank_mm": W_CRANK, "rod_mm": W_H - W_BZ} for n, o in (("a", 1), ("b", -1))]


WAIST = rsu.from_transmission({"legs": waist_legs()})


def with_linkage(q):
    """`q` plus the crank and rod angles its ankle and waist angles need."""
    out = dict(q)
    roll, pitch = (math.radians(q.get(f"waist_{a}", 0.0)) for a in ("roll", "pitch"))
    for n, lg, al in zip("ab", WAIST.legs, WAIST.ik(roll, pitch)):
        tip, u = lg.crank_tip(al), lg.rod_end(roll, pitch)
        beta = math.atan2(u[0] - tip[0], -(u[2] - tip[2]))
        out[f"waist_{n}"] = round(math.degrees(al), 4)
        out[f"waist_rod_{n}"] = round(math.degrees(beta - al), 4)
    for side, ank in ANKLE.items():
        roll, pitch = (math.radians(q.get(f"ankle_{a}_{side}", 0.0)) for a in ("roll", "pitch"))
        for n, lg, al in zip("ab", ank.legs, ank.ik(roll, pitch)):
            tip, u = lg.crank_tip(al), lg.rod_end(roll, pitch)
            beta = math.atan2(-(u[0] - tip[0]), -(u[2] - tip[2]))
            out[f"ankle_{n}_{side}"] = round(math.degrees(al), 4)
            out[f"ankle_rod_{n}_{side}"] = round(math.degrees(beta - al), 4)
    return out


def _rib(x0, x1, y, w, z0, z1):
    """A triangular rib in a plane across y: full width x0..x1 at z0, nothing at z1."""
    face = bd.make_face(bd.Polyline((x0, 0, z0), (x1, 0, z0), (x1, 0, z0 + 4), (x0, 0, z1), close=True))
    return bd.Pos(0, y, 0) * bd.extrude(face, w / 2, dir=(0, 1, 0), both=True)


# ---- Idler bearings -------------------------------------------------------------------------------
# A motor's output turns on one face only. The fork arm on the other side runs on a ball bearing. Order of assembly: the motor goes
# into its ring from behind, the strap is screwed on behind it, the fork slides over both, and the bearing and its pin go in last,
# from outside. (The motors' rear covers are not structural.)
BEARING = {"hip_roll": "6902", "knee": "6902", "shoulder_roll": "6901", "elbow": "6901"}
BEARING_MM = {"6901": (12.0, 24.0, 6.0, 0.011), "6902": (15.0, 28.0, 7.0, 0.016)}          # bore, outside, width, kg
PIN_THREAD = {"6901": 10.0, "6902": 12.0}                # M10x1 and M12x1, in the strap
STRAP, IDLER = 4.0, 5.0             # strap thickness; motor's rear face -> fork arm (0.4 + strap + 0.6)
SEAT = 0.5                          # the strap's boss stands this proud and takes the bearing's inner ring; the fork clears it by 0.1


def _along(at, axis, sg, r, a, b):
    """Cylinder round `axis` from a to b mm past `at`, counted along sg."""
    c = list(at)
    c["xyz".index(axis)] += sg * (a + b) / 2
    return _cyl(r, b - a, c, axis)


def strap_seat(strap, joint, at, axis, sg, t=STRAP):
    """The strap with the boss and the threaded hole for joint's pin. `at` is the strap's outer face on the joint axis."""
    k = BEARING[joint]
    return strap + _along(at, axis, sg, BEARING_MM[k][0] / 2 + 1.6, -0.5, SEAT) - _along(at, axis, sg, PIN_THREAD[k] / 2, -t - 1, SEAT + 1)


def idler_bearing(rig, joint, side, arm_part, strap, at, axis, sg, t=STRAP):
    """The bearing, pressed into `arm_part`, and the steel pin screwed into `strap` from outside; its head clamps the inner ring."""
    k = BEARING[joint]
    d, o, w, _ = BEARING_MM[k]
    ring = _along(at, axis, sg, o / 2, SEAT, SEAT + w) - _along(at, axis, sg, d / 2, 0, SEAT + w + 1)
    rig.fasten(f"bearing_{joint}_{side}_fit", arm_part, rig.add(_tag(ring, f"bearing_{joint}_{side}", "#C9CED2")), origin=tuple(at))
    p = _along(at, axis, sg, PIN_THREAD[k] / 2, -t, SEAT) + _along(at, axis, sg, d / 2, SEAT, SEAT + w) + _along(at, axis, sg, d / 2 + 2, SEAT + w, SEAT + w + 2)
    p -= _along(at, axis, sg, 3.4, SEAT + w - 3, SEAT + w + 3)                        # 6 mm hexagon socket
    rig.fasten(f"pin_{joint}_{side}_fix", strap, rig.add(_tag(p, f"pin_{joint}_{side}", C_STEEL)), origin=tuple(at))


# ---- Universal joints -----------------------------------------------------------------------------
# (pin radius, thread radius of the side pins, cross half sizes x y z, lugs' inner and outer faces along x and y, head radius)
UJOINT = {"ankle": dict(r=6.0, th=5.0, box=(13.0, 20.0, 12.0), x=(14.0, 22.0), y=(21.0, 29.0), head=8.0, bush=1.0, fl=10.0, bore=3.0),
          "waist": dict(r=5.0, th=4.0, box=(13.0, 19.0, 9.0), x=(14.0, 22.0), y=(20.0, 25.0), head=6.5, bush=1.0, fl=8.5, bore=2.5)}


def ujoint(rig, name, at, fork_x, fork_y, join, tail="", sy=1):
    """Cross of a universal joint: one shaft slides through the x lugs and the cross, two threaded pins enter through the y lugs. All turn
    in flanged plain bushings. `join(cross)` adds the two joints before anything hangs on the cross; returns the cross."""
    u, (x0, y0, z0) = UJOINT[name], at
    bx, by, bz = u["box"]
    sh = lambda ax, sg, r, a, b: _along(at, ax, sg, r, a, b)
    c = _box(x0 - bx, x0 + bx, y0 - by, y0 + by, z0 - bz, z0 + bz) - _cyl(u["r"], 2 * bx + 2, at, "x")
    for s in (1, -1):
        c -= sh("y", s, u["r"], by - 4, by + 1) + sh("y", s, u["th"], u["r"] + 0.5, by)
    c -= _along(at, "z", 1, 1.65, 0, bz + 1)                                            # M4 set screw: the shaft turns with the cross
    cross = rig.add(_tag(c, f"{name}_cross{tail}", H.C_STRUCT))
    join(cross)
    sh_ = sh("x", 1, u["r"], -u["x"][1] - 2.5, u["x"][1]) + sh("x", 1, u["head"], u["x"][1], u["x"][1] + 2) - _cyl(u["bore"], 80, at, "x")
    rig.fasten(f"pin_{name}_shaft{tail}_fix", cross, rig.add(_tag(sh_, f"pin_{name}_shaft{tail}", C_STEEL)), origin=tuple(at))
    clip = sh("x", -1, u["r"] + 3, u["x"][1] + 0.2, u["x"][1] + 1.2) - _cyl(u["r"], 80, at, "x")
    rig.fasten(f"clip_{name}{tail}_fix", cross, rig.add(_tag(clip, f"clip_{name}{tail}", C_STEEL)), origin=tuple(at))
    for s, n in ((1, "a"), (-1, "b")):                                                  # a: left side, b: right side
        n = n if sy == 1 else {"a": "b", "b": "a"}[n]
        p = sh("y", s, u["r"], by - 4, u["y"][1]) + sh("y", s, u["th"], u["r"] + 1, by - 4) + sh("y", s, u["head"], u["y"][1], u["y"][1] + 2)
        p -= sh("y", s, 2.8, u["y"][1] - 3, u["y"][1] + 3)                              # 5 mm hexagon socket
        rig.fasten(f"pin_{name}_{n}{tail}_fix", cross, rig.add(_tag(p, f"pin_{name}_{n}{tail}", C_STEEL)), origin=tuple(at))
        for ax, part, m, (a, b) in (("x", fork_x, {"a": "front", "b": "rear"}["a" if s == 1 else "b"], u["x"]), ("y", fork_y, n, u["y"])):
            q = sh(ax, s, u["r"] + u["bush"], a, b) + sh(ax, s, u["fl"], a - 1, a) - _cyl(u["r"], 120, at, ax)
            rig.fasten(f"bushing_{name}_{m}{tail}_fit", part, rig.add(_tag(q, f"bushing_{name}_{m}{tail}", "#6B6F45")), origin=tuple(at))
    return cross


KNEE_STRAP_AT = [(67.3 * math.cos(math.radians(q)), 67.3 * math.sin(math.radians(q))) for q in (21, 45, 70, 95)]


def ring_band(joint, at, axis, sg, t, depth, window):
    """Band round the motor behind its ring and out to the ring's front, `t` thick, inside `window`: it holds the ring over a longer arc."""
    m, i, out = RING[MOTOR[joint]], "xyz".index(axis), None
    face = LEN(joint) / 2 - m["back"]                      # the ring's rear face, where the motor's shoulder sits
    for bore, a, b in ((R(joint) + BORE, -depth, 1), (R(joint) - 2, 0, m["thk"])):
        c = list(at)
        c[i] += sg * (face + (a + b) / 2)
        q = _cyl(R(joint) + t, b - a, c, axis) - _cyl(bore, b - a + 1, c, axis)
        out = q if out is None else out + q
    return out & window


HIP_RIB = (18.0, 38.0, 22.0, 44.0)    # hip pitch bracket gussets: x from, x to, out from the plate's face, height from the axis


def leg(rig, pelvis, side):
    s = 1 if side == "left" else -1
    y0 = s * Y_LEG

    def Y(a, b):
        return s * a, s * b

    def rev(name, parent, child, at, axis, motor=True, rng=None):
        rig.revolute(f"{name}_{side}", parent, child, at, axis, rng or limits(name, side),
                     MOTOR.get(name) if motor else None)

    # Hip pitch: motor in the pelvis, output outboard. Its bracket is a plate with a cradle for the roll motor.
    hp = (0, s * (1 + LEN("hip_pitch") / 2), Z_HIP)
    rig.actuator("hip_pitch", f"hip_pitch_{side}", hp, "y", pelvis)
    # The motor is screwed to this ring first; both slide into the barrel, and screws through the barrel's wall hold the ring.
    rig.fasten(f"hip_pitch_ring_{side}_fix", pelvis, rig.add(_tag(lip("hip_pitch", hp, "y", s), f"hip_pitch_ring_{side}", H.C_STRUCT)))
    roll_cut = _cyl(R("hip_roll"), LEN("hip_roll") + 60, (-30, y0, Z_HIP), "x")       # open behind: the motor comes in from there
    b = _cyl(flange("hip_pitch", 48), PLATE, (0, s * (Y_PLATE - PLATE / 2), Z_HIP), "y")
    b += _box(-32, 32, *Y(Y_PLATE - PLATE, Y_PLATE + 16), Z_HIP - 38, Z_HIP + 42)
    b -= _cyl(24, 60, (0, s * Y_PLATE, Z_HIP), "y")       # only the bolt ring is loaded
    # Gussets above and below the roll motor where the plate meets its front ring: d2fe5a2 opened the back so the motor slides in,
    # and the toe case fell from 3.2x to 2.0x, peaking here (perdix, 22 Dec). All outside the motor's radius: the slide-in path stays.
    x0, x1, dy, dz = HIP_RIB
    for sz in (1, -1):
        b += _box(x0, x1, *Y(Y_PLATE - PLATE, Y_PLATE + dy), *sorted((Z_HIP + sz * 10, Z_HIP + sz * dz)))
    b = b - roll_cut + lip("hip_roll", (0, y0, Z_HIP), "x", 1)
    xs = -LEN("hip_roll") / 2 - GAP - REAR_ROOM + 0.6      # strap behind the roll motor; the plugs sit above and below it
    b += (_box(xs, -24, *Y(Y_PLATE - PLATE, Y_PLATE), Z_HIP - 28, Z_HIP + 28) + _box(xs, -41.5, *Y(Y_PLATE - PLATE, Y_PLATE + 10), Z_HIP - 28, Z_HIP + 28) - roll_cut)
    b -= _box(xs - 1, xs + 6, *Y(Y_PLATE - PLATE - 1, Y_LEG), Z_HIP - 40, Z_HIP + 40)
    st = _box(xs, xs + 6, *Y(Y_PLATE - PLATE, Y_LEG), Z_HIP - 15, Z_HIP + 15) + _box(xs, xs + 6, *Y(Y_PLATE - PLATE, Y_PLATE + 32), Z_HIP - 22, Z_HIP + 22)
    st += _box(xs, xs + 6, *Y(Y_PLATE - PLATE, Y_PLATE + 8), Z_HIP - 28, Z_HIP + 28) + _cyl(15, 6, (xs + 3, y0, Z_HIP), "x")
    pitch_br = rig.add(_tag(b, f"hip_pitch_bracket_{side}", H.C_STRUCT))
    strap = rig.add(_tag(strap_seat(st, "hip_roll", (xs, y0, Z_HIP), "x", -1, 6), f"hip_strap_{side}", H.C_STRUCT))
    rig.fasten(f"hip_strap_{side}_fix", pitch_br, strap)
    rev("hip_pitch", pelvis, pitch_br, hp, "y")
    rig.actuator("hip_roll", f"hip_roll_{side}", (0, y0, Z_HIP), "x", pitch_br)

    # Hip roll: yoke fore and aft of the roll motor, carrying the yaw motor under it.
    xi = LEN("hip_roll") / 2 + GAP
    zt = Z_HIP - YAW_DROP
    xr = xi + REAR_ROOM                                   # the rear arm only holds a bearing; its gap is for the motor's plugs
    b = _cyl(R("hip_yaw") - 5.5, 6, (0, y0, zt + 3), "z") - _cyl(26, 7, (0, y0, zt + 3), "z")
    b += _box(34, xi + 6, y0 - 25, y0 + 25, zt, zt + 6) + _box(-xr - 5, -34, y0 - 20, y0 + 20, zt, zt + 6)
    b += _box(xi, 64, y0 - 20, y0 + 20, zt, zt + 6)       # the yaw motor's cup is screwed under this and the rear end
    b += _cyl(flange("hip_roll", 44), 6, (xi + 3, y0, Z_HIP), "x") + _box(xi, xi + 6, y0 - 25, y0 + 25, zt, Z_HIP)
    b -= _cyl(30, 9, (xi + 3, y0, Z_HIP), "x")
    b += _cyl(19, 7, (-xr - 3.5, y0, Z_HIP), "x") + _box(-xr - 5, -xr, y0 - 13, y0 + 13, zt, Z_HIP)
    b -= _cyl(14, 12, (-xr - 2.5, y0, Z_HIP), "x")
    for sy in (1, -1):                                    # ribs: the corners carry the whole leg load in bending
        b += _rib(xi + 5, xi + 16, y0 + sy * 22.5, 5, zt, zt + 66) + _rib(-xr - 4, -xr - 13, y0 + sy * 13, 5, zt, zt + 66)
        b += _rib(xi + 1, xi - 13, y0 + sy * 22.5, 5, zt + 5, zt + 22) + _rib(-xr - 1, -xr + 15, y0 + sy * 13, 5, zt + 5, zt + 24)
    roll_br = rig.add(_tag(b, f"hip_roll_bracket_{side}", H.C_STRUCT))
    rev("hip_roll", pitch_br, roll_br, (0, y0, Z_HIP), "x")
    idler_bearing(rig, "hip_roll", side, roll_br, strap, (xs, y0, Z_HIP), "x", -1, 6)
    zy = zt - LEN("hip_yaw")
    hy, ry = (0, y0, zt - LEN("hip_yaw") / 2), R("hip_yaw")
    rig.actuator("hip_yaw", f"hip_yaw_{side}", hy, "z", roll_br)
    # Cup: the ring under the motor, two legs up its front and back, feet screwed to the yoke from below.
    c = _cyl(ry + 3.5, LEN("hip_yaw"), hy, "z") & _box(-60, 60, y0 - 23, y0 + 23, zy, zt)
    c += _cyl(ry + 3.5, 9, (0, y0, zy + RING[MOTOR["hip_yaw"]]["back"] + 4.5), "z")        # hoop: the 3 mm ring alone bends between the legs
    c += _box(44, 64, y0 - 19, y0 + 19, zt - 6, zt) + _box(-62, -44, y0 - 19, y0 + 19, zt - 6, zt)
    for sy in (1, -1):                                    # ribs from the feet down the legs
        for x0, x1 in ((ry + 2, 64), (-ry - 2, -62)):
            c += _rib(x0, x1, y0 + sy * 2.0, 4, zt - 5, zt - 38)
    c = c - _cyl(ry + BORE, LEN("hip_yaw") + 2, hy, "z") + lip("hip_yaw", hy, "z", -1, ry + 1) + (lip("hip_yaw", hy, "z", -1, ry + 3.5) & _box(-60, 60, y0 - 19, y0 + 19, zy, zt))
    rig.fasten(f"hip_yaw_cup_{side}_fix", roll_br, rig.add(_tag(c, f"hip_yaw_cup_{side}", H.C_STRUCT)))

    # Thigh: flange on the yaw output, hollow beam, collar round the top and front of the knee motor.
    kr, kh = R("knee"), LEN("knee") / 2
    zc = Z_KNEE + kr + PLATE
    th = _cyl(flange("hip_yaw", 42), 6, (0, y0, zy - GAP - 3), "z") - _cyl(20, 7, (0, y0, zy - GAP - 3), "z")
    zt0, zt1 = zc, zy - GAP - 6                           # carbon tube, bonded over an aluminium spigot at each end
    a, c = TUBE_X                                         # in front of the knee axis: the calf folds in behind it
    tube = _round_z(_box(a, c, y0 - kh, y0 + kh, zt0, zt1), 10) - _round_z(_box(a + 3, c - 3, y0 - kh + 3, y0 + kh - 3, zt0, zt1), 7)
    for z0, z1 in ((zt0, zt0 + 14), (zt1 - 14, zt1)):
        th += _round_z(_box(a + 3, c - 3, y0 - kh + 3, y0 + kh - 3, z0, z1), 7) - _round_z(_box(a + 6, c - 6, y0 - kh + 6, y0 + kh - 6, z0, z1), 5)
    # Shell over the top and front of the knee motor, with a box under the tube.
    sh = _cyl(kr + 5, 2 * kh, (0, y0, Z_KNEE), "y") & _box(a, kr + 5, y0 - kh, y0 + kh, Z_KNEE + 20, zc)
    sh += _box(a, c, y0 - kh, y0 + kh, Z_KNEE + kr - 8, zc) - _box(a + 5, c - 5, y0 - kh + 5, y0 + kh - 5, Z_KNEE, zc + 1)
    for sy in (1, -1):
        sh -= _box(40, kr + 9, y0 + sy * 5, y0 + sy * (kh - 6), Z_KNEE + 26, Z_KNEE + 46)
    sh += _box(c - 13, c - 4, *Y(Y_LEG + kh - 26, Y_LEG + kh - 4), Z_KNEE + kr - 12, Z_KNEE + kr - 2)      # fills the sharp inner corner over the ring
    th += sh - _cyl(kr + BORE, 3 * kh, (0, y0, Z_KNEE), "y")
    k_at = (0, y0, Z_KNEE)
    th += lip("knee", k_at, "y", s) + (lip("knee", k_at, "y", s, kr + 4) & _box(a, kr + 5, y0 - kh, y0 + kh, Z_KNEE + 20, zc))
    # Strap on the motor's inner side, up and forward to the collar, where the shank never comes; it carries the idler pin.
    th += ring_band("knee", k_at, "y", s, 4.6, 14, _box(a + 0.5, kr + 6, y0 - kh, y0 + kh, Z_KNEE - 35, zc))      # the shank never comes to the front
    th += ring_band("knee", k_at, "y", s, 3.1, 14, _box(a - 4, kr, y0 - kh, y0 + kh, Z_KNEE - 41, zc))
    th += ring_band("knee", k_at, "y", s, 1.5, 14, _box(-45, kr - 2, y0 - kh, y0 + kh, Z_KNEE - 52, zc))       # thin run-out at both ends of the band
    ks = kh + 0.4 + STRAP
    fan = _cyl(kr + 5, STRAP, (0, y0 - s * (kh + 0.4 + STRAP / 2), Z_KNEE), "y") & _box(a, kr + 5, y0 - 60, y0 + 60, Z_KNEE + 20, zc)
    arm_ = bd.Pos(0, y0 - s * (kh + 0.4 + STRAP / 2), Z_KNEE) * bd.Rot(0, -45, 0) * _box(0, kr + 4, -STRAP / 2, STRAP / 2, -15, 15)
    th += (_cyl(kr + 5, 3.4, (0, y0 - s * (kh - 1.3), Z_KNEE), "y") & _box(a, kr + 5, y0 - 60, y0 + 60, Z_KNEE + 20, zc)) - _cyl(kr + BORE, 3 * kh, k_at, "y")
    st = (fan - _cyl(kr - 8, 3 * kh, k_at, "y")) + arm_ + _cyl(13, STRAP, (0, y0 - s * (kh + 0.4 + STRAP / 2), Z_KNEE), "y")
    for px, pz in KNEE_STRAP_AT:                          # bosses on the shell for the strap's screws
        boss = _cyl(4.8, 12, (px, y0 - s * (kh - 5.6), Z_KNEE + pz), "y")
        low = _box(-99, 99, y0 - 99, y0 + 99, Z_KNEE, zc)       # nothing above the collar: the carbon tube starts there
        th += (boss & low) - _cyl(kr + BORE, 3 * kh, k_at, "y")
        st += _cyl(4.8, STRAP, (px, y0 - s * (kh + 0.4 + STRAP / 2), Z_KNEE + pz), "y") & low
    for x, w in ((15.8, 22.5), (24.9, 11.6)):              # room for the heads of two screws going up to the hip yaw motor
        th -= _cyl(3.8, zy - GAP - 6 - zc, (x, y0 + s * w, (zy - GAP - 6 + zc) / 2), "z")
    thigh = rig.add(_tag(th, f"link_thigh_{side}", H.C_LINK))
    strap = rig.add(_tag(strap_seat(st, "knee", (0, y0 - s * ks, Z_KNEE), "y", -s), f"knee_strap_{side}", H.C_STRUCT))
    rig.fasten(f"knee_strap_{side}_fix", thigh, strap)
    rev("hip_yaw", roll_br, thigh, (0, y0, zy), "z")
    tb = rig.add(_tag(tube, f"thigh_tube_{side}", C_CARBON))
    rig.fasten(f"thigh_tube_{side}_bond", thigh, tb)
    rig.actuator("knee", f"knee_{side}", (0, y0, Z_KNEE), "y", thigh)

    # Shank: knee yoke, plate under the knee motor, front spine and clamps for the two ankle motors, ankle fork.
    ra, rb, mh = R("ankle_a"), R("ankle_b"), LEN("ankle_a") / 2
    za, zb, yi = Z_U0 + H_A, Z_U0 + H_B, kh + GAP
    z_fork = Z_U0 + 28
    tp = 8.0
    sh = _box(-18, ra + 8, *Y(Y_LEG - kh - IDLER - 7, Y_LEG + yi + 6), KNEE_BOX_TOP - tp, KNEE_BOX_TOP) - _box(-8, 28, y0 - 22, y0 + 22, 0, KNEE_BOX_TOP + 1)
    for sy in (1, -1):
        out = sy == s                                     # the motor's output turns outboard; the other arm holds a bearing
        yp = y0 + sy * (yi + 3 if out else kh + IDLER + 3)
        rd, hw, bore = (flange("knee", 42), 24, 27) if out else (19, 16, 14)
        arm_ = _cyl(rd, 6 if out else 7, (0, yp + (0 if out else sy * 0.5), Z_KNEE), "y") + _box(-hw - 2, hw - 2, yp - 3, yp + 3, KNEE_BOX_TOP - tp, Z_KNEE)
        for x in (-hw + 0.5, hw - 4.5):                   # edge ribs: the arms bend sideways when the foot is pushed in or out
            arm_ += _box(x - 2.5, x + 2.5, *sorted((yp + sy * 2, yp + sy * 9)), KNEE_BOX_TOP - tp + (0 if x > 0 else 16), Z_KNEE - (rd * 0.5 if out else bore + 4))      # clear of the bearing seat
        sh += _box(-8, ra + 8, *sorted((yp + sy * 2, yp + sy * 9)), KNEE_BOX_TOP - tp, KNEE_BOX_TOP)
        sh += arm_ - _cyl(bore, 12, (0, yp, Z_KNEE), "y")
        yf = y0 + sy * 25
        sh += _cyl(15, 8, (0, yf, Z_U0), "y") + _box(-15, 15, yf - 4, yf + 4, Z_U0, z_fork + 2)
    sh += _box(-17, ra + 8, y0 - 30, y0 + 30, z_fork, z_fork + 8) - _box(17, ra - 4, y0 - 18, y0 + 18, z_fork - 1, z_fork + 9)
    for zm in (za, zb):
        sh += _box(24, ra + 8, y0 - 30, y0 + 30, zm - 16, zm + 16) - _box(20, ra + 9, y0 - 18, y0 + 18, zm - 10, zm + 10)
    for zm, rm in ((za, ra), (zb, rb)):
        sh -= _cyl(rm + BORE, 2 * mh, (0, y0, zm), "y")
    for j, zm, o in (("ankle_a", za, s), ("ankle_b", zb, -s)):       # ring on the output side of each motor, on a lug from its clamp
        sh += _box(30, ra + 8, *sorted((y0 + o * 28, y0 + o * mh)), zm - 16, zm + 16) - _cyl(ra + BORE, 4 * mh, (0, y0, zm), "y")
        sh += lip(j, (0, y0, zm), "y", o) + (lip(j, (0, y0, zm), "y", o, ra + 4) & _box(30, ra + 8, y0 - mh, y0 + mh, zm - 16, zm + 16))
        sh += ring_band(j, (0, y0, zm), "y", o, 4, 12, _box(20, ra + 8, y0 - mh, y0 + mh, zm - 44, zm + 44))
    yo = s * (yi + 3)                                     # knee output arm: side beam and front wall, as the shin plate pulls in front of it
    sh += _box(-6, ra + 8, *Y(Y_LEG + abs(yo) + 2, Y_LEG + abs(yo) + 8), KNEE_BOX_TOP - 8, KNEE_BOX_TOP + 20)
    sh += _box(ra + 2, ra + 8, *Y(Y_LEG - 30, Y_LEG + abs(yo) + 8), KNEE_BOX_TOP - 20, KNEE_BOX_TOP + 18)
    for sy in (1, -1):                                    # the ankle pushes up well behind the shin plate: deep webs and posts carry that bending
        sh += _box(8, ra + 8, *sorted((y0 + sy * 22, y0 + sy * 29)), z_fork - 11, z_fork + 4)
        sh += _box(16, ra + 4, *sorted((y0 + sy * 22, y0 + sy * 29)), z_fork + 2, zb - 15) - _cyl(rb + 0.8, 2 * mh, (0, y0, zb), "y")      # up along the motor
        sh += _box(ra + 2, ra + 8, *sorted((y0 + sy * 18, y0 + sy * 30)), z_fork - 9, zb - 15)
    sh -= _cyl(7, 70, (0, y0, Z_U0), "y")                # plain bushings, 12 mm bore
    # Carbon channel down the shin, bolted to the clamps: the flanges stop it bending when the toes push.
    plate = _box(ra + 8, ra + 34, y0 - 30, y0 + 30, z_fork, KNEE_BOX_TOP + 18) - _box(ra + 12, ra + 37, y0 - 26.5, y0 + 26.5, z_fork - 1, KNEE_BOX_TOP + 19)
    shank = rig.add(_tag(sh, f"link_shank_{side}", H.C_LINK))
    rev("knee", thigh, shank, (0, y0, Z_KNEE), "y")
    cover = _round_z(_box(*COVER_X, y0 - COVER_HW, y0 + COVER_HW, *COVER_Z), 6) - _round_z(_box(COVER_X[0] - 1, COVER_X[1] - COVER_T, y0 - COVER_HW + COVER_T, y0 + COVER_HW - COVER_T, COVER_Z[0] - 1, COVER_Z[1] + 1), 4)
    idler_bearing(rig, "knee", side, shank, strap, (0, y0 - s * ks, Z_KNEE), "y", -s)
    pl = rig.add(_tag(plate, f"shank_plate_{side}", C_CARBON))
    rig.fasten(f"shank_plate_{side}_mount", shank, pl)
    rig.fasten(f"cover_shank_{side}_fix", pl, rig.add(_tag(cover, f"cover_shank_{side}", C_COVER)))
    rig.actuator("ankle_a", f"ankle_a_{side}", (0, y0, za), "y", shank)
    rig.actuator("ankle_b", f"ankle_b_{side}", (0, y0, zb), "y", shank)

    # Ankle: universal joint, foot, cranks and rods (built at crank angle 0).
    ft = _round_z(_box(FOOT_X0, FOOT_X1, y0 - FOOT_W / 2, y0 + FOOT_W / 2, 0, FOOT_T), 25)
    # Sole plate 4 mm thick with a 6 mm rim and a centre rib (a rubber sole will fill the pockets).
    for x0, x1 in ((FOOT_X0 + 6, -30), (-24, 24), (30, FOOT_X1 - 6)):
        ft -= _round_z(_box(x0, x1, y0 - FOOT_W / 2 + 6, y0 + FOOT_W / 2 - 6, -1, FOOT_T - 3), 18)
    for sx in (1, -1):
        ft += _cyl(14, 8, (sx * 18, y0, Z_U0), "x") + _box(sx * 14, sx * 22, y0 - 14, y0 + 14, FOOT_T - 0.01, Z_U0)
        ft += _cyl(6, Z_U0 + ROD_Z - FOOT_T, (-CRANK, y0 + sx * ROD_Y, (FOOT_T + Z_U0 + ROD_Z) / 2), "z")
        ft += bd.Pos(-CRANK, y0 + sx * ROD_Y, Z_U0 + ROD_Z) * bd.Sphere(BALL_R)
    for sy in (1, -1):                                    # ribs from the ankle lugs along the sole
        ft += _rib(20, 78, y0 + sy * 10, 5, FOOT_T - 1, FOOT_T + 24) + _rib(-20, -50, y0 + sy * 10, 5, FOOT_T - 1, FOOT_T + 24)
    ft -= _cyl(7, 46, (0, y0, Z_U0), "x")
    foot = rig.add(_tag(ft, f"foot_{side}", H.C_LINK))

    def join(cross):
        rev("ankle_pitch", shank, cross, (0, y0, Z_U0), "y", motor=False)
        rev("ankle_roll", cross, foot, (0, y0, Z_U0), "x", motor=False)
    ujoint(rig, "ankle", (0, y0, Z_U0), foot, shank, join, f"_{side}", s)
    for n, o, zm in (("a", s, za), ("b", -s, zb)):
        yc = y0 + o * (CRANK_IN + CRANK_T / 2)
        yr = y0 + o * ROD_Y
        c = _cyl(16, CRANK_T, (0, yc, zm), "y") + _cyl(flange(f"ankle_{n}", 32), CRANK_IN + 4 - mh, (0, y0 + o * (CRANK_IN + 4 + mh) / 2, zm), "y")
        c += _box(-CRANK, 0, yc - CRANK_T / 2, yc + CRANK_T / 2, zm - 9, zm + 9) + _cyl(9, CRANK_T, (-CRANK, yc, zm), "y")
        c += _cyl(4, abs(yr - yc), (-CRANK, (yr + yc) / 2, zm), "y") + bd.Pos(-CRANK, yr, zm) * bd.Sphere(BALL_R)
        crank = rig.add(_tag(c, f"ankle_crank_{n}_{side}", H.C_STRUCT))
        rev(f"ankle_{n}", shank, crank, (0, y0, zm), "y", rng=(-95, 95))
        lo, hi = Z_U0 + ROD_Z + BALL_R + 0.5, zm - BALL_R - 0.5
        rod = rig.add(_tag(_cyl(4, hi - lo, (-CRANK, yr, (hi + lo) / 2), "z"), f"ankle_rod_{n}_{side}", "#8A99A3"))
        rig.revolute(f"ankle_rod_{n}_{side}", crank, rod, (-CRANK, yr, zm), "y", (-120, 120))


# ---- Upper body -----------------------------------------------------------------------------------
SIDE, SIDE_Z = 5.0, 962.0
PANEL_X, PANEL_Z = -58.0, (896.0, 1114.0)                # torso back panel: everything behind this plane, between these heights
TRAY_Z, TRAY_T = 1001.9, 2.3
STRAP_X, STRAP_W, STRAP_T = (-27.0, 27.0), 20.0, 1.2     # battery straps: hook-and-loop webbing, 20 mm wide
SLOT_Y = (84.4, 86.4)               # their slots in the tray: beside the battery, inside the torso's rails (|y| > 87.5)
# Computer: NVIDIA Jetson Orin Nano developer kit (carrier P3768 with module P3767 and its fan heatsink). From NVIDIA's STEP
# (P3766-P3768SKU4-P3767ENVELOPE.stp) and its carrier board spec (SP-11324-001 v1.3, ch. 4 p29-30): carrier 100 x 79 x 1.57 mm, kit
# 103.0 x 90.9 x 34.8 mm (spec 103.00 x 90.50 x 34.77), 4.9 mm of it under the board, 0.175 kg. Corner holes 2.75 mm (M2.5) on
# 92 x 58 mm, 4 mm in from the side edges, 17 mm from the I/O edge (jack, USB, Ethernet) and 4 mm from the far one; a second pair at
# 86 mm makes the older 86 x 58 pattern. The box is the envelope; the board sits 4.9 mm up in it.
COMPUTE_IO = 1                      # its I/O edge faces +y: 42 mm of plug room to the rails, right-angle plugs (layout C)
_CX, _CY = ELEC["compute"][2]
COMPUTE_HOLES = [(_CX + sx * 46.0, _CY - COMPUTE_IO * dy) for sx in (-1, 1) for dy in (-26.56, 31.44)]   # kit y 0 and 58 from its envelope centre
IMU_HOLES = [(-77.0, 1015.0), (-57.0, 1035.0)]                            # M2.5 through the IMU into the bracket's upright (y, z)
IMU_BRACKET_SCREWS = [(50.0, -77.0), (50.0, -57.0)]                      # M3 up through the tray into its base, outside the tray window
COMPUTE_SPACER = 7.95               # under the computer (8 mm nominal): its underside parts (4.9 mm) plus the 3 mm the straps need; meets the board at 1012.2
BUS_PLATE = (-66.0, -63.0, -56.0, 56.0, 906.0, 968.0)    # printed plate on the panel: x, y, z; 5 mm off the panel's inner face, like the power board
BUS_PLATE_HOLES = [(y, z) for y in (-50.0, 50.0) for z in (911.0, 963.0)]   # M3 into heat-set inserts in printed bosses on the panel
BUS_RACK = (-52.0, 43.8, -87.0, -45.6, 1004.25, 1009.2)  # printed rack on the tray; grooves 2 mm deep hold the standing adapters
BUS_RACK_SCREWS = [(-48.5, -83.0), (-48.5, -50.0), (0.5, -50.0), (40.5, -83.0)]   # M3 up through the tray, outside its windows
def _adapter_holes(name):                                 # the 25 x 32 mm pattern on an adapter's broad face (its 13.65 mm axis)
    (sx, sy, sz), _, (x, y), z = ELEC[name]
    if name in BUS_PANEL: return [(x + sx / 2, y + a, z + sz / 2 + b) for a in (-12.5, 12.5) for b in (-16.0, 16.0)]
    return [(x + a, y + sy / 2, z + sz / 2 + b) for a in (-16.0, 16.0) for b in (-12.5, 12.5)]
BOARD_HOLES = COMPUTE_HOLES
SPACER_H = 3.0                      # nylon spacers under the boards: the straps (1.2 mm) pass under them

# Power board: a custom board, defined here (the circuit is in handoff/streamlined/POWER_BOARD.md). It stands upright inside the back
# panel, parts facing forward, on five printed bosses with M3 heat-set inserts, and comes off with the panel. Behind the computer and
# the bus board (x < -55) only low parts fit (LOW_D); above them (z > 1043) the parts may reach forward to the shoulder motors.
PB_X0, PB_T = -66.0, 1.6            # back face of the board (5 mm off the panel's inner face, x -71), board thickness (FR4, 4 oz copper)
PB_Y, PB_Z = 88.0, (1012.0, 1102.0)  # half width; bottom (clear of the battery, top z 1001.8) and top (under the panel's screw strip, 1105)
PB_HOLES = [(-83.0, 1017.0), (-83.0, 1097.0), (83.0, 1017.0), (83.0, 1040.0), (0.0, 1017.0)]   # the top-right one moved down from z 1097
                                    # (RECOM swap, 24 Dec): the converter's own mounting hole fell on it
PB_KG = 0.235                       # allowance: board 0.07, 12 V converter (RECOM 29 g; was the Bel's 62 g), its output fuse and crowbar, the fan frame,
                                    # computer converter, 6 V module, fuses and holders, capacitor, studs
# 12 V converter (owner, 24 Dec): RECOM RPMGQ12-20, from RECOM's sheet (REV 0/2022) pages 6-7: 56.40 x 36.83 x 15.0 mm, long side upright;
# pins in two rows 50.80 apart (input 1 +Vin, 2 CTRL, 3 -Vin at -7.62 / 0 / +7.62 across; output 7 +Vout -7.62, 6 +SENSE -3.81,
# 5 TRIM 0, 4 -Vout +7.62), 8.11 mm below the module: through the 1.6 mm board they stand 6.5 mm out of its back, past the panel
# 5 mm behind, so they are cut to 2.5 mm after soldering. Four 2.3 mm holes on 47.20 x 26.20 mm, M2 through the board.
RC_Y, RC_Z = (51.0, 87.83), (1045.6, 1102.0)
RC_C = ((RC_Y[0] + RC_Y[1]) / 2, (RC_Z[0] + RC_Z[1]) / 2)
RC_PINS = [(dy, -25.4, 0.51) for dy in (-7.62, 0.0, 7.62)] + [(-7.62, 25.4, 0.785), (-3.81, 25.4, 0.51), (0.0, 25.4, 0.51), (7.62, 25.4, 0.785)]
RC_HOLES = [(dy, dz) for dy in (-13.1, 13.1) for dz in (-23.6, 23.6)]
PIN_CUT = 2.5                       # pins left behind the board after cutting; the panel's inner face is 5.0 behind it
# Reserve fan (owner, 24 Dec; not fitted): a printed frame on the module's top, held by its four M2 screws, with four holes on 32 mm
# for a 40 x 40 mm 12 V fan blowing onto the module. Only a thin one fits: the left shoulder motor (40 mm round its axis at x 0,
# z 1085) leaves about 8 mm in front of the module, so a 40 x 40 x 10 fan does not (it reaches 6 mm into the motor). Drawn for a
# 6.8 mm fan, for example Orion OD4006-12HSS (40 x 40 x 6 mm, 6.8 in Farnell's copy of its sheet). Its lead goes down the frame's
# left edge to the 2-pin plug on the fused 12 V output, beside the module.
FAN_T, FAN_GAP, FAN_D, FAN_C = 1.5, 0.5, 6.8, (59.0, 1081.0)   # frame plate, air, fan depth, fan centre (y, z): 10 mm left of the module, 7 mm up, clear of the shoulder mount (y 79 up) and the shoulder cable clip (z 1053)
# Brake resistor (owner, 23 Dec, option A): 1.0 ohm aluminium-housed, Arcol HS100 1R J class (100 W on Arcol's heatsink; housing
# 65.2 x 47.5 x 24.1 mm from RS's listing), bolted with thermal compound to a 3 mm black-anodised aluminium plate that stands 6 mm off
# the back panel's outer face on four spacers, so air passes both faces. It must give 40 W continuous with the housing at 100 C, 50 J/K
# and a 1,170 J 1 s pulse. The plate is the smallest that passes the electrical session's 2x rule on the rise (coordinator, 23 Dec):
# five 585 J stops 30 s apart, our two-node estimate 14.5 K, doubled 29 K, under the 30 K from 40 C air to 70 C. 170 x 120 x 3 mm,
# about 2.8 K/W housing to air: 15 W continuous gives about 34 K; 40 W would give about 90 K (handoff/streamlined/POWER_BOARD.md). The resistor's own pulse rating and
# mass are in Arcol's datasheet only (not read). Its fixing holes are drawn at the flange's corners, not confirmed from Arcol's drawing. Switched on at
# 52 V by a MOSFET on the power board; a printed vented guard goes over it (not drawn).
BP_X = (-84.0, -81.0)               # the plate (x), 6 mm off the panel's outer face at x -75
BP_Y, BP_Z = (-85.0, 85.0), (983.0, 1103.0)                # 170 x 120 mm, top clear of the panel's own screws at z 1109.5
BP_HOLES = [(y, z) for y in (-72.0, 72.0) for z in (991.0, 1095.0)]   # M3 x 12 through the plate and its spacers into inserts in the panel
BR_FLANGE, BR_BODY = 3.7, 20.4      # the housing (Arcol's drawing): 3.7 mm flange on the plate, then the finned body, 24.1 in all
BR_BODY_W = 27.3                    # the finned body's width (drawing D), between the flange's screw rows (37.0 apart)
BR_Y, BR_Z = (-32.6, 32.6), (1026.25, 1073.75)
BR_HOLES = [(y, z) for y in (-17.5, 17.5) for z in (1031.5, 1068.5)]   # Arcol's sheet: 35.0 x 37.0 mm, 4.4 mm holes; M4 x 6 into the tapped plate
BR_WIRE = (-36.0, 1040.0)           # 7 mm hole through the back panel and the plate for its two wires
BR_KG = 0.115                       # Arcol's HS series sheet (RS A700000015436906): HS100 about 115 g
BR_LEN = 93.2                       # overall over the terminals (sheet: 93.2 max); body 65.2, width 47.5, height 24.1
GUARD_GAP, GUARD_T = 6.0, 2.5       # brake guard: air round the resistor, and its wall
GUARD = (BP_X[0] - BR_FLANGE - BR_BODY - GUARD_GAP - GUARD_T, BP_X[0], -BR_LEN / 2 - GUARD_GAP - GUARD_T, BR_LEN / 2 + GUARD_GAP + GUARD_T,
         BR_Z[0] - GUARD_GAP - GUARD_T, BR_Z[1] + GUARD_GAP + GUARD_T)
GUARD_HOLES = [(y, z) for y in (-60.0, 60.0) for z in (GUARD[4] + 4.0, GUARD[5] - 4.0)]   # M3 x 6 through its flange into the tapped plate
LOW_D = 6.0                         # height of the low parts (pads, TVS, MOSFETs, resistors) behind the boards
# Part envelopes on the board's front face: name, (y0, y1, z0, z1), height off the board. Proposal, sized from the makers' pages.
PB_PARTS = [
    ("12 V converter: RECOM RPMGQ12-20, non-isolated quarter brick, 18-75 V in, 12 V 20 A (56.4 x 36.8 x 15.0 mm, 29 g, RECOM's sheet; owner, 24 Dec)", (*RC_Y, *RC_Z), 15.0),
    ("12 V output fuse: MINI 58 V 20 A fast-acting (Littelfuse 0997020.WXN) in the branch fuses' MINI 58 V PCB holder, after the converter", (14.0, 25.0, 1078.75, 1086.75), 22.0),   # their 11 x 8 x 22 envelope; the fuse body is 10.9 x 3.8 (997 sheet)
    ("12 V crowbar (the converter has no output over-voltage protection): SCR (Littelfuse S6025LTP proposed; not shown to outlast the fuse, a larger one follows), lying TO-220, fired through 110 ohm by a TL431BI (0.5 %, SOIC-8 or SOT-89) and 0.1 % resistors at 13.5 V (13.34-13.67 V worst case), 1 kohm gate to cathode; it holds the output through the converter's hiccups, and the fuse opens only if the converter fails short from 48 V", (27.0, 39.0, 1077.0, 1087.5), LOW_D),
    ("reserve fan plug: 2-pin, 2.5 mm pitch, on the fused 12 V output (fan not fitted)", (40.0, 47.0, 1078.0, 1086.0), 7.0),
    ("computer converter, always on: 2 x 1 in, 18-75 V in, 12 V 40 W (Mean Well RSDW40G-12, proposed)", (-80.4, -55.0, 1049.0, 1099.8), 12.0),
    ("6 V finger converter: Pololu D24V150F6 on 3 mm standoffs", (7.0, 50.2, 1044.0, 1075.8), 14.0),
    ("main fuse: MIDI 50 A in a bolt-down holder", (-52.0, -14.0, 1064.0, 1076.5), 20.0),
    ("pre-charge relay", (-12.0, 2.0, 1065.0, 1076.5), 16.0),
    ("1000 uF 100 V capacitor, lying (18 x 36 mm)", (-51.0, -15.0, 1043.5, 1061.5), 18.0),
    ("low parts: feed pads, TVS, brake MOSFET and its 52 V comparator, pre-charge resistor (47 ohm TO-220), pre-charge sequencer", (-86.0, 86.0, 1013.0, 1042.0), LOW_D),
] + [(f"branch fuse {i + 1}: MINI 58 V in a PCB holder", (y - 5.5, y + 5.5, z - 4.0, z + 4.0), 22.0)
     for i, (y, z) in enumerate((-45.5 + 13.0 * k, 1093.0) for k in range(7))]          # 7 feeds: waist pair, shoulders, arms, the two leg-board pairs
PB_ROUND = [(f"stud {n} (M5)", (y, z), 5.0, 12.0) for n, (y, z) in zip(("battery +", "battery -", "to relay", "from relay"),
                                                                        ((-9.0, 1049.0), (1.0, 1049.0), (-9.0, 1059.0), (1.0, 1059.0)))]


PAD_T, PAD_Z = 6.0, (1010.0, 1106.0)
PAD_LOW = (893.0, 962.0)             # the lower pads: from the lower screw strip to 6 mm under the battery
SIDE_SCREW_Z = (902.0, 928.0, 954.0, 1018.0, 1056.0, 1094.0)   # owner, 24 Dec (option A): six more panel screws down each side edge,
SIDE_DY = 10.0                       # into inserts in bosses on the corner pads; on the corner arc, 10 mm out from its centre
FIL_R = 3.5                          # round 3 (perdix): fillet in the back opening's side edges, where the wall's cut end meets the lip     # torso side-wall pads at the back corners: 6 mm more wall, below the panel's upper screw strip


def torso_part(window=True, test_gap=None):
    """Chest shell and its back panel. window=False: one closed shell, for the strength test of the robot in use.
    test_gap (strength test only): the panel stands this far off the torso everywhere, so no mesher can bridge the 0.3 mm gap."""
    def section(size, z, inset=0.0):
        return bd.Pos(0, 0, z) * bd.RectangleRounded(size[0] - 2 * inset, size[1] - 2 * inset, 20 - inset)      # corners tight enough for the waist motors to pass

    z_chest = Z_SHOULDER - R("shoulder_pitch") - 12

    def body(inset):
        a, b = Z_TORSO0 + inset, Z_TORSO1 - inset
        low = bd.loft([section(TORSO_LOW, a, inset), section(TORSO_CHEST, z_chest, inset)])
        return low + bd.extrude(section(TORSO_CHEST, z_chest, inset), amount=b - z_chest)

    t = body(0) - body(WALL)
    if window: t += (body(WALL - 0.5) - body(WALL + 2.2)) & _box(-64, PANEL_X + 6, -120, 120, PANEL_Z[0] - 4, PANEL_Z[1] + 4)       # lip the panel's edges rest on
    for z0, z1 in ((PANEL_Z[0] - 3, PANEL_Z[0] + 9), (PANEL_Z[1] - 9, PANEL_Z[1] + 3)) * window:                                  # strips for its screws
        t += (body(WALL - 0.5) - body(WALL + 8)) & _box(-80, -62, -120, 120, z0, z1)
    for s in (1, -1):                                     # side walls around the shoulder motors: 5 mm, they carry the arms
        for w, z in ((SIDE - 0.5, SIDE_Z - 36), (SIDE, SIDE_Z)):    # in two steps, so that the wall does not change at once
            t += (body(WALL - 0.5) - body(w)) & _box(PANEL_X + 2, 62, *sorted((s * 70, s * 120)), z, Z_TORSO1 - WALL + 0.5)
    flange = Z_UW + W_H - 26                              # around the waist frame's rear flange: 5.5 mm, the wall would bend over its edge
    rim = _box(-85, -50, -56, 56, Z_TORSO0 + 14, flange + 14) - _box(-90, -40, -46, 46, 0, flange + 1)
    t += (body(WALL - 0.5) - body(5.5)) & rim
    for z0, z1 in ((TRAY_Z - 4.2, TRAY_Z - 0.1), (TRAY_Z + TRAY_T + 0.2, TRAY_Z + TRAY_T + 3.2)):                         # grooves for the electronics tray
        t += (body(WALL - 0.5) & _box(PANEL_X + 2, 52, -120, 120, z0, z1)) - _box(-90, 90, -87.5, 87.5, z0 - 1, z1 + 1)
    t -= _box(-TORSO_LOW[0] / 2 + WALL, TORSO_LOW[0] / 2 - WALL, -TORSO_LOW[1] / 2 + WALL, TORSO_LOW[1] / 2 - WALL, Z_TORSO0 - 1, Z_TORSO0 + WALL + 1)   # open below
    xw, zm = TORSO_LOW[0] / 2 - WALL - 0.1, Z_UW + W_H + 38                              # pads for the upper screws of the waist frame
    t += (_cyl(6.5, 10, (xw + 5, 53, zm), "x") + _cyl(6.5, 10, (xw + 5, -53, zm), "x")) & body(1)
    t -= servo_mount_cut((0, 0, Z_TORSO1 - WALL), (0, 0, 1), (-1, 0, 0), WALL)            # neck yaw servo, screwed on from above
    import converter_bracket as CB, relay_mount as RM
    for x, y, z in CB.HOLES:                              # converter bracket: two M3 through the front wall
        t -= _cyl(CB.M3 / 2, WALL + 4, (x, y, z), "x")
    for x, y in RM.ROOF_HOLES:                            # relay mount: three M3 down through the top plate
        t -= _cyl(RM.M3 / 2, WALL + 4, (x, y, Z_TORSO1 - WALL / 2), "z")
    for s in (1, -1):                                     # side openings for the shoulder pitch outputs
        t -= _cyl(R("shoulder_pitch") + 0.5, 2 * SIDE + 2, (0, s * TORSO_HW, Z_SHOULDER), "y")
        t += _cyl(R("shoulder_pitch") + 4, 24, (0, s * (TORSO_HW - 14), Z_SHOULDER), "y") \
            - _cyl(R("shoulder_pitch"), 60, (0, s * (TORSO_HW - 14), Z_SHOULDER), "y")
        t += (_cyl(R("shoulder_pitch") + 15, 10, (0, s * (TORSO_HW - 8), Z_SHOULDER), "y") - _cyl(R("shoulder_pitch"), 60, (0, s * TORSO_HW, Z_SHOULDER), "y")) \
            & _box(-70, 70, -TORSO_HW, TORSO_HW, Z_TORSO0, Z_TORSO1)
        t -= _cyl(R("shoulder_pitch") + 14.2, 6, (0, s * TORSO_HW, Z_SHOULDER), "y") & _box(-70, 70, -TORSO_HW - 5, TORSO_HW + 5, Z_TORSO0, Z_TORSO1 - 3)
    t -= _box(PANEL_X - 4, 56, -87.5, 87.5, TRAY_Z - 2, ELEC["compute"][3] + ELEC["compute"][0][2] + 0.5)                # the boards pass under the shoulder motors
    for s in (1, -1):                                     # pads inside the side walls at the back opening's edge (round 3): the arm's sideways load
        ys = sorted((s * (101.0 - PAD_T), s * 104.0))                                               # peaked at this corner (x -58, y 101, z 1079)
        pad = _box(-57.0, -36.0, *ys, *PAD_Z) & body(WALL - 0.5)                                    # in front of the opening: on the wall
        pad += _box(-80.0, -57.0, *ys, *PAD_Z) & body(WALL + 0.3)                                   # round the back corner, 0.3 inside the panel's shell
        pad -= _cyl(R("shoulder_pitch") + 6.0, 60, (0, s * (TORSO_HW - 14), Z_SHOULDER), "y")        # clear of the motor's ring
        ys = sorted((s * 60.0, s * 120.0))                                                          # and the same below, round the opening's lower
        pad += (body(WALL - 0.5) - body(WALL + PAD_T)) & _box(-57.0, -36.0, *ys, *PAD_LOW)          # corners, under the battery (perdix: the peak
        pad += (body(WALL + 0.3) - body(WALL + 0.3 + PAD_T)) & _box(-80.0, -57.0, *ys, *PAD_LOW)    # moves there, x -68, y 79, z 900)
        pad -= _cyl(W_CRANK + 13.0, 14.0, (W_CRANK - W_BX, s * 80.5, Z_UW + W_H), "y")   # clear of the waist crank's swing
        t += pad
        for xo, y, z, dep in SIDE_SCREWS():                    # insert bosses for the side-edge screws (owner, 24 Dec)
            boss = _cyl(4.5, 12.5, (xo + dep + 6.0, s * y, z), "x") & body(WALL + 0.3)      # 12 mm deep from the panel's inner face
            boss -= _cyl(R("shoulder_pitch") + 6.0, 60, (0, s * (TORSO_HW - 14), Z_SHOULDER), "y")
            if z < PAD_LOW[1]:                                  # clear of the waist crank's plate (y 77..83, 75 mm reach) by 2 mm
                boss -= _cyl(W_CRANK + 9.0, 8.0, (W_CRANK - W_BX, s * 80.0, Z_UW + W_H), "y")
            t += boss
    def opening(gap):                                     # its upper corners are round (14 mm): the arms' load runs around them
        y, (z0, z1), r = 101.0 - gap, PANEL_Z, 14.0
        b = _box(-90, PANEL_X - gap, -y, y, z0 + gap, z1 - gap)
        for s in (1, -1):
            b -= _box(-95, -50, *sorted((s * (y - r), s * (y + 1))), z1 - gap - r, z1 + 1) - _cyl(r, 60, (-75, s * (y - r), z1 - gap - r), "x")
        return b
    def edge_fillet(r, g):
        """The concave fillet along each side edge of the back opening (x = PANEL_X), between the wall's cut end and the lip the panel
        rests on, which was a sharp re-entrant corner along the whole height. g > 0: the same, grown by g, to relieve the panel."""
        def face(z, s):
            k = min(1.0, max(0.0, (z - Z_TORSO0) / (z_chest - Z_TORSO0)))
            hx, hy = (TORSO_LOW[i] / 2 + k * (TORSO_CHEST[i] - TORSO_LOW[i]) / 2 for i in (0, 1))
            yi = (hy - 20.0) + math.sqrt((20.0 - WALL - 0.2) ** 2 - (-PANEL_X - (hx - 20.0)) ** 2)     # the lip's face at the opening's edge
            cx, cy = PANEL_X - r, yi + r
            x0, x1, y0, y1 = cx - g, PANEL_X + 0.5, yi - 0.3, cy + g
            f = bd.Pos((x0 + x1) / 2, s * (y0 + y1) / 2, z) * bd.Rectangle(x1 - x0, y1 - y0) - bd.Pos(cx, s * cy, z) * bd.Circle(r - g)
            return f
        out = None
        for s in (1, -1):
            zs = [PANEL_Z[0] - 4.0, z_chest, PANEL_Z[1] + 4.0]
            f = bd.loft([face(zs[0], s), face(zs[1], s)]) + bd.loft([face(zs[1], s), face(zs[2], s)])
            out = f if out is None else out + f
        return out & (body(0) - body(WALL + 0.5))
    g = 0.3 if test_gap is None else test_gap
    win, panel = opening(0.0), (body(0) - body(WALL - (g - 0.3))) & opening(g)
    if window:
        t += edge_fillet(FIL_R, 0.0)
        panel -= edge_fillet(FIL_R, g)
    for y, z in PB_HOLES * window:                        # bosses for the power board: M3 heat-set inserts, 5 deep (holes drilled by attach())
        panel += _cyl(4.0, PB_X0 + 73.0, ((PB_X0 - 73.0) / 2, y, z), "x")
    for y, z in BUS_PLATE_HOLES * window:                 # and for the bus adapters' plate, below it (layout C)
        panel += _cyl(4.0, BUS_PLATE[0] + 73.0, ((BUS_PLATE[0] - 73.0) / 2, y, z), "x")
    if window: t -= win & (body(0) - body(WALL + 0.2))                                # strips and lip stay joined to the wall all round it
    panel -= _cyl(3.5, 20, (-73.0, *BR_WIRE), "x")                # the brake resistor's wires
    for xo, y, z, dep in SIDE_SCREWS() * window:                 # flat seats for the side screws' heads on the curved corner
        for s in (1, -1):
            panel -= _cyl(3.6, 20.0, (xo - 10.0, s * y, z), "x")
    t, panel = drum_trim(t), drum_trim(panel)                     # trimmed where the lower edge comes down onto the cable drum in a lean
    return _tag(t, "torso", H.C_LINK), _tag(panel, "torso_back", H.C_LINK)


def tray_part():
    """Carbon plate that slides into the torso from behind with the battery strapped under it and the boards on top."""
    p = _box(PANEL_X + 4, 54, -91.5, 91.5, TRAY_Z, TRAY_Z + TRAY_T)
    for x in STRAP_X:                                     # slots for the battery straps, beside the battery and inside the rails
        for sy in (1, -1):
            p -= _box(x - STRAP_W / 2 - 1, x + STRAP_W / 2 + 1, *sorted((sy * SLOT_Y[0], sy * SLOT_Y[1])), TRAY_Z - 1, TRAY_Z + 5)
    for x in (-27, 27):
        x1 = x + 19 - (7 if x > 0 else 0)                     # the front windows stop short of the computer's front holes (x 43.5)
        p -= _round_z(_box(x - 19, x1, -70, -12, TRAY_Z - 1, TRAY_Z + 5), 6) + _round_z(_box(x - 19, x1, 18, 76, TRAY_Z - 1, TRAY_Z + 5), 6)
    return _tag(p, "electronics_tray", C_CARBON)


def imu_bracket():
    """Printed L-bracket for the IMU at the tray's front right corner. Its base (4 mm, M3 heat-set inserts) lies on the tray
    beside the front strap; its upright (4 mm, M2.5 inserts) stands just past the tray's front edge, where the IMU's back rests."""
    zt = TRAY_Z + TRAY_T
    b = _box(44.0, 56.0, -82.0, -52.0, zt, zt + 4.0) + _box(52.0, 56.0, -82.0, -52.0, zt, 1040.0)
    return _tag(b, "imu_bracket", H.C_LINK)


def bus_plate():
    """Printed plate (3 mm) for the three panel bus adapters, on four bosses of the back panel (M3 into heat-set inserts). Each adapter is
    held by four M2.5 x 18 through its holes and the plate, nuts behind the plate in the 5 mm to the panel."""
    x0, x1, y0, y1, z0, z1 = BUS_PLATE
    return _tag(_box(x0, x1, y0, y1, z0, z1), "bus_plate", H.C_LINK)


def bus_rack():
    """Printed rack on the tray, where the computer was before layout C: a 5 mm base with grooves (2 mm) for the three standing bus
    adapters and channels under it for the battery straps; the two USB hubs lie on it in front (M2.5 x 6 into heat-set inserts). The
    adapters are held in the grooves by two cable ties round them and through slots in the base (ties not drawn). Where a groove crosses a
    strap's channel it is open through: the adapter bridges the strap, 0.8 mm over it."""
    x0, x1, y0, y1, z0, z1 = BUS_RACK
    b = _box(x0, x1, y0, y1, z0, z1)
    for n in BUS_TRAY:
        (sx, sy, _), _, (x, y), zb = ELEC[n]
        b -= _box(x - sx / 2 - 0.3, x + sx / 2 + 0.3, y - sy / 2 - 0.1, y + sy / 2 + 0.1, zb, z1 + 1)
    for x in STRAP_X:
        b -= _box(x - STRAP_W / 2 - 1, x + STRAP_W / 2 + 1, y0 - 1, y1 + 1, z0 - 1, z0 + STRAP_T + 0.4)
    return _tag(b, "bus_rack", H.C_LINK)


def battery_straps():
    """Two loops of 20 mm hook-and-loop webbing round the battery and the tray, through the tray's slots and over the tray under the boards."""
    (bx, by, bh), _, _, bz = ELEC["battery"]
    yi, zt = by / 2 + 0.6, TRAY_Z + TRAY_T
    out = []
    for x, name in zip(STRAP_X, ("rear", "front")):
        a, b = x - STRAP_W / 2, x + STRAP_W / 2
        loop = _box(a, b, -yi - STRAP_T, yi + STRAP_T, bz - 0.1 - STRAP_T, zt + 0.05 + STRAP_T) - _box(a - 1, b + 1, -yi, yi, bz - 0.1, zt + 0.05)
        out.append(_tag(loop, f"battery_strap_{name}", "#3B3F45"))
    return out


def power_board():
    """The power board as one part: the board (back face at PB_X0) and the envelopes of its parts, forward of it. attach() drills its holes."""
    x1 = PB_X0 + PB_T
    b = _box(PB_X0, x1, -PB_Y, PB_Y, *PB_Z)
    for _, (y0, y1, z0, z1), d in PB_PARTS:
        b += _box(x1, x1 + d, y0, y1, z0, z1)
    for _, (y, z), r, d in PB_ROUND:
        b += _cyl(r, d, (x1 + d / 2, y, z), "x")
    for y, z in PB_HOLES:                                 # room round each screw head: no parts within 4.5 mm of a hole
        b -= _cyl(4.5, 30, (x1 + 15.05, y, z), "x")
    (cy, cz), xf = RC_C, x1 + 15.0 + FAN_GAP
    for dy, dz, r in RC_PINS:                             # the converter's pins, cut to PIN_CUT behind the board
        b += _cyl(r, PIN_CUT, (PB_X0 - PIN_CUT / 2, cy + dy, cz + dz), "x")
    fy, fz = FAN_C
    frame = _box(xf, xf + FAN_T, fy - 20.0, RC_Y[1], RC_Z[0] + 1.0, RC_Z[1] - 0.5) - _cyl(18.5, 10, (xf + 1, fy, fz), "x")
    for dy, dz in RC_HOLES:                               # posts down to the module's corners, on its M2 screws
        frame += _cyl(2.6, 15.0 + FAN_GAP, (x1 + (15.0 + FAN_GAP) / 2, cy + dy, cz + dz), "x")
        frame -= _cyl(1.15, 40, (x1 + 15, cy + dy, cz + dz), "x")
    for dy in (-16.0, 16.0):
        for dz in (-16.0, 16.0):
            frame -= _cyl(1.4, 10, (xf + 1, fy + dy, fz + dz), "x")       # the fan's own screws (M3 self-tapping, or M3 with nuts)
    b += frame & _box(x1, xf + FAN_T, -PB_Y, PB_Y, *PB_Z)
    if os.environ.get("STREAMLINED_FAN"):                 # checks only: the reserve fan's envelope
        b += _box(xf + FAN_T, xf + FAN_T + FAN_D, fy - 20.0, fy + 20.0, fz - 20.0, fz + 20.0)
    return _tag(b, "power_board", H.C_ELEC)


def brake_plate():
    """3 mm aluminium plate behind the back panel that the brake resistor is bolted to, with its four 6 mm aluminium spacers."""
    b = _box(*BP_X, *BP_Y, *BP_Z) - _cyl(3.5, 10, (BP_X[0] + 1.5, *BR_WIRE), "x")
    for y, z in BP_HOLES:
        b += _cyl(4.0, -75.0 - BP_X[1], ((BP_X[1] - 75.0) / 2, y, z), "x")
    return _tag(b, "brake_plate", "#B9BEC4")


def brake_guard():
    """Printed vented guard over the brake resistor (PA12-CF, 2.5 mm): a box open toward the plate, 6 mm clear of the resistor, with
    slots in its top, bottom and back for the air, and a flange to the plate on four M3. Keeps fingers off the 100 C housing."""
    x0, x1, y0, y1, z0, z1 = GUARD
    b = _box(x0, x1, y0, y1, z0, z1) - _box(x0 + GUARD_T, x1 + 1, y0 + GUARD_T, y1 - GUARD_T, z0 + GUARD_T, z1 - GUARD_T)
    b += _box(x1 - GUARD_T, x1, -66.0, 66.0, z0, z1) - _box(x1 - GUARD_T - 1, x1 + 1, y0 + GUARD_T, y1 - GUARD_T, z0 + GUARD_T, z1 - GUARD_T)
    for k in range(-4, 5):                                # slots, 4 mm wide, 10 mm apart
        y = 10.0 * k
        b -= _box(x0 + 5, x1 - 8, y - 2, y + 2, z0 - 1, z0 + GUARD_T + 1) + _box(x0 + 5, x1 - 8, y - 2, y + 2, z1 - GUARD_T - 1, z1 + 1)
        b -= _box(x0 - 1, x0 + GUARD_T + 1, y - 2, y + 2, z0 + 8, z1 - 8)
    return _tag(b, "brake_guard", H.C_LINK)


def brake_resistor():
    """The brake resistor's housing as drawn: its flange on the plate and the body behind it, with its two terminals at the ends."""
    x0 = BP_X[0]
    zc = (BR_Z[0] + BR_Z[1]) / 2
    b = _box(x0 - BR_FLANGE, x0, *BR_Y, *BR_Z) + _box(x0 - BR_FLANGE - BR_BODY, x0 - BR_FLANGE, *BR_Y, zc - BR_BODY_W / 2, zc + BR_BODY_W / 2)
    for s_ in (1, -1):
        b += _box(x0 - 12.0, x0 - 6.0, *sorted((s_ * 32.6, s_ * BR_LEN / 2)), 1045.0, 1055.0)
    return _tag(b, "brake_resistor", H.C_ELEC)


# Waist cables (owner's decision, 23 Dec, revised): the central board failed the coil check, so a leg power board in the pelvis feeds
# the legs and the waist turn motor, and only two 12 AWG pairs and three bus pairs cross the waist turn: a flat band of 7 wires, 31.9 mm
# wide, one layer, wound as a clock spring in a printed drum round the waist motor. The drum (fixed to the motor's cup) has its outer
# wall's inside at DRUM_R[1]; the hub sleeve (screwed under the waist bracket, so it turns with it) is at DRUM_R[0]. With a loop of
# DRUM_LOOP mm that gives about 324 deg of turn for the 300 needed (tools/streamlined_checks/waist_coil.py). Bend: 46.5 mm on the hub,
# at least 10 x the 4.6 mm 12 AWG wire.
DRUM_R, DRUM_LOOP = (46.5, 79.0), 1400.0
DRUM_FLOOR, DRUM_TOP = (758.0, 760.5), 793.5             # floor on the cup's foot (its M5 screws countersunk); wall just over the 31.9 mm band
HUB_Z = (761.0, 806.5)
DRUM_SCREWS = [(40.0, 24.0), (-24.0, 40.0), (-40.0, -24.0), (24.0, -40.0)]    # M3 countersunk, through the floor into the cup's foot
HUB_SCREWS = [(-20.0, sy * 46.75) for sy in (1, -1)]                           # M3 x 25 down through the bracket's plate and ribs into inserts in the sleeve's tabs
# Leg power board: on the back of the pelvis, parts facing forward, held by four M3 x 55 through 46 mm spacer tubes into tapped holes in
# the pelvis's rear wall. Two inputs (one 12 AWG pair each, fused 30 A on the central board): A feeds the left leg and the waist turn
# motor, B the right leg. Eleven MINI 58 V fuses, the feed pads and a TVS.
DRUM_CLEAR = 2.5     # trim (owner, 23 Dec): the torso, its back panel and the waist frame keep this far off the drum at every waist pitch and roll
DRUM_CHECK = float(os.environ.get("DRUM_CHECK_MM", "0"))     # check only: grow the drum's wall out and up by this much, then cad model interference proves the gap
DRUM_TRIM = [(-30, -30), (-30, -25), (-30, 25), (-30, 30), (-25, -30), (-25, 30), (25, -30), (25, 30), (30, -30), (30, -25), (30, 25),
             (30, 30), (35, -30), (35, -25), (35, -20), (35, 20), (35, 25), (35, 30), (40, -30), (40, -25), (40, -20), (40, -15), (40, 15),
             (40, 20), (40, 25), (40, 30)]   # (pitch, roll) poses whose drum room cuts the parts, from tools/streamlined_checks/drum_trim.py


def drum_room(p, q, clear=DRUM_CLEAR):
    """The drum's outside and top grown by `clear`, as the torso sees it at waist pitch p and roll q (degrees). The frame turns by roll,
    then pitch, about the u-joint, so this undoes both. The drum is round about the yaw axis, so yaw does not change it."""
    r, z1, z0 = DRUM_R[1] + 2.5 + clear, DRUM_TOP + clear, DRUM_FLOOR[0]
    c = _cyl(r, z1 - z0, (0, 0, (z0 + z1) / 2), "z")
    return c.moved(bd.Pos(0, 0, Z_UW) * bd.Rotation(0, -p, 0) * bd.Rotation(-q, 0, 0) * bd.Pos(0, 0, -Z_UW))


def drum_trim(part):
    """`part` less the drum's room at each DRUM_TRIM pose; each cut is checked to take off only what it overlaps. DRUM_TRIM=0 in the
    environment leaves it whole (for drum_trim.py)."""
    if os.environ.get("DRUM_TRIM") == "0" or not part.solids():
        return part
    z = part.bounding_box().min.Z
    for p, q in DRUM_TRIM:
        r = drum_room(p, q)
        if r.bounding_box().max.Z <= z:
            continue
        k = part & r
        v = sum(x.volume for x in k.solids())
        if v <= 1e-3:
            continue
        out = part - r
        assert abs(part.volume - out.volume - v) < 0.01 * v + 1.0, ("drum trim", p, q, part.volume, out.volume, v)
        part = out
    return part


LB_X0, LB_T = -92.0, 1.6
LB_Y, LB_Z = 60.0, (706.0, 752.0)
LB_HOLES = [(y, z) for y in (-25.0, 25.0) for z in (738.0, 748.0)]
LB_KG = 0.10                        # allowance: board 0.03, eleven fuses in holders, two M5 studs, TVS, four spacer tubes


def cable_drum():
    """The drum's fixed half: a floor ring and the outer wall, with four bosses down to the cup's foot and a slot where the band leaves."""
    z0, z1 = DRUM_FLOOR
    top = DRUM_TOP + DRUM_CHECK
    d = _cyl(DRUM_R[1] + 2.5 + DRUM_CHECK, top - z0, (0, 0, (z0 + top) / 2), "z") - _cyl(DRUM_R[1], top - z1 + 1, (0, 0, (z1 + top + 1) / 2), "z")
    d -= _cyl(43.5, 60, (0, 0, z0), "z")
    d -= _box(-DRUM_R[1] - 4 - DRUM_CHECK, -DRUM_R[1] + 1, -3, 3, z1 + 1.5, top + 1)         # exit slot at the back, toward the leg board
    return _tag(d, "cable_drum", H.C_LINK)


def drum_hub():
    """The drum's turning half: a 2 mm sleeve round the motor's cup, with two tabs screwed up into the waist bracket's ribs."""
    h = _cyl(DRUM_R[0], HUB_Z[1] - HUB_Z[0], (0, 0, sum(HUB_Z) / 2), "z") - _cyl(DRUM_R[0] - 2.0, 60, (0, 0, sum(HUB_Z) / 2), "z")
    for x, y in HUB_SCREWS:
        sy = 1 if y > 0 else -1
        h += _box(x - 5, x + 5, *sorted((sy * 38.0, sy * 49.0)), HUB_Z[1] - 6.0, HUB_Z[1] + 1.0) - _cyl(DRUM_R[0] - 2.0, 60, (0, 0, sum(HUB_Z) / 2), "z")
    return _tag(h, "drum_hub", H.C_LINK)


def leg_board():
    """The leg power board as drawn: the board, the envelope of its parts on the front face, and its four spacer tubes."""
    x1 = LB_X0 + LB_T
    b = _box(LB_X0, x1, -LB_Y, LB_Y, *LB_Z) + _box(x1, x1 + 20.4, -56.0, 56.0, LB_Z[0] + 3, LB_Z[1] - 3)
    for y, z in LB_HOLES:
        b -= _cyl(4.5, 21, (x1 + 10.5, y, z), "x")
        b += _cyl(3.0, -44.0 - x1, ((x1 - 44.0) / 2, y, z), "x")
    return _tag(b, "leg_board", H.C_ELEC)


def board_spacers():
    """Four nylon spacers between the tray and the computer (countersunk M2.5 from under the tray, nut on the board): 5 mm across,
    COMPUTE_SPACER high: its underside parts reach 4.9 mm below its board."""
    zt = TRAY_Z + TRAY_T
    p = None
    for x, y in BOARD_HOLES:
        h = COMPUTE_SPACER if (x, y) in COMPUTE_HOLES else SPACER_H
        c = _cyl(2.5, h, (x, y, zt + 0.05 + h / 2), "z")
        p = c if p is None else p + c
    return _tag(p, "board_spacers", "#E8E4D8")


W_SPLIT = 57.5                      # waist frame: motor b's ring starts here
WAIST_PIN_AT = [(57.0, -47.0), (-17.5, -45.5)]                                              # its locating pins, 5 x 16
WAIST_RING_AT = [(48.0, -46.2, 5), (55.8, -36.4, 4), (-4.0, -47.4, 4)]                        # its screws: x, z from the motor axis, size


def waist(rig, pelvis):
    """Yaw motor, its bracket, the universal joint and the frame that holds the two roll/pitch motors. Returns the frame."""
    wy, ryw, zl = (0, 0, Z_WAIST + LEN("waist_yaw") / 2), R("waist_yaw"), LEN("waist_yaw")
    rig.actuator("waist_yaw", "waist_yaw", wy, "z", pelvis)
    # Cup over the motor, its foot screwed to the pelvis at the corners; windows for the plugs.
    c = _cyl(ryw + 3, zl, wy, "z") + _round_z(_box(-44, 44, -44, 44, Z_WAIST, Z_WAIST + 5), 12)
    for dx, dy in ((50, 13), (13, 50)):
        c -= _box(-dx, dx, -dy, dy, Z_WAIST + 14, Z_WAIST + zl - 14)
    c = c - _cyl(ryw + BORE, zl + 2, wy, "z") + lip("waist_yaw", wy, "z", 1, ryw + 3)
    rig.fasten("waist_yaw_cup_fix", pelvis, rig.add(_tag(c, "waist_yaw_cup", H.C_STRUCT)))
    z0, u = Z_YAW + GAP, Z_UW
    b = _cyl(flange("waist_yaw", 30), 6, (0, 0, z0 + 3), "z") + _box(-W_BX - 8, -16, -W_Y - 8, W_Y + 8, z0, z0 + 6)
    b -= _box(-W_BX - 9, -W_BX + 12, -W_Y + 12, W_Y - 12, z0 - 1, z0 + 7)
    b += _round_z(_box(-38, 14, -46, 46, z0, z0 + 6), 10) - _cyl(12, 20, (0, 0, z0), "z")      # beam between the two rod posts
    for sy in (1, -1):                                    # ribs under it, outside the yaw motor
        b += _box(-W_BX - 8, 6, sy * (R("waist_yaw") + 4), sy * (R("waist_yaw") + 9), z0 - 14, z0 + 1)
        b += _box(-W_BX - 8, -W_BX + 8, sy * (R("waist_yaw") + 4), sy * (W_Y + 6), z0 - 10, z0 + 1)
    for sx in (1, -1):
        b += _cyl(8.5, 8, (sx * 18, 0, u), "x") + _box(sx * 14, sx * 22, -8.5, 8.5, z0, u)
        b += _cyl(6, u + W_BZ - z0, (-W_BX, sx * W_Y, (z0 + u + W_BZ) / 2), "z") + bd.Pos(-W_BX, sx * W_Y, u + W_BZ) * bd.Sphere(BALL_R)
    b -= _cyl(6, 46, (0, 0, u), "x")                      # plain bushings, 10 mm bore
    br = rig.add(_tag(b, "waist_bracket", H.C_STRUCT))
    rig.revolute("waist_yaw", pelvis, br, (0, 0, Z_YAW), "z", LIMITS["waist_yaw"], MOTOR["waist_yaw"])
    # Frame: cradle under the two motors, lugs down to the cross.
    xm, zm, rm, lm = W_CRANK - W_BX, u + W_H, R("waist_a"), LEN("waist_a")
    f = _box(xm - 40, xm + 40, -lm + 4, lm - 4, zm - rm - 3, zm - 26) - _box(-27, 27, -21, 21, zm - rm - 4, zm) - _cyl(rm + BORE, 3 * lm, (xm, 0, zm), "y")
    f -= _box(xm - 60, xm + 60, 34, lm - 14, zm - rm - 9, zm) + _box(xm - 60, xm + 60, -lm + 14, -34, zm - rm - 9, zm)
    f += _box(xm - 40, xm + 40, -lm + 4, lm - 4, zm - rm - 3, zm - rm - 0.5) - _box(-27, 27, -21, 21, zm - rm - 4, zm)
    for sy in (1, -1):                                    # clear of the ball studs when the torso leans back and sideways
        f -= _box(xm - 60, -8, sy * 29, sy * (lm + 1), zm - rm - 9, zm)
        f += _cyl(8.5, 5, (0, sy * 22.5, u), "y") + _box(-8.5, 8.5, sy * 20, sy * 25, u, zm - rm - 0.5)
        f += (_box(-17, 17, sy * 21, sy * 28, zm - rm - 8, zm - rm + 6) + _box(-12, 12, sy * 21, sy * 27, zm - rm - 14, zm - rm)) - _cyl(rm + BORE, 3 * lm, (xm, 0, zm), "y")      # wide foot
    # Torso mount: webs under the motors to a flange on the torso's front and back walls, as far apart as it gets.
    xw = TORSO_LOW[0] / 2 - WALL - 0.2
    for sx, x0, hw in ((1, 40, 63), (-1, 10, 44)):
        fl = _box(*sorted((sx * xw, sx * (xw - 4))), -hw, hw, zm - rm - 3, zm - 26)
        for ya, yb in ((-27, -22), (22, 27)) + (((-66, -58), (58, 66)) if sx > 0 else ()):      # the outer pair runs into the ring blocks
            fl += _box(*sorted((sx * (xw - 3), sx * x0)), ya, yb, zm - rm - 3, zm - (26 if abs(ya + yb) < 60 else 6))        # tall enough to meet the ring's hoop square on
        if sx > 0:
            for sy in (1, -1):                            # up to a second row of screws: the two rows together take the motors' twist
                fl += _box(xw - 4, xw, *sorted((sy * 46, sy * 63)), zm - 30, zm + 45)
                fl += _box(xm + 8, xw - 3, *sorted((sy * 58, sy * 66)), zm - 10, zm + 45)
        f += fl - _cyl(rm + BORE, 3 * lm, (xm, 0, zm), "y")
    for j, sy in (("waist_a", 1), ("waist_b", -1)):       # ring on each motor's output side
        c = (xm, sy * (1 + lm / 2), zm)
        bx = _box(-7, xm + 40, *sorted((sy * (lm - 12), sy * (lm + 1))), zm - rm - 3, zm - 26)
        f += bx - _cyl(rm + BORE, 3 * lm, (xm, 0, zm), "y") + lip(j, c, "y", sy) + (lip(j, c, "y", sy, rm + 2) & bx)
        f += ring_band(j, c, "y", sy, 2.5, 8, _box(xm - 80, xw - 0.5, -lm + 2, lm - 2, zm - 80, zm + 80) + _box(xm - 80, xw - 3, -lm - 2, lm + 2, zm - 80, zm + 80))      # full hoop; its outer 3 mm shaved where the torso wall curves in
    # Motor b's ring is a part of its own: both motors go in from that side, then the ring (screwed to motor b first) closes the frame.
    loose = _box(xm - 90, xw + 1, -lm - 10, -W_SPLIT, zm - 90, zm + 90) + _box(xw - 4.01, xw + 3, -lm - 10, -45, zm - 25.99, zm + 90)
    for y0, y1 in ((-lm - 1, -W_SPLIT), (-W_SPLIT, -29)):                                       # room for the second locating pin, behind the third screw
        wing = _box(-21.5, -7.5, y0, y1, zm - rm - 1.5, zm - 36) - _cyl(rm + BORE, 3 * lm, (xm, 0, zm), "y")
        f += wing - bd.Pos(-21.5, (y0 + y1) / 2, zm - rm - 1.5) * bd.Rotation(0, 45, 0) * bd.Box(5, 60, 5)              # corner off: the bracket passes below in a side lean
    for x0, x1, z0 in ((40, 61, zm - rm - 3), (-7.9, 10, zm - rm - 3)):                       # beams that carry its three screws
        f += _box(x0, x1, -(lm + 1 if x0 > 0 else W_SPLIT + 8), -27, z0, zm - (28 if x0 > 0 else 38)) - _cyl(rm + BORE, 3 * lm, (xm, 0, zm), "y")
    f = drum_trim(f)                                      # trimmed where the frame and ring b come down onto the cable drum in a lean
    ring_b, f = f & loose, f - loose
    for x, dz, sz in WAIST_RING_AT:                       # sunk heads: the crank passes in front of them
        ring_b -= _cyl(4.7 if sz == 5 else 3.8, 12, (x, -lm - 1 + (5 if sz == 5 else 4) - 6, zm + dz), "y")
    for x, dz in WAIST_PIN_AT:                            # 5 mm steel pins, pressed into the frame, a close fit in the ring: they carry the motor's twist
        hole = _cyl(2.5, 16, (x, -W_SPLIT, zm + dz), "y")
        ring_b, f = ring_b - hole, f - hole
    f -= _cyl(6, 70, (0, 0, u), "y")
    frame = rig.add(_tag(f, "waist_frame", H.C_STRUCT))

    def join(cross):
        rig.revolute("waist_roll", br, cross, (0, 0, u), "x", LIMITS["waist_roll"])
        rig.revolute("waist_pitch", cross, frame, (0, 0, u), "y", LIMITS["waist_pitch"])
    ujoint(rig, "waist", (0, 0, u), br, frame, join)
    ring_b = rig.add(_tag(ring_b, "waist_ring_b", H.C_STRUCT))
    rig.fasten("waist_ring_b_fix", frame, ring_b)
    for n, s in (("a", 1), ("b", -1)):
        rig.actuator(f"waist_{n}", f"waist_{n}", (xm, s * (1 + lm / 2), zm), "y", frame if s > 0 else ring_b)
        y0 = 1 + lm
        k = _cyl(flange(f"waist_{n}", 32), 6, (xm, s * (y0 + 3), zm), "y") + _box(-W_BX, xm, s * y0, s * (y0 + 6), zm - 7, zm + 7)
        k += _cyl(7, 6, (-W_BX, s * (y0 + 3), zm), "y") + _cyl(4, y0 - W_Y, (-W_BX, s * (y0 + W_Y) / 2, zm), "y")
        k += bd.Pos(-W_BX, s * W_Y, zm) * bd.Sphere(BALL_R)
        crank = rig.add(_tag(k, f"waist_crank_{n}", H.C_STRUCT))
        rig.revolute(f"waist_{n}", frame, crank, (xm, 0, zm), "y", (-95, 95))
        lo, hi = u + W_BZ + BALL_R + 0.5, zm - BALL_R - 0.5
        rod = rig.add(_tag(_cyl(4, hi - lo, (-W_BX, s * W_Y, (hi + lo) / 2), "z"), f"waist_rod_{n}", "#8A99A3"))
        rig.revolute(f"waist_rod_{n}", crank, rod, (-W_BX, s * W_Y, zm), "y", (-120, 120))
    return frame


def wrist(rig, fore, side, s, y, z_wt):
    """Roll servo in the forearm tube, then pitch and yaw. Those two servos drive their joints through belts. The pitch servo lies
    across the bracket with its body centred; the yaw servo stands on the pitch axis, pointing up, so the wrist stays narrow.
    Returns the link that carries the palm and its yaw axis."""
    rig.servo(f"wrist_roll_{side}", *roll_servo(s, y, z_wt), fore)
    zp, zy, zs = z_wt - WRIST_P, z_wt - WRIST_P - WRIST_Y, z_wt - 18.0
    (p1, p2), (y1, y2) = belt_radii("wrist_pitch"), belt_radii("wrist_yaw")
    fp = 16.0                                             # pitch servo's mounting face, from the arm's centre plane
    ps = ((P_OFF, y + s * fp, zs), (0, s, 0), (-1, 0, 0))

    def Y(a, b):
        return sorted((y + s * a, y + s * b))

    b = _cyl(7, 7.4, (0, y, z_wt - 1.2), "z") + _box(P_OFF - 23, P_OFF + 9, *Y(-25.4, fp + 4), z_wt - 5, z_wt - 1)
    b += _box(P_OFF - 23, P_OFF + 9, *Y(fp, fp + 4), zs - 14, z_wt - 1) + _box(-9, 9, *Y(fp, fp + 4), zp, zs - 13) + _cyl(11, 4, (0, y + s * (fp + 2), zp), "y")
    b += _box(-9, 9, *Y(-25.4, -21.8), zp, z_wt - 1) + _cyl(9, 3.6, (0, y - s * 23.6, zp), "y")
    b -= _cyl(5.1, 30, (0, y - s * 25, zp), "y") + _cyl(7.1, 30, (0, y + s * 25, zp), "y") + servo_mount_cut(*ps, 4) + spline_cut("sts3250", 3.2, (0, y, z_wt + 2.6), "z")
    b -= screw_path("sts3250", z_wt + 1.0, z_wt - 5.0, (0, y, 0), "z")   # M3 x 6 from inside the bracket, before the pitch servo goes in
    br = rig.add(_tag(b, f"wrist_bracket_{side}", H.C_STRUCT))
    rig.revolute(f"wrist_roll_{side}", fore, br, (0, y, z_wt + 4), "z", limits("wrist_roll", side), MOTOR["wrist_roll"])
    rig.servo(f"wrist_pitch_{side}", *ps, br)

    def drive(joint, parent, at, pulley, belt):
        pul = rig.add(_tag(pulley, f"wrist_pulley_{joint}_{side}", H.C_STRUCT))
        rig.fasten(f"wrist_pulley_{joint}_{side}_fix", parent, pul, origin=at)
        bl = rig.add(_tag(belt, f"wrist_belt_{joint}_{side}", "#202326"))
        rig.fasten(f"wrist_belt_{joint}_{side}_fix", parent, bl, origin=at)
    yb = y + s * (fp + 4.8 + BELT_W / 2)                  # pitch belt's plane
    hub0, hub1 = fp + 1.6, fp + 4.8
    pul = _cyl(p1, BELT_W, (P_OFF, yb, zs), "y") + _cyl(6, hub1 - hub0, (P_OFF, y + s * (hub0 + hub1) / 2, zs), "y")
    pul -= spline_cut("sts3250", 3.4, (P_OFF, y + s * (fp + 1.5), zs), "y") + screw_path("sts3250", y + s * (fp + 3.2), y + s * (fp + 4.8 + BELT_W), (P_OFF, 0, zs), "y")
    tilt = math.degrees(math.atan2(P_OFF, P_DZ))
    drive("pitch", br, (P_OFF, y, zs), pul, bd.Pos(0, yb, zp) * bd.Rot(0, tilt, 0) * belt_part("wrist_pitch", zp + belt_centres("wrist_pitch"), zp, yb, "y"))

    # Pitch link: a plate on the yaw servo's face, cheeks beside the servo with the pitch journals, two lugs down to the yaw axis.
    fx, xl = 14.0, -24.5
    ys = ((fx, y, zp), (1, 0, 0), (0, 0, 1))
    k = _box(fx, fx + 3.5, y - 15, y + 15, zp - 13, zp + 21)
    for sy in (1, -1):
        k += _box(-14, fx + 1, *sorted((y + sy * 12.8, y + sy * 15)), zp - 13, zp + 14)
    k += _box(xl, fx + 1, y - 15, y + 15, zp - 13, zp - 10)
    for x0, x1 in ((fx, fx + 3.5), (xl, xl + 3.5)):
        k += _box(x0, x1, y - 8, y + 8, zy, zp - 11) + _cyl(8, 3.5, ((x0 + x1) / 2, y, zy), "x")
    k -= servo_shape(*ys, 0.15) + servo_mount_cut(*ys, 3.5) + _cyl(4.1, 70, (0, y, zy), "x")
    link = rig.add(_tag(k, f"wrist_link_{side}", H.C_STRUCT))
    rig.revolute(f"wrist_pitch_{side}", br, link, (0, y, zp), "y", limits("wrist_pitch", side), MOTOR["wrist_pitch"])
    rig.servo(f"wrist_yaw_{side}", *ys, link)
    # Journals: put in from outside through the bracket, screwed to the link's cheeks. The driven pulley is one of them.
    big = _cyl(7, hub1 - 15, (0, y + s * (hub1 + 15) / 2, zp), "y") + _cyl(p2, BELT_W, (0, yb, zp), "y")
    pin = _cyl(5, 11.9, (0, y - s * 20.95, zp), "y") + _cyl(7, 1.5, (0, y - s * 26.3, zp), "y") - _cyl(1.6, 80, (0, y, zp), "y")
    rig.fasten(f"wrist_pitch_pulley_{side}_fix", link, rig.add(_tag(big, f"wrist_pitch_pulley_{side}", H.C_STRUCT)))
    rig.fasten(f"wrist_pitch_pin_{side}_fix", link, rig.add(_tag(pin, f"wrist_pitch_pin_{side}", H.C_STRUCT)))
    pul = _cyl(y1, BELT_W, (YAW_BELT_X, y, zp), "x") + _cyl(6, YAW_BELT_X - BELT_W / 2 - fx - 1.6, ((YAW_BELT_X - BELT_W / 2 + fx + 1.6) / 2, y, zp), "x")
    pul -= spline_cut("sts3250", 3.4, (fx + 1.5, y, zp), "x") + screw_path("sts3250", fx + 3.2, YAW_BELT_X + BELT_W / 2, (0, y, zp), "x")
    drive("yaw", link, (0, y, zp), pul, bd.Pos(YAW_BELT_X, y, zy) * belt_part("wrist_yaw", zp, zy, YAW_BELT_X, "x"))
    return link, zy


YAW_BELT_X = 14.0 + 3.5 + 0.8 + BELT_W / 2                # plane of the yaw belt


def roll_servo(s, y, z_wt):
    return (0, y, z_wt + 4), (0, 0, -1), (0, s, 0)


def hand_mount(rig, palm, side, y, zy):
    """Two feet on the palm, one each side of the link's lugs, and the axle through both. The front foot carries the driven pulley."""
    xa, xr, z0 = YAW_BELT_X + BELT_W / 2, -25.5, zy - PALM_D

    def foot(x0, x1, f0, f1, *more):
        m = _box(f0, f1, y - 16, y + 16, z0, z0 + 4) + _box(x0, x1, y - 8, y + 8, z0, zy) + _cyl(8, x1 - x0, ((x0 + x1) / 2, y, zy), "x")
        for q in more:
            m += q
        return m - _cyl(4, 90, (0, y, zy), "x")
    front = foot(xa, xa + 4, xa + 0.5, 38, _cyl(belt_radii("wrist_yaw")[1], BELT_W, (YAW_BELT_X, y, zy), "x"))
    pin = _cyl(4, xa + 4 - xr + 4, ((xa + xr) / 2, y, zy), "x") - _cyl(1.6, 90, (0, y, zy), "x")
    for part, name in ((foot(xr - 4, xr, xr - 4, 16, _box(xr - 12, xr, y - 16, y + 16, z0, z0 + 4)), "hand_mount"), (front, "hand_mount_front"), (pin, "wrist_yaw_pin")):
        rig.fasten(f"{name}_{side}_fix", palm, rig.add(_tag(part, f"{name}_{side}", H.C_STRUCT)))


# Feetech STS3032 finger servo, measured in the maker's 3D file: case 23 x 12 x 28.6 mm, ears 32 mm long 20.55 mm above its back,
# four holes 28 x 7 mm apart, shaft 5.8 mm off centre, 31.9 mm high with the spline.
FINGER_SERVO_KG = 0.0206                                  # not in MOTOR: the sizing engine has no fingertip load case yet
PALM_T = 35.0                                             # palm thickness: the ears sit in slots in its walls


def finger_servo(x, y, z_back, up, s, c=0.0):
    def zz(a, b):
        return sorted((z_back + up * a, z_back + up * b))
    q = _box(x - 6 - c, x + 6 + c, y - 11.5 - c, y + 11.5 + c, *zz(0, 28.6))
    q += _box(x - 6 - c, x + 6 + c, y - 16 - c, y + 16 + c, *zz(20.55 - c, 21.95 + c))
    return q + _cyl(SPLINE["sts3032"][0] / 2 - 0.25 + c, 4, (x, y + s * 5.8, z_back + up * 29.9), "z")   # spline at its tooth roots


def palm_hand(rig, link, side, s, y, zy):
    """humanoid.py's hand with a palm thick enough for the real finger servos, which replace its stand-in boxes."""
    keep = H.PALM, H.HAND_SERVO
    H.PALM, H.HAND_SERVO = (keep[0][0], PALM_T, keep[0][2]), dict(keep[1], size=(12.0, 23.0, 31.9))
    try:
        H.hand(rig, link, side, s, y, zy - PALM_D, (0, y, zy))
    finally:
        H.PALM, H.HAND_SERVO = keep
    parts = {p.label: p for p in rig.parts}
    palm, z0 = parts[f"palm_{side}"], zy - PALM_D - keep[0][2]
    add, cut = None, None
    jobs = [(f"finger_{f}_mcp", v[0], z0 + 43.9, -1) for f, v in H.FINGERS.items()]               # shafts towards the knuckles
    jobs += [("thumb_rotation", H.FINGERS["index"][0], z0 + 45.0, 1), ("thumb_mcp", H.FINGERS["middle"][0], z0 + 45.0, 1)]
    for name, x, zb, up in jobs:
        parts[f"actuator_{name}_{side}"].wrapped = finger_servo(x, y, zb, up, s).wrapped
        for sy in (1, -1):                                # the ears sit in closed slots: no screws, the two halves hold them
            q = _box(x - 7.8, x + 7.8, *sorted((y + sy * 11.8, y + sy * 15)), *sorted((zb + up * 15.5, zb + up * 24.0)))
            add = q if add is None else add + q
        q = finger_servo(x, y, zb, up, s, 0.2)
        cut = q if cut is None else cut + q
    for x, z in palm_posts(z0):                           # posts between the servos, for the screws that join the halves
        add += _box(x - 3, x + 3, y - 15, y + 15, z - 4, z + 4)
    whole, ys = bd.Part(palm.wrapped) + add - cut, y + s * PALM_SPLIT
    back = _box(-60, 60, *sorted((ys, ys + s * 40)), z0 - 10, z0 + 120)
    for x, z in palm_posts(z0):
        whole -= _cyl(2.6, 10, (x, y + s * (PALM_T / 2 + 5 - 2.6), z), "y")                    # sunk heads
    post, passages = finger_drive(rig, parts, palm, side, s, y, z0, ys)
    whole = whole + post - passages
    palm.wrapped = (whole - back).wrapped
    rig.fasten(f"palm_back_{side}_fix", palm, rig.add(_tag(whole & back, f"palm_back_{side}", H.C_GRIP)))


PALM_SPLIT = 5.8                    # the halves meet at the servo shafts, so every servo lifts straight out


# Finger drive (handoff/streamlined/CAD_OPEN_ITEMS.md item 3; numbers in tools/streamlined_checks/finger_drive.py). Each finger's
# STS3032 turns a spool on its spline. A closed loop of 0.8 mm braided UHMWPE leaves the spool's drum towards the palm side at two
# heights, turns down over two MR52 bearings (2 x 5 x 2.5) on a post, goes through the palm's floor and wraps two grooves in the
# proximal phalanx's knuckle, one each side, anchored there: no return spring, the servo pulls both ways. PIP and DIP follow through
# two fixed cables, as the model's `mimic` does: one from the palm floor round a groove at the MCP (radius 5) to the middle
# phalanx's knuckle (radius 5): PIP = 1.0 x MCP; one from the proximal phalanx round a groove at the PIP (3.75) to the distal (5):
# DIP = 0.75 x PIP. The cables are not drawn. The thumb's two servos are not connected yet.
SPOOL_R, SPOOL_Z = 3.0, (6.6, 15.0)                       # drum radius; spool from the palm floor's level + 6.6 to under the servo
DRIVE_X, COUPLE_X = 3.0, 5.5                              # groove planes either side of each finger's middle (drive, coupling)
IDLER_R, IDLER_W, IDLER_BACK = 2.5, 2.5, 6.0              # MR52 outside radius and width; drum axis -> idler axis, towards the palm side
STRAND_Z = (11.0, 8.5)                                    # the loop's two strands leave the drum this high above the palm's bottom


def _ring(seg, r_in, r_out, g, s):
    """Groove round a finger joint: in the segment's frame (x along it, z along the joint axis), at x offset g from the finger's middle."""
    o, u, a = seg
    loc = bd.Location(bd.Plane(origin=o, x_dir=u, z_dir=a))
    return loc * bd.Pos(0, 0, -s * g) * (bd.Cylinder(r_out, 1.2) - bd.Cylinder(r_in, 1.2))


def _slot(seg, length, r_in, r_out, g, s):
    """Channels along a segment for a coupling cable, on both faces, from depth r_in."""
    o, u, a = seg
    loc = bd.Location(bd.Plane(origin=o, x_dir=u, z_dir=a))
    h = r_out - r_in
    return sum((loc * bd.Pos(length / 2, sy * (r_in + h / 2), -s * g) * bd.Box(length, h, 1.2) for sy in (1, -1)), bd.Part())


def finger_drive(rig, parts, palm, side, s, y, z0, ys):
    """Adds the spools and idlers and cuts the grooves in the finger segments. Returns what the palm gains (the idler posts) and loses
    (the cable passages)."""
    cut, add = bd.Part(), bd.Part()
    down = (0.0, 0.0, -1.0)
    for f, (xf, lengths, r, fw) in H.FINGERS.items():
        # The joints as humanoid.py builds them: origin, direction of the segment, joint axis.
        a, o, cum, segs = (-float(s), 0.0, 0.0), (xf, y, z0 - r - H.JGAP), 0.0, []
        for k in range(3):
            cum += H.FINGER_BUILT[k]
            u = H._rot(down, a, cum)
            segs.append((o, u, a))
            o = H._v(o, u, lengths[k])
        rm = r - 1.5                                      # drive groove radius: 6.5 mm in the 16 mm fingers
        prox, mid, dist = (parts[f"finger_{f}_{n}_{side}"] for n in ("proximal", "middle", "distal"))
        g = _ring(segs[0], rm, r + 0.6, DRIVE_X, s) + _ring(segs[0], rm, r + 0.6, -DRIVE_X, s)
        g += _ring(segs[0], 5.0, r + 0.6, -COUPLE_X, s) + _slot(segs[0], lengths[0], 5.0, r + 0.6, -COUPLE_X, s)
        prox.wrapped = (bd.Part(prox.wrapped) - g).wrapped
        g = _ring(segs[1], 5.0, r + 0.6, -COUPLE_X, s) + _ring(segs[1], 3.75, r + 0.6, COUPLE_X, s)
        g += _slot(segs[1], lengths[1], 3.75, r + 0.6, COUPLE_X, s)
        mid.wrapped = (bd.Part(mid.wrapped) - g).wrapped
        dist.wrapped = (bd.Part(dist.wrapped) - _ring(segs[2], 5.0, r + 0.6, COUPLE_X, s)).wrapped

        # Spool on the servo's spline: hub, flanges, drum; an M2.3 from below holds it on.
        z = lambda h: z0 + h                              # noqa: E731
        sp = _cyl(3.6, 3.0, (xf, ys, z(13.5)), "z") + _cyl(3.6, 0.4, (xf, ys, z(11.8)), "z")
        sp += _cyl(SPOOL_R, 4.6, (xf, ys, z(9.3)), "z") + _cyl(3.6, 0.4, (xf, ys, z(6.8)), "z")
        sp -= spline_cut("sts3032", 3.0, (xf, ys, z(13.5)), "z") + screw_path("sts3032", z(12.0), z(SPOOL_Z[0]), (xf, ys, 0), "z")
        rig.fasten(f"spool_finger_{f}_{side}_fix", palm, rig.add(_tag(sp, f"spool_finger_{f}_{side}", H.C_STRUCT)))
        # Idlers on 2 mm steel pins from a post on the palm floor; both strands then run down to the knuckle.
        yc = ys - s * IDLER_BACK
        add += _box(xf - 1.5, xf + 1.5, yc - 1.2, yc + 1.2, z(2.0), z(10.0))
        for k, (sx, hz) in enumerate(((1, STRAND_Z[0]), (-1, STRAND_Z[1]))):
            c = (xf + sx * (DRIVE_X), yc, z(hz - IDLER_R))
            q = _cyl(IDLER_R, IDLER_W, c, "x") + _cyl(1.0, 3.0, (xf + sx * 3.0, yc, z(hz - IDLER_R)), "x")
            rig.fasten(f"pin_finger_idler_{f}_{'ab'[k]}_{side}_fix", palm,
                       rig.add(_tag(q, f"pin_finger_idler_{f}_{'ab'[k]}_{side}", C_STEEL)))
            # Passage through the floor, from under the idler to the knuckle groove (generous: the strand runs at an angle).
            cut += _box(xf + sx * DRIVE_X - 0.8, xf + sx * DRIVE_X + 0.8, *sorted((yc - s * (IDLER_R + 1.5), y + s * 1.0)), z0 - 1, z(3.5))
        for sy in (1, -1):                                # PIP coupling cable: anchored above the floor, either side of the MCP
            cut += _cyl(0.8, 6, (xf - COUPLE_X, y + sy * 5.0, z(1.5)), "z")
    return add, cut


def palm_posts(z0):
    return [(x, z0 + h) for x, h in ((18.5, 18.0), (-18.5, 18.0), (18.5, 70.0), (-18.5, 70.0))]


def arm(rig, torso, side):
    s = 1 if side == "left" else -1
    y, z = s * Y_ARM, Z_SHOULDER

    sp = (0, s * (TORSO_HW - LEN("shoulder_pitch") / 2), z)
    rig.actuator("shoulder_pitch", f"shoulder_pitch_{side}", sp, "y", torso)
    ring = lip("shoulder_pitch", sp, "y", s, R("shoulder_pitch") + 14) & _box(-70, 70, -TORSO_HW, TORSO_HW, Z_TORSO0, Z_TORSO1 - 3.2)
    rig.fasten(f"shoulder_ring_{side}_fix", torso, rig.add(_tag(ring, f"shoulder_ring_{side}", H.C_STRUCT)))      # let into the printed wall
    yp = TORSO_HW + GAP
    b = _cyl(flange("shoulder_pitch", 34), PLATE, (0, s * (yp + PLATE / 2), z), "y") + _box(-24, 24, s * yp, s * (yp + PLATE + 14), z - 30, z + 30)
    bx = _box(19, LEN("shoulder_roll") / 2, *sorted((s * yp, s * (yp + PLATE + 24))), z - 36, z + 36)
    b = b + bx - _cyl(R("shoulder_roll"), LEN("shoulder_roll") + 40, (-20, y, z), "x")      # open behind: the motor comes in from there
    b += lip("shoulder_roll", (0, y, z), "x", 1) + (lip("shoulder_roll", (0, y, z), "x", 1, R("shoulder_roll") + 4) & bx)
    xs = -LEN("shoulder_roll") / 2 - 0.4 - STRAP           # strap behind the roll motor for the idler pin
    b += _box(xs + STRAP, -23, *sorted((s * yp, s * (yp + PLATE + 5.4))), z - 20, z + 20) - _cyl(R("shoulder_roll"), 120, (0, y, z), "x")
    st = _box(xs, xs + STRAP, *sorted((s * yp, y)), z - 18, z + 18) + _box(xs, xs + STRAP, *sorted((s * yp, s * (yp + PLATE + 5.4))), z - 20, z + 20) + _cyl(18, STRAP, (xs + STRAP / 2, y, z), "x")
    bracket = rig.add(_tag(b, f"shoulder_bracket_{side}", H.C_STRUCT))
    strap = rig.add(_tag(strap_seat(st, "shoulder_roll", (xs, y, z), "x", -1), f"shoulder_strap_{side}", H.C_STRUCT))
    rig.fasten(f"shoulder_strap_{side}_fix", bracket, strap)
    rig.revolute(f"shoulder_pitch_{side}", torso, bracket, sp, "y", limits("shoulder_pitch", side), MOTOR["shoulder_pitch"])
    rig.actuator("shoulder_roll", f"shoulder_roll_{side}", (0, y, z), "x", bracket)

    # Everything outboard of the roll joint is built hanging, then leaned out by ARM_TILT about the roll axis.
    p0, j0 = len(rig.parts), len(rig.joints)
    xi, zb = LEN("shoulder_roll") / 2 + GAP, z - R("shoulder_roll") - 2
    xb = LEN("shoulder_roll") / 2 + IDLER                  # idler arm, behind the strap
    u = _box(-xb - 6, xi + 6, y - 22, y + 22, zb - 8, zb - 2) - _cyl(13, 20, (0, y, zb), "z")
    u += _cyl(flange("shoulder_roll", 30), 6, (xi + 3, y, z), "x") + _box(xi, xi + 6, y - 22, y + 22, zb - 8, z)
    u += _cyl(18, 6, (-xb - 3, y, z), "x") + _box(-xb - 6, -xb, y - 16, y + 16, zb - 8, z) - _cyl(12, 12, (-xb - 3, y, z), "x")
    upper = rig.add(_tag(u, f"link_upper_{side}", H.C_LINK))
    idler_bearing(rig, "shoulder_roll", side, upper, strap, (xs, y, z), "x", -1)
    zy = zb - 8 - LEN("shoulder_yaw")
    sw, rw, lw = (0, y, zy + LEN("shoulder_yaw") / 2), R("shoulder_yaw"), LEN("shoulder_yaw")
    rig.actuator("shoulder_yaw", f"shoulder_yaw_{side}", sw, "z", upper)
    c = _cyl(rw + 2.5, lw, sw, "z") + _box(-40, 40, y - 20, y + 20, zb - 12, zb - 8)      # cup: the motor drops in, its feet go to the upper link
    for dx, dy in ((40, 9), (9, 40)):
        c -= _box(-dx, dx, y - dy, y + dy, zy + 12, zb - 18)
    c = c - _cyl(rw + BORE, lw + 2, sw, "z") + lip("shoulder_yaw", sw, "z", -1, rw + 2.5)
    rig.fasten(f"shoulder_yaw_cup_{side}_fix", upper, rig.add(_tag(c, f"shoulder_yaw_cup_{side}", H.C_STRUCT)))

    ze, re, le = z - L_UPPER, R("elbow"), LEN("elbow") / 2
    el = (0, y, ze)
    b = _cyl(flange("shoulder_yaw", 25), 6, (0, y, zy - GAP - 3), "z")
    b += _box(-20, 20, y - 20, y + 20, ze + re + 6, zy - GAP - 6) - _box(-17, 17, y - 17, y + 17, ze + re + 6, zy - GAP - 6)
    b += _box(-20, 20, y - 20, y + 20, ze + re + 1, ze + re + 6.5)
    b += (_cyl(re + 4, 2 * le - 2, el, "y") & _box(-32, 32, y - le + 1, y + le - 1, ze + 8, ze + re + 6)) - _cyl(re, 3 * le, el, "y")
    b += _cyl(re + 3, 8, (0, y + s * (le - RING[MOTOR["elbow"]]["back"] - 4), ze), "y") - _cyl(re, 3 * le, el, "y")     # hoop behind the ring
    b += lip("elbow", el, "y", s) + (lip("elbow", el, "y", s, re + 4) & _box(-32, 32, y - le, y + le, ze + 8, ze + re + 6))
    ys = y - s * (le + 0.4 + STRAP / 2)                    # strap down the motor's inner side for the idler pin
    st = _box(-13, 13, ys - STRAP / 2, ys + STRAP / 2, ze, ze + re + 6) + _cyl(13, STRAP, (0, ys, ze), "y") + _box(-20, 20, ys - STRAP / 2, ys + STRAP / 2, ze + re + 0.3, ze + re + 14)
    yf = sorted((y - s * 18, y - s * (le + 0.4)))          # foot of the strap: a slab and two posts, four screws
    b += _box(-20, 20, *yf, ze + re + 0.3, ze + re + 6)
    for sx in (1, -1):
        b += _box(*sorted((sx * 10, sx * 20)), *yf, ze + re + 5, ze + re + 14)
    elbow_br = rig.add(_tag(b, f"elbow_bracket_{side}", H.C_STRUCT))
    strap = rig.add(_tag(strap_seat(st, "elbow", (0, y - s * (le + 0.4 + STRAP), ze), "y", -s), f"elbow_strap_{side}", H.C_STRUCT))
    rig.fasten(f"elbow_strap_{side}_fix", elbow_br, strap)
    rig.revolute(f"shoulder_yaw_{side}", upper, elbow_br, (0, y, zy), "z", limits("shoulder_yaw", side), MOTOR["shoulder_yaw"])
    rig.actuator("elbow", f"elbow_{side}", el, "y", elbow_br)

    z_top, z_wt = ze - H.FOREARM_START, ze - L_FOREARM
    def across(e):                                        # 4 mm wider on the inner side, where the idler arm stands further out
        return sorted((y + s * (le + e), y - s * (le + e + IDLER - GAP)))
    sleeve = _round_z(_box(-20, 20, *across(8.5), z_wt, z_top), 8) - _round_z(_box(-18, 18, *across(6.5), z_wt, z_top), 6)
    f = None
    end = _round_z(_box(-18, 18, *across(6.5), z_wt, z_wt + 4), 6)
    for sx in (1, -1):                                    # blocks beside the servo for the screws through the tube
        end += _box(*sorted((sx * 12.8, sx * 18)), y - 11, y + 11, z_wt + 3, z_wt + 11)
    end -= servo_mount_cut(*roll_servo(s, y, z_wt), 4)     # the servo screws to it, then both slide into the tube
    f = _round_z(_box(-18, 18, *across(6.5), z_top - 4, z_top), 6) - _cyl(12, 400, (0, y, z_top), "z")
    for sy in (1, -1):
        out = sy == s                                         # output side, bearing side
        yc = y + sy * (le + (GAP if out else IDLER) + 3)
        rd, hw = (flange("elbow", 18), 18) if out else (17.5, 15)
        f += _cyl(rd, 6, (0, yc, ze), "y") + _box(-hw, hw, yc - 3, yc + 3, z_top, ze)
        if not out:
            f -= _cyl(12, 12, (0, yc, ze), "y")
    fore = rig.add(_tag(f, f"link_forearm_{side}", H.C_LINK))
    sl = rig.add(_tag(sleeve, f"forearm_tube_{side}", C_CARBON))
    rig.fasten(f"forearm_tube_{side}_bond", fore, sl)
    end = rig.add(_tag(end, f"forearm_end_{side}", H.C_LINK))
    rig.fasten(f"forearm_end_{side}_fix", fore, end)
    rig.revolute(f"elbow_{side}", elbow_br, fore, el, "y", limits("elbow", side), MOTOR["elbow"])
    idler_bearing(rig, "elbow", side, fore, strap, (0, y - s * (le + 0.4 + STRAP), ze), "y", -s)
    link, zy = wrist(rig, end, side, s, y, z_wt)
    palm_hand(rig, link, side, s, y, zy)
    hand_mount(rig, next(p for p in rig.parts if p.label == f"palm_{side}"), side, y, zy)

    a = math.radians(s * ARM_TILT)
    ca, sa = math.cos(a), math.sin(a)

    def turn(v, about=(0, 0, 0)):
        dy, dz = v[1] - about[1], v[2] - about[2]
        return [v[0], about[1] + ca * dy - sa * dz, about[2] + sa * dy + ca * dz]

    loc = bd.Pos(0, y, z) * bd.Rot(s * ARM_TILT, 0, 0) * bd.Pos(0, -y, -z)
    for p in rig.parts[p0:]:
        p.location = loc * p.location
    for j in rig.joints[j0:]:
        j["origin_mm"], j["axis"] = turn(j["origin_mm"], (0, y, z)), turn(j["axis"])
    rig.revolute(f"shoulder_roll_{side}", bracket, upper, (0, y, z), "x", limits("shoulder_roll", side), MOTOR["shoulder_roll"])


def neck_and_head(rig, torso):
    rig.servo("neck_yaw", (0, 0, Z_TORSO1 - WALL), (0, 0, 1), (-1, 0, 0), torso)
    zd = Z_TORSO1 + GAP                                   # the pitch servo stands on the neck disc, its body up inside the head
    z_np, fy = zd + 6 + 0.6 + 9.6, 14.5
    b = _cyl(7, zd - Z_TORSO1 + WALL - 1.5, (0, 0, (zd + Z_TORSO1 - WALL + 1.5) / 2), "z") + _cyl(25, 6, (0, 0, zd + 3), "z")
    b += _box(-14, 14, fy, fy + 3.5, zd, z_np + 21)
    b -= servo_mount_cut((0, fy, z_np), (0, 1, 0), (0, 0, 1), 3.5) + spline_cut("sts3250", 3.2, (0, 0, Z_TORSO1 - WALL + 1.4), "z")
    b -= screw_path("sts3250", Z_TORSO1 - WALL + 3.0, zd + 6, (0, 0, 0), "z")             # M3 x 10 from the top, before the pitch servo goes on
    neck = rig.add(_tag(b, "neck_bracket", H.C_STRUCT))
    rig.revolute("neck_yaw", torso, neck, (0, 0, Z_TORSO1), "z", LIMITS["neck_yaw"], MOTOR["neck_yaw"])
    rig.servo("neck_pitch", (0, fy, z_np), (0, 1, 0), (0, 0, 1), neck)
    # Placeholder head: a crown over an open face ring, on a yoke round the pitch servo.
    zc = HEAD_TOP - 62
    crown = bd.Pos(0, 0, zc) * bd.scale(bd.Sphere(62), by=(1.5, 1.15, 1.0))
    crown -= bd.Pos(0, 0, zc) * bd.scale(bd.Sphere(57), by=(1.5, 1.15, 1.0))
    crown = crown & _box(-100, 100, -80, 80, zc, HEAD_TOP)
    ring = _box(-12, 12, -62, 62, z_np + 19, zc + 6)
    ring = _round_z(ring, 5) - _box(-20, 20, -50, 50, z_np + 30, zc - 2)
    hd = crown + bd.Pos(45, 0, 0) * ring + _box(-44, -32, -24.6, 23, z_np + 19, zc + 25)
    horn = _cyl(6, 3.0, (0, 17.5, z_np), "y") - spline_cut("sts3250", 2.2, (0, 16.9, z_np), "y") - _cyl(1.65, 4, (0, 18.5, z_np), "y")
    for a in (90, 210, 330):                              # three M2 from the head's arm into the hub carry the torque; the M3 holds it on
        horn -= _cyl(0.8, 2.5, (4.2 * math.cos(math.radians(a)), 17.75, z_np + 4.2 * math.sin(math.radians(a))), "y")
    for y0, y1 in ((19, 23), (-24.6, -20.6)):             # output side, idler side
        hd += _cyl(9.4, 4, (0, (y0 + y1) / 2, z_np), "y") + _box(-9.4, 9.4, y0, y1, z_np, z_np + 29) + _box(-44, 50, y0, y1, z_np + 19, z_np + 29)
    hd -= _cyl(3.0, 2 * 20.8, (0, -2.8, z_np), "y") + screw_path("sts3250", 19.0, 23.0, (0, 0, z_np), "y")
    for a in (90, 210, 330):
        hd -= _cyl(1.1, 4.2, (4.2 * math.cos(math.radians(a)), 21.0, z_np + 4.2 * math.sin(math.radians(a))), "y")
    head = rig.add(_tag(hd, "head", H.C_STRUCT))
    horn = rig.add(_tag(horn, "horn_neck_pitch", H.C_STRUCT))
    rig.revolute("neck_pitch", neck, head, (0, 0, z_np), "y", LIMITS["neck_pitch"], MOTOR["neck_pitch"])
    rig.fasten("horn_neck_pitch_fix", head, horn)


def attachments():
    """Screws between our own parts, left side: (part with the clear hole, part with the thread, size, points, direction, clear length,
    thread length, countersunk). Points are on the head's side. The right side is mirrored."""
    out, y0, zt = [], Y_LEG, Z_HIP - YAW_DROP
    for k in range(8):                                    # hip pitch ring: radial, through the barrel's wall
        a = math.radians(11.25 + 45 * k)
        u = (math.cos(a), 0.0, math.sin(a))
        out.append(("pelvis", "hip_pitch_ring_left", 3, [(u[0] * 67, PELVIS_HW - 7, Z_HIP + u[2] * 67)], (-u[0], 0, -u[2]), 4.9, 7, False))
    out.append(("hip_yaw_cup_left", "hip_roll_bracket_left", 5, [(x, y0 + w, zt - 6) for x in (57, -56.5) for w in (13, -13)], (0, 0, 1), 6, 6, False))
    za, zb, xp = Z_U0 + H_A, Z_U0 + H_B, R("ankle_a") + 12
    out.append(("shank_plate_left", "link_shank_left", 3, [(xp, y0 + w, z) for w in (23, -23) for z in (za, zb, Z_U0 + 32, KNEE_BOX_TOP - 4)], (-1, 0, 0), 4, 8, False))
    ring = [(47.5 * math.cos(math.radians(a)), TORSO_HW, Z_SHOULDER + 47.5 * math.sin(math.radians(a))) for a in (30, -5, -40, -75, -105, -140, -175, 150)]
    out.append(("shoulder_ring_left", "torso", 3, ring, (0, -1, 0), 3, 6, True))
    zm = Z_UW + W_H
    xw = TORSO_LOW[0] / 2
    for sx, ys in ((1, (48, 12, -12, -48)), (-1, (36, 12, -12, -36))):
        out.append(("torso", "waist_frame", 4, [(sx * (xw + 1), w, zm - 38) for w in ys], (-sx, 0, 0), 5.2, 5, False))
    for part, w in (("waist_frame", 53), ("waist_ring_b", -53)):
        out.append(("torso", part, 4, [(xw + 2, w, zm + 38)], (-1, 0, 0), 6.2, 5, False))
    out.append(("waist_yaw_cup", "pelvis", 5, [(a, b, Z_WAIST + 5) for a in (37, -37) for b in (37, -37)], (0, 0, -1), 5, 6, True))     # countersunk: the cable drum's floor lies on the foot
    out.append(("torso_back", "torso", 3, [(-TORSO_AT(zz) - 0.0, w, zz) for zz in (PANEL_Z[0] + 4.5, PANEL_Z[1] - 4.5) for w in (54, 18, -18, -54)], (1, 0, 0), 4, 6, False))
    for xo, y, z, dep in SIDE_SCREWS():                        # six more down each side edge, into the corner pads' bosses (owner, 24 Dec)
        out.append(("torso_back", "torso", 3, [(xo, sy * y, z) for sy in (1, -1)], (1, 0, 0), round(dep + 0.3, 1), 6, False))
    for x, dz, sz in WAIST_RING_AT:
        hd = 5.0 if sz == 5 else 4.0
        out.append(("waist_ring_b", "waist_frame", sz, [(x, -(LEN("waist_a") + 1) + hd, zm + dz)], (0, 1, 0), LEN("waist_a") + 1 - hd - W_SPLIT, 2.2 * sz, False))
    # Bearing straps
    xs, kh = -LEN("hip_roll") / 2 - GAP - REAR_ROOM + 0.6, LEN("knee") / 2
    out.append(("hip_strap_left", "hip_pitch_bracket_left", 5, [(xs, Y_PLATE - 1.2, Z_HIP + w) for w in (23, -23)], (1, 0, 0), 6, 10, False))
    out.append(("hip_strap_left", "hip_pitch_bracket_left", 4, [(xs, Y_PLATE - 4, Z_HIP + w) for w in (8, -8)], (1, 0, 0), 6, 10, False))
    out.append(("knee_strap_left", "link_thigh_left", 4, [(px, y0 - kh - 0.4 - STRAP, Z_KNEE + pz) for px, pz in KNEE_STRAP_AT], (0, 1, 0), STRAP, 10, False))
    xs, yp = -LEN("shoulder_roll") / 2 - 0.4 - STRAP, TORSO_HW + GAP
    out.append(("shoulder_strap_left", "shoulder_bracket_left", 4, [(xs, yp + 6, Z_SHOULDER + w) for w in (15, -15)] + [(xs, yp + 4, Z_SHOULDER + w) for w in (5, -5)], (1, 0, 0), STRAP, 10, False))
    # Arm, built hanging; the same lean as the parts
    t, y, z = math.radians(ARM_TILT), Y_ARM, Z_SHOULDER

    def lean(p):
        dy, dz = p[1] - y, p[2] - z
        return (p[0], y + math.cos(t) * dy - math.sin(t) * dz, z + math.sin(t) * dy + math.cos(t) * dz)
    down, up, side = (0, math.sin(t), -math.cos(t)), (0, -math.sin(t), math.cos(t)), (0, -math.cos(t), -math.sin(t))
    zu = z - R("shoulder_roll") - 2
    out.append(("shoulder_yaw_cup_left", "link_upper_left", 4, [lean((a, y + b, zu - 12)) for a in (34, -34) for b in (14, -14)], up, 4, 6, False))
    ze, le = z - L_UPPER, LEN("elbow") / 2
    out.append(("elbow_strap_left", "elbow_bracket_left", 3, [lean((a, y - le - 0.4 - STRAP, ze + R("elbow") + h)) for a in (15, -15) for h in (3.2, 10.5)], (0, math.cos(t), math.sin(t)), STRAP, 8, True))
    out += [("forearm_tube_left", "forearm_end_left", 3, [lean((sx * 20, y + b, ze - L_FOREARM + 7.5)) for b in (6, -6)], (-sx, 0, 0), 2, 5, False) for sx in (1, -1)]
    zp = z - L_UPPER - L_FOREARM - WRIST_P
    zf = zp - WRIST_Y - PALM_D + 4
    out.append(("palm_back_left", "palm_left", 2.5, [lean((a, y + PALM_T / 2 - 2.6, b)) for a, b in palm_posts(zp - WRIST_Y - PALM_D - H.PALM[2])], side, PALM_T / 2 - 2.6 - PALM_SPLIT, 8, False))
    for half, b in (("palm_back_left", 12), ("palm_left", -12)):                             # each foot holds both halves of the palm
        out.append(("hand_mount_left", half, 3, [lean((a, y + b, zf)) for a in (-33.5, 10)], down, 4, 3.5, False))
        out.append(("hand_mount_front_left", half, 3, [lean((34.5, y + b, zf))], down, 4, 3.5, False))
    for sy in (1, -1):                                    # shin cover: M3 into rivet nuts in the carbon channel's flanges
        out.append(("cover_shank_left", "shank_plate_left", 3, [(74.0, y0 + sy * COVER_HW, z) for z in COVER_SCREW_Z], (0, -sy, 0), COVER_T + 1.5, 4.5, False))
    out.append(("power_board", "torso_back", 3, [(PB_X0 + PB_T, y, z) for y, z in PB_HOLES], (-1, 0, 0), PB_T, 5.0, False))    # into heat-set inserts
    out.append(("electronics_tray", "board_spacers", 2.5, [(x, y, TRAY_Z) for x, y in COMPUTE_HOLES], (0, 0, 1), TRAY_T, 11.7, True))   # M2.5 x 14 from under the tray; nut on the board
    out.append(("brake_resistor", "brake_plate", 4, [(BP_X[0] - BR_FLANGE, y, z) for y, z in BR_HOLES], (1, 0, 0), BR_FLANGE, 3.0, False))  # M4 x 6 into the tapped plate
    out.append(("brake_guard", "brake_plate", 3, [(GUARD[1] - GUARD_T, y, z) for y, z in GUARD_HOLES], (1, 0, 0), GUARD_T, 3.0, False))  # M3 x 6 into the tapped plate
    out.append(("electronics_tray", "imu_bracket", 3, [(x, y, TRAY_Z) for x, y in IMU_BRACKET_SCREWS], (0, 0, 1), TRAY_T, 3.5, True))   # M3 x 6 into inserts
    out.append(("imu", "imu_bracket", 2.5, [(66.0, y, z) for y, z in IMU_HOLES], (-1, 0, 0), 10.0, 3.0, False))                         # M2.5 x 14 into inserts
    out.append(("electronics_tray", "bus_rack", 3, [(x, y, TRAY_Z) for x, y in BUS_RACK_SCREWS], (0, 0, 1), TRAY_T, 3.5, True))         # M3 x 6 into inserts
    out.append(("bus_plate", "torso_back", 3, [(BUS_PLATE[1], y, z) for y, z in BUS_PLATE_HOLES], (-1, 0, 0), 3.0, 5.0, False))        # M3 x 8 into inserts
    for n in BUS_PANEL:                                                                                                                 # M2.5 x 18, nut behind the plate
        out.append((n, "bus_plate", 2.5, _adapter_holes(n), (-1, 0, 0), 13.65, 3.0, False))
    for n in HUBS:                                                                                                                      # M2.5 x 6 into inserts
        (_, _, hz), _, (hx, hy), hb = ELEC[n]                                                                                         # own names: y and z are the arm's below
        out.append((n, "bus_rack", 2.5, [(hx + a, hy + b, hb + hz) for a in (-12.7, 12.7) for b in (-7.62, 7.62)], (0, 0, -1), hz, 3.0, False))
    out.append(("cable_drum", "waist_yaw_cup", 3, [(x, y, DRUM_FLOOR[1]) for x, y in DRUM_SCREWS], (0, 0, -1), DRUM_FLOOR[1] - DRUM_FLOOR[0], 4.0, True))
    out.append(("waist_bracket", "drum_hub", 3, [(x, y, Z_YAW + GAP + 6.0) for x, y in HUB_SCREWS], (0, 0, -1), Z_YAW + GAP + 6.0 - HUB_Z[1] - 1.0, 5.0, False))   # into heat-set inserts
    out.append(("leg_board", "pelvis", 3, [(LB_X0, y, z) for y, z in LB_HOLES], (1, 0, 0), -44.0 - LB_X0, 7.0, False))   # M3 x 55 through the spacer tubes, 6 mm into the wall
    out.append(("brake_plate", "torso_back", 3, [(BP_X[0], y, z) for y, z in BP_HOLES], (1, 0, 0), BP_X[1] - BP_X[0] + 6.0, 4.0, False))   # into heat-set inserts
    out.append(("wrist_pitch_pulley_left", "wrist_link_left", 2.5, [lean((4.5 * math.cos(a), y + 30.0, zp + 4.5 * math.sin(a))) for a in (0.5, 2.6, 4.7)], side, 15, 2.2, False))
    return out


def TORSO_CORNER(z):
    """Centre (x of the back corner, |y|) of the torso's rounded back corners at height z: 20 mm corners on the lofted section."""
    z1 = Z_SHOULDER - R("shoulder_pitch") - 12
    k = min(1.0, max(0.0, (z - Z_TORSO0) / (z1 - Z_TORSO0)))
    hx, hy = (TORSO_LOW[i] / 2 + k * (TORSO_CHEST[i] - TORSO_LOW[i]) / 2 for i in (0, 1))
    return -(hx - 20.0), hy - 20.0


def SIDE_SCREWS():
    """(x of the panel's outer face, |y|, z, panel depth along x) of each side-edge screw, left side; the right is its mirror."""
    out = []
    for z in SIDE_SCREW_Z:
        cx, cy = TORSO_CORNER(z)
        xo = cx - math.sqrt(20.0 ** 2 - SIDE_DY ** 2)
        xi = cx - math.sqrt((20.0 - WALL) ** 2 - SIDE_DY ** 2)
        out.append((xo, cy + SIDE_DY, z, xi - xo))
    return out


def TORSO_AT(z):
    """Half depth of the torso (front or back wall's outer face) at height z."""
    z1 = Z_SHOULDER - R("shoulder_pitch") - 12
    return (TORSO_LOW[0] + (TORSO_CHEST[0] - TORSO_LOW[0]) * min(1, (z - Z_TORSO0) / (z1 - Z_TORSO0))) / 2


CLIPS_FILE = Path(__file__).resolve().parent / "streamlined_clips.json"      # written by streamlined_cables.py from the cable routes
CLIP_W, CLIP_T = 9.5, 1.2                 # nylon P-clip: band width and thickness (typical catalogue sizes; proposal)


def pclips(rig):
    """The cables list's P-clips, two per joint a bundle crosses, each on the part its route runs along there. A clip that the route
    puts on a board, a bought part or a motor's housing is held by the structure that part is screwed to. Drawn as the clip's band round the bundle; its
    screw tab and screw are fitted on the first robot."""
    if not CLIPS_FILE.exists():
        return
    by = {p.label: p for p in rig.parts}
    up = {j["child"]: j["parent"] for j in rig.joints if j["type"] == "fixed"}
    def holder(lab):
        while (lab in ELEC or lab in BOUGHT or lab.startswith(("power_board", "leg_board", "brake_", "actuator_"))) and lab in up:
            lab = up[lab]
        return lab
    for c in json.loads(CLIPS_FILE.read_text()):
        r = c["bore_mm"] / 2
        pl = bd.Plane(origin=bd.Vector(*c["at"]) - bd.Vector(*c["dir"]) * (CLIP_W / 2), z_dir=bd.Vector(*c["dir"]))
        band = bd.Solid.make_cylinder(r + CLIP_T, CLIP_W, pl) - bd.Solid.make_cylinder(r, CLIP_W, pl)
        name = f"pclip_{c['joint']}_{c['end']}"
        rig.fasten(f"{name}_fix", by[holder(c["owner"])], rig.add(_tag(bd.Part(band.wrapped), name, "#2B2B2B")))


def build():
    rig = Rig(0.0)
    pelvis = rig.add(pelvis_part())
    for side in ("left", "right"):
        leg(rig, pelvis, side)
    frame = waist(rig, pelvis)
    _p = {p.label: p for p in rig.parts}
    rig.fasten("cable_drum_fix", _p["waist_yaw_cup"], rig.add(cable_drum()))
    rig.fasten("drum_hub_fix", _p["waist_bracket"], rig.add(drum_hub()))
    rig.fasten("leg_board_fix", pelvis, rig.add(leg_board()))
    torso, panel = torso_part()
    torso = rig.add(torso)
    rig.fasten("torso_mount", frame, torso)
    back = rig.add(panel)
    rig.fasten("torso_back_fix", torso, back)
    rig.fasten("power_board_fix", back, rig.add(power_board()))
    bp = rig.add(brake_plate())
    rig.fasten("brake_plate_fix", back, bp)
    rig.fasten("brake_resistor_fix", bp, rig.add(brake_resistor()))
    rig.fasten("brake_guard_fix", bp, rig.add(brake_guard()))
    bpl = rig.add(bus_plate())
    rig.fasten("bus_plate_fix", back, bpl)
    tray = rig.add(tray_part())
    rig.fasten("electronics_tray_fix", torso, tray)
    rig.fasten("board_spacers_fix", tray, rig.add(board_spacers()))
    for st in battery_straps():
        rig.fasten(f"{st.label}_fix", tray, rig.add(st))
    ib = rig.add(imu_bracket())
    rig.fasten("imu_bracket_fix", tray, ib)
    rk = rig.add(bus_rack())
    rig.fasten("bus_rack_fix", tray, rk)
    for name, (size, _, (x, y), z) in ELEC.items():
        box = _box(x - size[0] / 2, x + size[0] / 2, y - size[1] / 2, y + size[1] / 2, z, z + size[2])
        if name == "compute":                             # nothing under its board at the corner holes (NVIDIA's STEP): room for the spacers
            for hx, hy in COMPUTE_HOLES:
                box -= _cyl(2.7, 4.9, (hx, hy, z + 2.45), "z")
        parent = ib if name == "imu" else bpl if name in BUS_PANEL else rk if name in BUS_TRAY or name in HUBS else tray
        rig.fasten(f"{name}_mount", parent, rig.add(_tag(box, name, H.C_ELEC)))
    import converter_bracket as CB, relay_mount as RM
    br = rig.add(CB.bracket())                            # inside the front of the chest; screwed to the front wall
    rig.fasten("converter_bracket_fix", torso, br)
    rig.fasten("converter_rail_fix", br, rig.add(CB.rail()))
    rig.fasten("converter_12v_mount", br, rig.add(CB.converter()))
    rm = rig.add(RM.mount())                              # hangs from the chest's top plate, behind the converter
    rig.fasten("relay_mount_fix", torso, rm)
    rig.fasten("contactor_mount", rm, rig.add(RM.contactor()))
    for side in ("left", "right"):
        arm(rig, torso, side)
    neck_and_head(rig, torso)
    pclips(rig)
    streamlined_bolts.drill(rig, MOTOR, LEN, ARM_TILT, RING)
    found = streamlined_bolts.housing(rig, MOTOR, LEN, ARM_TILT, RING)
    streamlined_bolts.attach(rig, attachments())
    assert all(a == b for a, b in found.values()), f"housing screws without metal round them: {found}"
    return rig


def _both(**v):
    """Same pose on both sides; roll and yaw mirror."""
    return {f"{j}_{side}": (-a if side == "right" and j.endswith(("roll", "yaw")) else a)
            for side in ("left", "right") for j, a in v.items()}


POSES = {
    "squat": _both(hip_pitch=-85, knee=125, ankle_pitch=-40, shoulder_pitch=-60, elbow=-40),
    "stride": {"hip_pitch_left": -50, "knee_left": 60, "ankle_pitch_left": -10, "hip_pitch_right": 25, "knee_right": 20,
               "ankle_pitch_right": -30, "shoulder_pitch_left": 30, "shoulder_pitch_right": -30,
               "elbow_left": -60, "elbow_right": -60},
    "splay": _both(hip_roll=35, hip_yaw=40, ankle_roll=-20, shoulder_roll=35),    # arms go out with the legs
    "legs_in": {"hip_roll_left": -20, "hip_pitch_left": -25, "ankle_roll_left": 18, "hip_pitch_right": 10},
    "knee_up": {"hip_pitch_left": -110, "knee_left": 130, "ankle_pitch_left": 40},
    "ankle_corners": {"ankle_pitch_left": -40, "ankle_roll_left": 20, "ankle_pitch_right": 40, "ankle_roll_right": 20},
    "ankle_corners_b": {"ankle_pitch_left": 40, "ankle_roll_left": 20, "ankle_pitch_right": -40, "ankle_roll_right": 20},
    "t_pose": _both(shoulder_roll=77),
    "arms_raised": _both(shoulder_pitch=-175),
    "carry": _both(elbow=-90),
    "elbows_full": _both(elbow=-120, shoulder_yaw=30),
    "home": _both(elbow=-30),                              # bent elbows keep the hands clear of the thighs at any leg swing
    "legs_wide": _both(elbow=-30, hip_roll=45),
    "knee_full": _both(hip_pitch=-110, knee=150, shoulder_roll=30),
    "lean_forward": {"waist_pitch": 40} | _both(shoulder_pitch=-40),
    "lean_back": {"waist_pitch": -30},
    "lean_side": {"waist_roll": 30} | _both(shoulder_roll=30),
    "lean_corner": {"waist_pitch": 40, "waist_roll": 30} | _both(shoulder_roll=30),
    "lean_corner_b": {"waist_pitch": -20, "waist_roll": -25, "waist_yaw": 60} | _both(shoulder_roll=30),   # back + side: see WAIST_BACK
    "waist_full": {"waist_yaw": 150} | _both(elbow=-30),
    "wrists": _both(elbow=-90, wrist_pitch=90),
    "wrists_b": _both(elbow=-90, wrist_pitch=-90, wrist_yaw=90),
    "wrists_c": _both(elbow=-60, wrist_pitch=40, wrist_yaw=-90, wrist_roll=90),
    "waist_turn": {"waist_yaw": 60, "neck_yaw": 60, "neck_pitch": 25},
}


@model
def humanoid_streamlined():
    rig = build()
    labels = [p.label for p in rig.parts]
    loose = {p.label: len(p.solids()) for p in rig.parts if len(p.solids()) != 1 and p.label != "head"}
    print("parts that are not one piece:", loose or "none")
    assert len(labels) == len(set(labels)), "part labels must be unique"
    assembly = bd.Compound(children=rig.parts, label="daedalus_humanoid_streamlined")
    bb = assembly.bounding_box()
    assert abs(bb.min.Z) < 0.05, f"soles must sit on z = 0, got {bb.min.Z}"
    free(assembly)
    for name, ratios in rig.couplings:
        gear_pair(assembly, name, **ratios)
    mechanism_state(assembly, "standing")
    for name, q in POSES.items():
        mechanism_state(assembly, name, **with_linkage(q))
    return assembly


# ---- Mass and draft spec --------------------------------------------------------------------------
def motor_of(label):
    base = label[len("actuator_"):]
    return MOTOR.get(base) or MOTOR.get(base.rsplit("_", 1)[0])


def part_entry(p):
    lab, side = p.label, H._side(p.label)
    e = {"label": lab, "name": lab.replace("_", " ").capitalize(), "layer": "structure", "side": side}
    cc = p.volume / 1000.0
    if lab.startswith("actuator_"):
        e.update(layer="actuators", cad_fidelity="proxy", drives=lab[len("actuator_"):])
        if motor_of(lab):
            e["actuator"] = motor_of(lab)
            return e, CATALOG[motor_of(lab)]["mass_kg"], "actuators"
        e["mass_kg"] = FINGER_SERVO_KG
        e["name"] = e["name"].replace("Actuator", "Feetech STS3032")
        return e, e["mass_kg"], "actuators"
    if lab in ELEC:
        e.update(layer="electronics", cad_fidelity="proxy", mass_kg=ELEC[lab][1])
        return e, ELEC[lab][1], "electronics"
    if lab in BOUGHT:
        name, kg = BOUGHT[lab]
        e.update(layer="electronics", cad_fidelity="proxy", mass_kg=kg, name=name)
        return e, kg, "electronics"
    if lab == "converter_rail":
        kg = cc * STEEL_G_CM3 / 1000
        e.update(mass_kg=round(kg, 4), name="Converter rail (steel DIN rail)")
        return e, kg, "steel"
    if lab.startswith("cover_"):
        kg = cc * COVER_G_CM3 / 1000
        e.update(layer="skin", mass_kg=round(kg, 4), name=e["name"] + " (PA12, printed solid, 2 mm)")
        e["printed"] = {"material": "PA12", "grams": round(kg * 1000), "hours": round(kg * 1000 / H.PRINT_G_PER_H, 1)}
        return e, kg, "covers"
    if lab.startswith("pclip_"):
        kg = cc * NYLON_G_CM3 / 1000
        e.update(layer="electronics", mass_kg=round(kg, 5), name=f"P-clip, nylon, {lab[6:].rsplit('_', 1)[0].replace('_', ' ')}")
        return e, kg, "cable clips"
    if lab.startswith(("battery_strap", "board_spacers")):
        kg = cc * NYLON_G_CM3 / 1000
        e.update(layer="electronics", mass_kg=round(kg, 4),
                 name="Battery strap (20 mm hook-and-loop webbing)" if lab.startswith("battery") else "Board spacers (8 x nylon, 6 x 3 mm)")
        return e, kg, "straps and spacers"
    if lab.startswith(("link_", "foot_")) or lab == "head":
        e["layer"] = "links"
    if lab.startswith(("palm_", "finger_")):
        e["layer"] = "gripper"
    if lab.startswith(PRINTED):
        kg = cc * PRINT_G_CM3 / 1000
        e["printed"] = {"material": "PA12-CF", "grams": round(kg * 1000), "hours": round(kg * 1000 / H.PRINT_G_PER_H, 1)}
        return e, kg, "printed"
    if lab.startswith("bearing_"):
        k = BEARING[lab[8:].rsplit("_", 1)[0]]
        e.update(mass_kg=BEARING_MM[k][3], name=f"{e['name']} ({k}-2RS)")
        return e, BEARING_MM[k][3], "bearings"
    if lab.startswith("wrist_belt"):
        e["mass_kg"] = 0.003
        return e, 0.003, "electronics"
    if lab.startswith(("pin_", "clip_", "bushing_")):
        steel = not lab.startswith("bushing_")
        kg = cc * (STEEL_G_CM3 if steel else BUSH_G_CM3) / 1000
        e.update(mass_kg=round(kg, 4), name=e["name"] + (" (hardened steel)" if steel else " (plain bushing)"))
        return e, kg, "pins and bushings"
    if lab.startswith(CARBON):
        kg = cc * CF_G_CM3 / 1000
        e.update(mass_kg=round(kg, 4), name=e["name"] + " (carbon fibre)")
        return e, kg, "carbon fibre"
    kg = cc * AL_G_CM3 / 1000
    e["mass_kg"] = round(kg, 4)
    if lab.startswith(("link_thigh", "link_shank", "foot_", "hip_", "knee_", "pelvis", "waist_", "ankle_")):
        e["name"] += " (aluminium 7075-T6)"            # sized by stress at twice body weight; the rest may be 6061-T6
    return e, kg, "aluminium"


BOUGHT = {"converter_12v": ("Relay coil supply (Mean Well DDR-15L-12)", 0.068), "contactor": ("Motor relay (TE Kilovac LEV100A4ANG)", 0.19),
          "power_board": ("Power board (custom: main fuse, pre-charge and its sequencer, 7 fused feeds (two to the leg board), brake switch, 12 V and 6 V converters, computer converter)", PB_KG),
          "leg_board": ("Leg power board (custom: 2 inputs, 11 MINI 58 V fused feeds, TVS)", LB_KG),
          "brake_resistor": ("Brake resistor, 1.0 ohm 100 W aluminium-housed (Arcol HS100 1R J), on an aluminium plate under a printed guard", BR_KG)}


def allowance(rig):
    """Factor on every other part for what is not drawn: 10 % for fasteners, bearings and wiring. The bearings, pins and bushings that
    are drawn come out of that 10 %, so that they are not counted twice; they weigh what they weigh."""
    kg = {p.label: part_entry(p) for p in rig.parts}
    drawn = sum(v[1] for v in kg.values() if v[2] in DRAWN)
    rest = sum(v[1] for v in kg.values()) - drawn
    return 1 + H.MISC_FRACTION - drawn / rest


DRAWN = ("bearings", "pins and bushings", "cable clips")        # the P-clips come out of the 10 % for wiring


def covers_kg(label):
    if label == "torso_back":                              # the chest cover's allowance sits on the torso
        return 0.0
    return COVERS.get(label) or COVERS.get(label.rsplit("_", 1)[0], 0.0)


def sizing_overrides(rig):
    """engine/sizing --overrides: each part's mass with its share of the fasteners and covers, its CAD centre of mass,
    and the soles. (Left to itself the engine puts all unmodelled mass on the printed parts, i.e. mostly the hands.)"""
    parts, k = {}, allowance(rig)
    for p in rig.parts:
        c = p.center(bd.CenterOf.MASS)
        _, kg, kind = part_entry(p)
        kg = kg * (1 if kind in DRAWN else k) + covers_kg(p.label)
        parts[p.label] = {"mass_kg": round(kg, 4), "com_mm": [round(c.X, 1), round(c.Y, 1), round(c.Z, 1)]}
    # Payload: PAYLOAD_KG in each hand, held at the middle finger. The engine's own rule would hang requirements.payload_kg
    # on every finger chain (five times per hand), so it is switched off and the load is added to the palm.
    for side in ("left", "right"):
        palm, at = parts[f"palm_{side}"], parts[f"finger_middle_middle_{side}"]["com_mm"]
        m = palm["mass_kg"]
        palm["com_mm"] = [round((m * a + PAYLOAD_KG * b) / (m + PAYLOAD_KG), 1) for a, b in zip(palm["com_mm"], at)]
        palm["mass_kg"] = round(m + PAYLOAD_KG, 4)
    sole = {"size_mm": [FOOT_X1 - FOOT_X0, FOOT_W], "offset_mm": [(FOOT_X0 + FOOT_X1) / 2, 0]}
    return {"_source": "written by cad/templates/streamlined.py --spec; palms include the payload", "payload_kg": 0, "parts": parts,
            "reductions": {f"{j}_{side}": {"ratio": round(k, 4), "efficiency": 0.95} for j, k in WRIST_BELT.items() for side in ("left", "right")},
            "feet": {"foot_left": sole, "foot_right": sole}}


def spec(rig):
    parts, by, m, com = [], {}, 0.0, [0.0, 0.0, 0.0]
    for p in rig.parts:
        e, kg, kind = part_entry(p)
        parts.append(e)
        by[kind] = by.get(kind, 0.0) + kg
        m += kg
        c = p.center(bd.CenterOf.MASS)
        com = [com[0] + kg * c.X, com[1] + kg * c.Y, com[2] + kg * c.Z]
    com = [round(v / m, 1) for v in com]
    covers = sum(covers_kg(p.label) for p in rig.parts)
    drawn = sum(by.get(k, 0.0) for k in DRAWN)
    total = (m - drawn) * (1 + H.MISC_FRACTION) + covers
    joints = []
    for j in rig.joints:
        j = {k: v for k, v in j.items() if not k.startswith("_")}
        if j["name"].startswith(("ankle_a_", "ankle_b_", "ankle_rod_", "waist_a", "waist_b", "waist_rod_"))\
                 and j["type"] == "revolute":
            j = {k: v for k, v in j.items() if k not in ("limits_deg", "actuator")} | {"type": "fixed"}  # closed loop: see transmissions
        j["origin_mm"] = [round(v, 2) + 0.0 for v in j["origin_mm"]]
        j["axis"] = [round(v, 5) + 0.0 for v in j["axis"]]
        joints.append(j)
    trans = [{
        "name": f"ankle_{side}", "type": "rsu_ankle",
        "joints": {"roll": f"ankle_roll_{side}", "pitch": f"ankle_pitch_{side}"},
        "origin_mm": [0.0, round(sg * Y_LEG, 3), Z_U0],
        "frame": "shank frame at the built pose (robot axes), origin at the universal joint U0",
        "legs": [{**lg, "actuator_part": f"actuator_ankle_{lg['name']}_{side}", "actuator": MOTOR[f"ankle_{lg['name']}"],
                  "motor_joint": f"ankle_{lg['name']}_{side}"} for lg in rsu_legs(side)],
        "source": "cad/templates/streamlined.py; kinematics engine/ankle/rsu.py; after arXiv:2509.16469",
    } for side, sg in (("left", 1), ("right", -1))]
    trans.append({
        "name": "waist", "type": "rsu_ankle", "joints": {"roll": "waist_roll", "pitch": "waist_pitch"},
        "origin_mm": [0.0, 0.0, Z_UW],
        "frame": "torso frame at the built pose turned 180 deg about z, origin at the waist's universal joint",
        "legs": [{**lg, "actuator_part": f"actuator_waist_{lg['name']}", "actuator": MOTOR[f"waist_{lg['name']}"],
                  "motor_joint": f"waist_{lg['name']}"} for lg in waist_legs()],
        "source": "cad/templates/streamlined.py; kinematics engine/ankle/rsu.py"})
    return {
        "spec_version": "0.2", "id": "humanoid_streamlined", "name": "Daedalus streamlined humanoid",
        "morphology": "humanoid",
        "summary": "A slim 1.32 m, 46 kg humanoid with 31 body joints. A design checked in simulation, not built yet.",
        "description": (__doc__.split("\n\n")[1].replace("\n", " ") + f" Built arms lean {ARM_TILT:g} deg out; shoulder_roll is "
                        "measured from there. The ankle cranks and rods are recorded as fixed joints (a closed loop is not a tree)."),
        "requirements": {"task": "Stand, walk, squat and pick up light objects with two five-finger hands", "payload_kg": PAYLOAD_KG,
                         "height_mm": round(HEAD_TOP), "mass_budget_kg": 38, "torque_margin_target": 1.5},
        "parts": parts, "joints": joints, "transmissions": trans,
        "assets": {"cad_module": "cad/templates/streamlined.py", "glb": "portal/public/models/humanoid_streamlined.glb"},
        "estimates": {"total_mass_kg": round(total, 1), "actuator_mass_kg": round(by["actuators"], 2),
                      "notes": f"Modelled parts {m:.2f} kg (" + ", ".join(f"{k} {v:.2f}" for k, v in by.items()) +
                               f"), +{H.MISC_FRACTION:.0%} fasteners, bearings and wiring (the drawn bearings, pins and bushings are part of that), " +
                               (f"+{covers:g} kg allowance for covers" if covers else "covers drawn (shins only)") + f". CoM {com} mm."},
    }


if __name__ == "__main__":
    if "--spec" in sys.argv:
        rig = build()
        data = spec(rig)
        out = REPO / "spec" / "examples" / "humanoid_streamlined.robot.json"
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps(data, indent=2) + "\n")
        over = REPO / "engine" / "sizing" / "examples" / "humanoid_streamlined.overrides.json"
        over.write_text(json.dumps(sizing_overrides(rig), indent=1) + "\n")
        print(f"wrote {out.relative_to(REPO)}: {len(data['parts'])} parts, {len(data['joints'])} joints")
        print(data["estimates"])
    else:
        humanoid_streamlined()
