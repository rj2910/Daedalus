"""Can every screw be put in and turned at the moment its two parts meet (steps.py)? Left side and middle; the right side is the mirror image.
    uv run --no-project --with manifold3d --with numpy python tools/assembly/access.py robot.pkl
For each screw: how far behind the head the way is clear, for the screw itself (its head's width) and for a hexagon key."""
import json, sys; sys.path.insert(0, "tools/assembly")
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import numpy as np, manifold3d as m3
import fit
from steps import MOVES
HEAD = {2.5: (2.25, 2.5), 3: (2.75, 3), 4: (3.5, 4), 5: (4.25, 5)}; KEY = {2.5: 1.2, 3: 1.5, 4: 1.8, 5: 2.4}            # head radius and height; key radius


def when():
    """{(part, part): (move that brings them together, parts in place then)}"""
    units, seen = {}, {}
    for k, (unit, what, path) in enumerate(MOVES):
        new = units.pop(what) if isinstance(what, str) else list(what); have = units.setdefault(unit, [])
        for a in new:
            for b in have + new: seen.setdefault((a, b), (k, have + new)); seen.setdefault((b, a), (k, have + new))
        units[unit] = have + new
    return seen


def rod(p, d, r, a, b):
    d = np.array(d, float); u = np.cross(d, [1, 0, 0] if abs(d[0]) < .8 else [0, 1, 0]); u /= np.linalg.norm(u); w = np.cross(d, u)
    M = np.column_stack([u, w, d, np.array(p) + d * a]); return m3.Manifold.cylinder(b - a, r, r, 24).transform(M)


R = None


def run(job):
    global R
    R = R or fit.Robot(sys.argv[1]); (k, parts, unit), screws = job; near = None; out = []
    for s in screws:
        back = [-v for v in s["dir"]]; hr, hh = HEAD[s["size"]]; a0 = 0.3 if not s["csk"] else 0.3; clear = {}
        box = rod(s["at"], back, 12, 0, 140); bb = np.array(box.bounding_box())
        there = [R.body[n] for n in unit if (np.array(R.body[n].bounding_box())[:3] < bb[3:]).all() and (np.array(R.body[n].bounding_box())[3:] > bb[:3]).all()]
        there = m3.Manifold.batch_boolean(there, m3.OpType.Add) if there else m3.Manifold()
        for what, r in (("head", hr - 0.1), ("key", KEY[s["size"]])):
            clear[what] = 140
            for L in (4, 8, 12, 16, 20, 25, 30, 40, 50, 60, 80, 110, 140):
                if (rod(s["at"], back, r, a0, L) ^ there).volume() > 1.0: clear[what] = L - 4 if L <= 20 else L - 5; break
        out.append((k, parts, s["size"], round(s["grip"]), clear["head"], clear["key"]))
    return out


if __name__ == "__main__":
    W, J = when(), defaultdict(list); lost = set()
    for s in json.load(open("tools/assembly/screws.json")):
        if "_right" in s["under"] + s["thread"]: continue
        q = W.get((s["under"], s["thread"]))
        if q: J[(q[0], (s["under"], s["thread"]), tuple(q[1]))].append(s)
        else: lost.add((s["under"], s["thread"]))
    bad = 0
    with ProcessPoolExecutor(5) as ex:
        for res in ex.map(run, sorted(J.items(), key=lambda x: x[0][0])):
            size, grip = res[0][2], res[0][3]; need = grip + 1.6 * size + HEAD[size][1]
            hd, ky = min(r[4] for r in res), min(r[5] for r in res); nb = sum(r[4] < need or r[5] < 20 for r in res); bad += nb
            print(f"{res[0][0]:3} {res[0][1][0]:24} -> {res[0][1][1]:28} {len(res):2} x M{size:g}  head clear {hd:3} (needs {need:.0f}), key {ky:3} mm", f"  <-- {nb} screws blocked" if nb else "")
    print("blocked screws:", bad, "pairs never together:", lost)
