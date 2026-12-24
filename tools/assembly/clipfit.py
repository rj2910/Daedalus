"""Place the cables list's P-clips where they fit: for each clip in cad/templates/streamlined_clips.json (written by
streamlined_cables.py at 25 mm from the crossing point along the route), find the nearest place to that point where the clip
and its bundle (a disc of the clip's outer diameter, 9.5 mm long, on the route's direction) are clear of every part, and
close to the part that holds it (within NEAR mm), so that it can be screwed to it. Writes the places back into the file.

    uv run -q --no-project --python 3.12 --with numpy --with manifold3d python tools/assembly/clipfit.py DUMP.pkl [AVOID.json]

AVOID.json (optional): {clip label: [[x, y, z], ...]}, places to stay 12 mm away from, e.g. where the 25-pose check found a clash.

DUMP.pkl is from dump.py; the clips already in it are ignored. Rebuild the model afterwards. The 25 poses are checked by the
usual clash check, not here: a clip moves with the part that holds it.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import manifold3d as m3

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fit  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
FILE = REPO / "cad/templates/streamlined_clips.json"
CLIP_W, CLIP_T, CLEAR, NEAR = 9.5, 1.2, 1.0, 4.0


def disc(at, d, r, w):
    """Solid cylinder of radius r and length w centred at `at` along unit vector d."""
    c = m3.Manifold.cylinder(w, r, r, 32).translate([0, 0, -w / 2])
    z = np.array([0, 0, 1.0]); d = np.asarray(d, float)
    ax = np.cross(z, d); s = np.linalg.norm(ax); cth = float(np.dot(z, d))
    if s > 1e-9:
        ang = math.degrees(math.atan2(s, cth)); ax = ax / s
        k = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
        rad = math.radians(ang); R = np.eye(3) + math.sin(rad) * k + (1 - math.cos(rad)) * k @ k
    else:
        R = np.eye(3) if cth > 0 else np.diag([1, -1, -1.0])
    M = np.hstack([R, np.asarray(at, float).reshape(3, 1)])
    return c.transform(M)


def boxes_meet(a, b, pad=0.0):
    (a0, a1), (b0, b1) = a, b
    return all(a0[i] - pad <= b1[i] and b0[i] - pad <= a1[i] for i in range(3))


def bbox(m):
    b = m.bounding_box(); return np.array(b[:3]), np.array(b[3:])


def main():
    R = fit.Robot(sys.argv[1])
    bodies = {k: v for k, v in R.body.items() if v is not None and not k.startswith("pclip_")}
    bb = {k: bbox(v) for k, v in bodies.items()}
    clips = json.loads(FILE.read_text())
    spec = json.loads((REPO / "spec/examples/humanoid_streamlined.robot.json").read_text())
    up = {j["child"]: j["parent"] for j in spec["joints"] if j["type"] == "fixed"}
    elec = {q["label"] for q in spec["parts"] if q.get("layer") == "electronics"}

    def held_by(lab):                                     # as streamlined.py pclips(): a board's clip goes on what holds the board
        while (lab in elec or lab.startswith(("power_board", "leg_board", "brake_", "actuator_"))) and lab in up:
            lab = up[lab]
        return lab
    avoid = json.loads(Path(sys.argv[2]).read_text()) if len(sys.argv) > 2 and Path(sys.argv[2]).exists() else {}   # places that clashed in a pose
    placed = {}                                           # clips placed so far: they must not meet each other either
    moved = []
    for c in clips:
        owner = held_by(c["owner"])
        d = np.asarray(c["dir"], float); p = np.asarray(c["cross"], float); r = c["bore_mm"] / 2 + CLIP_T
        nominal = np.asarray(c["at"], float)
        name = f"pclip_{c['joint']}_{c['end']}"
        bad = [np.asarray(q, float) for q in avoid.get(name, [])]
        others = {**bodies, **placed}; obb = {**bb, **{k: bbox(v) for k, v in placed.items()}}
        best = place(c, p, d, r, nominal, owner, others, obb, c["run_mm"] - 2, NEAR, bad)
        if best is None:                                  # a short run along a motor: go on past it, and allow a longer screw tab
            best = place(c, p, d, r, nominal, owner, others, obb, c["run_mm"] + 60, 2.5 * NEAR, bad)
        if best is not None:
            placed[name] = disc(best, d, r, CLIP_W)
        if best is None:
            print("no place for", c["joint"], c["end"], "on", owner); continue
        if np.linalg.norm(best - nominal) > 0.05:
            moved.append((c["joint"], c["end"], round(float(np.linalg.norm(best - nominal)), 1)))
        c["at"] = [round(float(v), 1) for v in best]
    FILE.write_text(json.dumps(clips, indent=1) + "\n")
    print(f"{len(clips)} clips; moved from the 25 mm point: {len(moved)}")
    for m in moved:
        print("  ", *m)


def place(c, p, d, r, nominal, owner, bodies, bb, reach, near_mm, bad=()):
    """Nearest clear candidate to the nominal point, within `reach` along the route and near its holder."""
    e1 = np.cross(d, [0, 0, 1.0]); e1 = e1 / np.linalg.norm(e1) if np.linalg.norm(e1) > 1e-6 else np.array([1.0, 0, 0])
    e2 = np.cross(d, e1)
    cand = []
    if True:
        for t in range(5, 185, 5):
            if t > reach:
                continue
            for rr in (0, 6, 12, 18, 24, 32, 40, 50, 60, 70, 80):
                for k in range(1 if rr == 0 else 12):
                    a = 2 * math.pi * k / 12
                    q = p + d * t + rr * (math.cos(a) * e1 + math.sin(a) * e2)
                    cand.append((float(np.linalg.norm(q - nominal)), q))
        cand.sort(key=lambda x: x[0])
        for _, q in cand:
            if any(np.linalg.norm(q - b) < 12.0 for b in bad):
                continue
            m = disc(q, d, r + CLEAR, CLIP_W + 2 * CLEAR); mb = bbox(m)
            if any(boxes_meet(mb, bb[k]) and (m ^ bodies[k]).volume() > 0.01 for k in bodies):
                continue
            if owner in bodies:
                near = disc(q, d, r + near_mm, CLIP_W + 2 * near_mm)
                if (near ^ bodies[owner]).volume() < 0.5:
                    continue
            return q
    return None


if __name__ == "__main__":
    main()
