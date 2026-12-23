"""Finished look of the streamlined humanoid: the robot as it will be built, in the colours of its materials. For the website's
pictures and its "Finished look" view.

Until 23 Dec 2026 this drew styled covers over the whole robot. The robot no longer carries them: the owner left the covers above
the knee off on 22 Dec 2026, and the only covers are the printed shin covers, which the skeleton draws itself (cover_shank_*). So
this is the skeleton's own geometry, coloured by material: machined aluminium bare, carbon fibre and printed PA12-CF dark, the
motors black, the shin covers light grey. Nothing is added or hidden.

    cad run cad/templates/streamlined_concept.py --portal        # also writes the website's list of joints and poses
    cad model export <id> portal/public/models/humanoid_streamlined_finished.glb
"""
import json
import sys
from pathlib import Path

import build123d as bd
from cad import model
from cad.build123d import free, gear_pair, mechanism_state

sys.path.insert(0, str(Path(__file__).resolve().parent))
import streamlined as S  # noqa: E402

ALUMINIUM, DARK, BLACK, COVER, STEEL = "#C3C9CF", "#2A2D31", "#17191C", "#D9DDE2", "#B9BEC4"


def colour(label):
    """The colour of the material a part is made of, as streamlined.part_entry sorts them."""
    if label.startswith("actuator_") or label in S.ELEC or label in S.BOUGHT or label.startswith(("battery_strap", "power_board")):
        return BLACK
    if label.startswith("cover_"):
        return COVER
    if label.startswith(("pin_", "clip_", "bearing_", "converter_rail")):
        return STEEL
    if label.startswith(S.PRINTED + S.CARBON) or label.startswith(("bushing_", "board_spacers", "wrist_belt")):
        return DARK
    return ALUMINIUM


def build():
    rig = S.build()
    for p in rig.parts:
        p.color = colour(p.label)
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


INSIDE = ()                                               # nothing is hidden: there are no covers to replace parts


def write_portal(path):
    """What the website needs beside the GLB: every joint (rods included) and the poses. No covers are added and no part is hidden."""
    rig = build()
    joints = [{"name": j["name"], "type": j["type"], "parent": j["parent"], "child": j["child"],
               "axis": [round(v, 6) for v in j["axis"]], "origin_mm": [round(v, 3) for v in j["origin_mm"]]} for j in rig.joints]
    poses = [{"id": n, "name": name, "q": {k: v for k, v in S.with_linkage(q).items() if abs(v) > 1e-6}} for n, (name, q) in GALLERY.items()]
    out = {"robot": "humanoid_streamlined", "glb": "models/humanoid_streamlined_finished.glb", "hidden": list(INSIDE),
           "covers": [], "joints": joints, "poses": poses}
    Path(path).write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    if "--portal" in sys.argv:
        write_portal(S.REPO / "portal/src/data/humanoid_streamlined_finished.json")
    humanoid_streamlined_concept()
