"""Concept look for the streamlined humanoid: the phase 1 skeleton under styled covers. For pictures only.

The covers are solid shapes fastened to the links they belong to, sized to hide the real motors. They are not checked
for clearance, wall thickness, airflow or fixings (phase 4 of docs/plans/STREAMLINED_HUMANOID_PLAN.md).

    cad run cad/templates/streamlined_concept.py --portal        # also writes the website's list of covers, joints and poses
    cad model export <id> portal/public/models/humanoid_streamlined_finished.glb

Draw it with the skeleton's torso and placeholder head hidden (`--display '{"hidden": ["torso", "head"]}'`): the chest
and helmet covers replace them.
"""
import json
import sys
from pathlib import Path

import build123d as bd
from cad import model
from cad.build123d import free, gear_pair, mechanism_state

sys.path.insert(0, str(Path(__file__).resolve().parent))
import streamlined as S  # noqa: E402

SILVER, BLACK, TEAL = "#C3C9CF", "#17191C", "#2FD3E6"


def loft(sections, y0=0.0):
    """Smooth body through (z, x centre, x size, y size) rounded sections."""
    faces = [bd.Pos(x, y0, z) * bd.Ellipse(a / 2, b / 2) if a * b < 0 else
             bd.Pos(x, y0, z) * bd.RectangleRounded(a, b, 0.42 * min(a, b)) for z, x, a, b in sections]
    return bd.loft(faces)


def band(body, z0, z1, k=1.012, y0=0.0):
    """A thin accent band standing just proud of a cover."""
    b = body & bd.Pos(0, y0, (z0 + z1) / 2) * bd.Box(600, 600, z1 - z0)
    return bd.Pos(0, y0, 0) * bd.scale(bd.Pos(0, -y0, 0) * b, by=(k, k, 1))


def ell(x, y, z, a, b, c):
    return bd.Pos(x, y, z) * bd.scale(bd.Sphere(1), by=(a, b, c))


