# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""What restores the streamlined humanoid's knee margin (handoff/streamlined/HANDOFF.md: knee 1.50x of a 1.5x target).

    uv run tools/streamlined_checks/knee_margin.py

Runs engine/sizing on the realistic pose set (the knee's required torque comes from it; no sweep), once as it is and once
per option, each a change to the committed sizing overrides or poses. Nothing is written. Prints a Markdown table: the knee's
worst torque, its margin on rated torque (X10-200, 60 N.m), and the case that sets it.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine" / "sizing"))
import sizing  # noqa: E402

SPEC = json.loads((ROOT / "spec/examples/humanoid_streamlined.robot.json").read_text())
CAT = sizing.load_catalog(ROOT / "actuators/catalog.json")
OV = json.loads((ROOT / "engine/sizing/examples/humanoid_streamlined.overrides.json").read_text())
PS = json.loads((ROOT / "engine/sizing/poses/humanoid_streamlined.realistic.json").read_text())
# cad/templates/streamlined.py COVERS as it was on 21 Dec (cover allowance per part, kg), when this comparison was made. Since
# 22 Dec only link_shank's is left, so with today's overrides the "as it is" row is the covers-off case and the cover options
# subtract allowances that are already gone: read the table in CAD_OPEN_ITEMS.md for the 21 Dec numbers.
COVERS = {"torso": 0.60, "pelvis": 0.10, "head": 0.06, "link_thigh": 0.25, "link_shank": 0.25, "link_upper": 0.07, "link_forearm": 0.05}
RATED = 60.0


def knee(ov=OV, poses=None):
    model = sizing.build_model(SPEC, CAT, ov, "world", "auto")
    opts = sizing.Options(basis="rated", sweep=False, steps=7, stances=None, verified_only=False, balance=True, max_poses=0,
                          overrides=ov, required_from="auto", cop_excursion=PS["cop_excursion"])
    rep = sizing.size(model, CAT, [], None, opts, None, poses or PS["poses"], {})
    j = {r["joint"]: r for r in rep["joints"]}
    worst = max(("knee_left", "knee_right"), key=lambda n: j[n]["required_torque_nm"])
    lowest = min((r["margin"], r["joint"]) for r in rep["joints"] if r.get("margin"))
    return j[worst]["required_torque_nm"], j[worst]["realistic"]["pose"], rep["mass"]["used_kg"], lowest


def parts(*edits):
    ov = copy.deepcopy(OV)
    for e in edits:
        e(ov["parts"])
    return ov


def both(name):
    return [f"{name}_left", f"{name}_right"]


def less(names, kg=None, frac=None):
    def f(p):
        for n in names:
            p[n]["mass_kg"] = p[n]["mass_kg"] * (1 - frac) if frac else p[n]["mass_kg"] - kg
    return f


def covers(frac, above_knee=True):
    def f(p):
        for b, kg in COVERS.items():
            if (b == "link_shank") == above_knee:
                continue
            for n in ([b] if b in p else both(b)):
                p[n]["mass_kg"] -= kg * frac
    return f


def squat(**q):
    poses = copy.deepcopy(PS["poses"])
    for p in poses:
        if p["name"] == "squat_knee90":
            p["q_deg"].update(q)
    return poses


LEAN = squat(hip_pitch_left=-55, hip_pitch_right=-55)
OPTIONS = [
    ("as it is", OV, None),
    # Mass below the knee: the knee's worst cases are stance cases, where it carries what is above it.
    ("shin covers left off (-0.5 kg, below the knee)", parts(covers(1.0, above_knee=False)), None),
    ("shin 0.5 kg heavier each side (a stronger shin)", parts(less(both("link_shank"), kg=-0.5)), None),
    # Mass above the knee.
    ("thigh link 20 % lighter (-0.22 kg)", parts(less(both("link_thigh"), frac=0.2)), None),
    ("hip roll and hip pitch brackets 20 % lighter (-0.40 kg)", parts(less(both("hip_roll_bracket") + both("hip_pitch_bracket"), frac=0.2)), None),
    ("elbow brackets and upper arm links 20 % lighter (-0.33 kg)", parts(less(both("elbow_bracket") + both("link_upper"), frac=0.2)), None),
    ("battery 0.5 kg lighter", parts(less(["battery"], kg=0.5)), None),
    ("cover allowance above the knee halved (-0.75 kg)", parts(covers(0.5)), None),
    ("cover allowance above the knee left off (-1.5 kg)", parts(covers(1.0)), None),
    ("0.5 kg more in the torso (the assembly changes, 46.5 -> 47 kg)", parts(less(["torso"], kg=-0.5)), None),
    ("1 kg more in the torso", parts(less(["torso"], kg=-1.0)), None),
    # Requirement and pose changes (no CAD).
    ("no 1 kg payload per hand in any pose", parts(less(both("palm"), kg=1.0)), None),
    ("deep squat leaning 5 deg further forward (hip pitch -55)", OV, LEAN),
    ("deep squat left out of the pose set", OV, [p for p in PS["poses"] if p["name"] != "squat_knee90"]),
    # Combinations.
    ("lean -55 + cover allowance above the knee halved", parts(covers(0.5)), LEAN),
    ("lean -55 + covers above the knee halved + battery -0.5 kg", parts(covers(0.5), less(["battery"], kg=0.5)), LEAN),
    ("covers above the knee halved + battery -0.5 kg", parts(covers(0.5), less(["battery"], kg=0.5)), None),
    ("lean -55 + covers above the knee left off + battery -0.5 kg", parts(covers(1.0), less(["battery"], kg=0.5)), LEAN),
]


def main():
    print("| Option | Mass used, kg | Knee worst, N.m | Knee margin | Set by | Lowest joint |")
    print("|---|---|---|---|---|---|")
    for name, ov, poses in OPTIONS:
        t, pose, kg, (m, j) = knee(ov, poses)
        print(f"| {name} | {kg:.2f} | {t:.2f} | {RATED / t:.3f} | {pose} | {j} {m:.3f} |")


if __name__ == "__main__":
    main()
