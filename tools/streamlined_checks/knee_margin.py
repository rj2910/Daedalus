# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""What moves the streamlined humanoid's knee margin (1.50x of a 1.5x target on 21 Dec; 1.562x on main 6bc34b4, 22 Dec).

    uv run tools/streamlined_checks/knee_margin.py

Runs engine/sizing on the realistic pose set (the knee's required torque comes from it; no sweep), once as it is and once
per option, each a change to the committed sizing overrides or poses. Nothing is written. Prints a Markdown table: the knee's
worst torque, its margin on rated torque (X10-200, 60 N.m), and the case that sets it.
"""

from __future__ import annotations

import ast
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


def _covers():
    """COVERS (cover allowance per part, kg) as cad/templates/streamlined.py has it now, read without building the CAD."""
    for node in ast.parse((ROOT / "cad/templates/streamlined.py").read_text()).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "COVERS" for t in node.targets):
            return ast.literal_eval(node.value)
    raise SystemExit("cad/templates/streamlined.py has no COVERS")


# The allowances the committed overrides still carry. An option that would take off an allowance that is already 0 is not
# run, so no row subtracts mass a part no longer has (the 21 Dec numbers, with every cover counted, are in CAD_OPEN_ITEMS.md).
COVERS = _covers()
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
    """The overrides with these edits made, or None if a covers() edit has nothing left to take off."""
    if any(getattr(e, "kg", None) == 0 for e in edits):
        return None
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
    picked = {b: kg for b, kg in COVERS.items() if (b == "link_shank") != above_knee and kg}

    def f(p):
        for b, kg in picked.items():
            for n in ([b] if b in p else both(b)):
                p[n]["mass_kg"] -= kg * frac
    f.kg = sum(kg * frac * (1 if b in OV["parts"] else 2) for b, kg in picked.items())   # what it takes off, both sides
    return f


def kg_off(frac, above_knee=True):
    kg = covers(frac, above_knee).kg
    return f"-{kg:.2f} kg" if kg else "none left"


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
    (f"shin covers left off ({kg_off(1.0, False)}, below the knee)", parts(covers(1.0, above_knee=False)), None),
    ("shin 0.5 kg heavier each side (a stronger shin)", parts(less(both("link_shank"), kg=-0.5)), None),
    # Mass above the knee.
    ("thigh link 20 % lighter (-0.22 kg)", parts(less(both("link_thigh"), frac=0.2)), None),
    ("hip roll and hip pitch brackets 20 % lighter (-0.40 kg)", parts(less(both("hip_roll_bracket") + both("hip_pitch_bracket"), frac=0.2)), None),
    ("elbow brackets and upper arm links 20 % lighter (-0.33 kg)", parts(less(both("elbow_bracket") + both("link_upper"), frac=0.2)), None),
    ("battery 0.5 kg lighter", parts(less(["battery"], kg=0.5)), None),
    (f"cover allowance above the knee halved ({kg_off(0.5)})", parts(covers(0.5)), None),
    (f"cover allowance above the knee left off ({kg_off(1.0)})", parts(covers(1.0)), None),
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
        if ov is None:
            continue
        t, pose, kg, (m, j) = knee(ov, poses)
        print(f"| {name} | {kg:.2f} | {t:.2f} | {RATED / t:.3f} | {pose} | {j} {m:.3f} |")
    skipped = [name for name, ov, _ in OPTIONS if ov is None]
    if skipped:
        print("\nNot run: their cover allowance is already 0 in cad/templates/streamlined.py COVERS:", "; ".join(skipped))


if __name__ == "__main__":
    main()