def build():
    rig = S.build()
    by = {p.label: p for p in rig.parts}
    for p in rig.parts:                                    # whatever shows through is dark
        p.color = BLACK

    def cover(name, parent, shape, color=SILVER):
        c = rig.add(S._tag(shape, f"cover_{name}", color))
        rig.fasten(f"cover_{name}_fix", by[parent], c)

    zh, zk = S.Z_HIP, S.Z_KNEE
    for side, s in (("left", 1), ("right", -1)):
        y = s * S.Y_LEG
        hip = S._cyl(59, 112, (0, y, zh), "x")
        hip = bd.fillet(hip.edges().filter_by(bd.GeomType.CIRCLE), 24)
        cover(f"hip_{side}", f"hip_pitch_bracket_{side}", hip, BLACK)
        thigh = loft([(618, -3, 136, 108), (560, -2, 136, 116), (480, 4, 122, 110), (410, 8, 132, 98), (368, 22, 106, 90)], y)
        cover(f"thigh_{side}", f"link_thigh_{side}", thigh)
        cover(f"thigh_band_{side}", f"link_thigh_{side}", band(thigh, 497, 501, y0=y), TEAL)
        knee = S._cyl(45, 92, (0, y, zk), "y")
        cover(f"knee_{side}", f"link_shank_{side}", bd.fillet(knee.edges().filter_by(bd.GeomType.CIRCLE), 5), BLACK)
        shin = loft([(312, 17, 148, 112), (262, 9, 166, 122), (200, 9, 168, 124), (130, 10, 162, 120), (78, 13, 150, 106)], y)
        cover(f"shin_{side}", f"link_shank_{side}", shin)
        shoe = loft([(0, 22, 218, 112), (14, 22, 232, 122), (26, 20, 224, 118), (44, 2, 160, 104), (58, -10, 110, 92)], y)
        cover(f"shoe_{side}", f"foot_{side}", shoe, BLACK)

        # Arm covers: drawn hanging, then leaned out with the arm.
        ya, z = s * S.Y_ARM, S.Z_SHOULDER
        lean = bd.Pos(0, ya, z) * bd.Rot(s * S.ARM_TILT, 0, 0) * bd.Pos(0, -ya, -z)
        cover(f"shoulder_{side}", f"shoulder_bracket_{side}", ell(0, ya, z, 58, 50, 54))
        up = lean * loft([(z + 8, 0, 94, 70), (z - 40, 0, 98, 84), (z - 110, 0, 76, 72), (z - 165, 0, 62, 64)], ya)
        cover(f"upper_{side}", f"link_upper_{side}", up)
        ze = z - S.L_UPPER
        el = S._cyl(33, 80, (0, ya, ze), "y")
        cover(f"elbow_{side}", f"elbow_bracket_{side}", lean * bd.fillet(el.edges().filter_by(bd.GeomType.CIRCLE), 8), BLACK)
        fo = lean * loft([(ze - 14, 0, 62, 90), (ze - 50, 0, 72, 97), (ze - 92, 0, 64, 96), (ze - 114, 0, 52, 92)], ya)
        cover(f"forearm_{side}", f"link_forearm_{side}", fo)

    pel = loft([(606, 0, 70, 70), (640, 0, 122, 112), (700, 0, 142, 126), (756, 0, 104, 110)])
    cover("pelvis", "pelvis", pel)
    cover("waist", "pelvis", S._cyl(45, S.LEN("waist_yaw"), (0, 0, S.Z_WAIST + S.LEN("waist_yaw") / 2), "z"), BLACK)
    z0 = S.Z_TORSO0
    cover("gaiter", "waist_bracket", loft([(S.Z_YAW - 2, 0, 88, 88), (S.Z_YAW + 14, 0, 104, 116), (z0 + 4, 0, 138, 170)]), BLACK)
    chest = loft([(z0 - 2, 0, 156, 190), (z0 + 55, 0, 172, 202), (z0 + 150, 4, 186, 218), (z0 + 222, 4, 172, 212), (S.Z_TORSO1 + 4, -2, 120, 158)])
    # Name engraved 1.2 mm deep across the upper chest, with a dark floor.
    name = bd.Plane((0, 0, z0 + 172), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * bd.Text(
        "DAEDALUS", font_size=24, font="Futura", font_style=bd.FontStyle.BOLD, align=(bd.Align.CENTER, bd.Align.CENTER))
    letters = bd.extrude(name, amount=200)
    cut, floor = bd.Pos(-1.2, 0, 0) * chest, bd.Pos(-2.0, 0, 0) * chest
    cover("chest", "torso", chest - (letters - floor))
    cover("chest_name", "torso", (letters & cut) - floor, BLACK)
    cover("chest_band", "torso", band(chest, z0 + 116, z0 + 120), TEAL)
    cover("collar", "torso", loft([(S.Z_TORSO1, -4, 112, 130), (S.Z_TORSO1 + 14, -4, 88, 92), (S.Z_TORSO1 + 52, -6, 58, 60)]), BLACK)

    # Head: open visor with a light ring.
    zc = 1243.0
    skull = ell(0, 0, zc, 92, 66, 77) - ell(0, 0, zc, 85, 59, 70)

    def hole(a, b, x0, x1):
        return bd.extrude(bd.Plane.YZ.offset(x0) * bd.Pos(0, zc - 18) * bd.Ellipse(a, b), amount=x1 - x0)

    cover("skull", "head", skull - hole(41, 44, 0, 120), BLACK)
    ring = (ell(0, 0, zc, 93.5, 67.5, 78.5) - ell(0, 0, zc, 84, 58, 69)) & (hole(44.5, 47.5, 0, 120) - hole(40, 43, 0, 120))
    cover("light_ring", "head", ring, TEAL)
    return rig


_ARMS_DOWN = {"elbow_left": -20, "elbow_right": -20}
# Every pose the website offers: id -> (name, joint angles in degrees). Looks only: balance is not checked here.
GALLERY = {
    "standing": ("Standing", {}),
    "lean": ("Lean and reach", {"waist_pitch": 20, "waist_roll": -14, "waist_yaw": 20, "shoulder_pitch_left": -75, "elbow_left": -35,
             "wrist_pitch_left": -45, "shoulder_roll_right": -35, "elbow_right": -50, "wrist_pitch_right": 40, "hip_roll_left": 6,
             "hip_roll_right": -6, "ankle_roll_left": -6, "ankle_roll_right": 6}),
    "run": ("Running stride", {"hip_pitch_left": -55, "hip_roll_left": 4, "knee_left": 75, "ankle_pitch_left": -10,
            "hip_pitch_right": 22, "hip_roll_right": -4, "knee_right": 35, "ankle_pitch_right": 12,
            "shoulder_pitch_left": 35, "shoulder_pitch_right": -40, "elbow_left": -80, "elbow_right": -80,
            "shoulder_roll_left": 6, "shoulder_roll_right": -6}),
    "squat": ("Squat", S.POSES["squat"]),
    "knee_up": ("Knee up", S.POSES["knee_up"]),
    "t_pose": ("T-pose", S.POSES["t_pose"]),
    "wave": ("Wave", {"shoulder_pitch_right": -150, "shoulder_roll_right": -15, "elbow_right": -45, "elbow_left": -20,
             "hip_roll_left": 3, "hip_roll_right": -3, "neck_yaw": -15}),
    "arms_raised": ("Arms raised", S.POSES["arms_raised"]),
    "carry": ("Carry", S.POSES["carry"]),
    "bow": ("Bow", S.POSES["lean_forward"]),
    "lean_back": ("Lean back", S.POSES["lean_back"] | _ARMS_DOWN),
    "lean_side": ("Lean sideways", S.POSES["lean_side"]),
    "twist": ("Waist turn", S.POSES["waist_turn"] | _ARMS_DOWN),
    "legs_wide": ("Legs wide", S.POSES["legs_wide"]),
    "stride": ("Long step", S.POSES["stride"]),
    "wrists": ("Wrists bent", S.POSES["wrists"]),
}
POSES = {n: q for n, (_, q) in GALLERY.items() if q}


@model
def humanoid_streamlined_concept():
    rig = build()
    a = bd.Compound(children=rig.parts, label="daedalus_humanoid_streamlined_concept")
    free(a)
    for name, ratios in rig.couplings:
        gear_pair(a, name, **ratios)
    mechanism_state(a, "standing")
    for name, q in POSES.items():
        mechanism_state(a, name, **S.with_linkage(q))
    return a


INSIDE = ("torso", "torso_back", "electronics_tray", "horn_neck_pitch", "head", *S.ELEC,
          "converter_bracket", "converter_rail", "converter_12v", "relay_mount", "contactor",                          # replaced by covers, or wholly inside them
          "board_spacers", "battery_strap_rear", "battery_strap_front", "cover_shank_left", "cover_shank_right")      # the drawn shin covers sit under the concept's


def write_portal(path):
    """What the website needs beside the GLB: the covers, which parts they replace, every joint (rods included) and the poses."""
    rig = build()
    joints = [{"name": j["name"], "type": j["type"], "parent": j["parent"], "child": j["child"],
               "axis": [round(v, 6) for v in j["axis"]], "origin_mm": [round(v, 3) for v in j["origin_mm"]]} for j in rig.joints]
    poses = [{"id": n, "name": name, "q": {k: v for k, v in S.with_linkage(q).items() if abs(v) > 1e-6}} for n, (name, q) in GALLERY.items()]
    out = {"robot": "humanoid_streamlined", "glb": "models/humanoid_streamlined_finished.glb", "hidden": list(INSIDE),
           "covers": [p.label for p in rig.parts if p.label.startswith("cover_")], "joints": joints, "poses": poses}
    Path(path).write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    if "--portal" in sys.argv:
        write_portal(S.REPO / "portal/src/data/humanoid_streamlined_finished.json")
    humanoid_streamlined_concept()
