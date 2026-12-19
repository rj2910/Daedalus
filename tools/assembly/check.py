"""Can the robot be put together in the order of steps.py? Every move is played backwards against what is in place at that moment.
    uv run --no-project --with manifold3d --with numpy python tools/assembly/check.py robot.pkl
Prints moves that bump into something (mm3, and how far along), and with what. Tiny overlaps under 20 mm3 are triangle rounding."""
import sys; sys.path.insert(0, "tools/assembly")
from concurrent.futures import ProcessPoolExecutor
import fit
from steps import MOVES


def plan(moves=MOVES):
    """[(number, moving parts, parts in place, path)] and the parts never placed."""
    units, out = {}, []
    for k, (unit, what, path) in enumerate(moves):
        parts = units.pop(what) if isinstance(what, str) else list(what)
        have = units.setdefault(unit, [])
        if path and path != "flexible": out.append((k, parts, list(have), path))
        elif not path: assert not have, (unit, what)
        units[unit] = have + parts
    return out, units


R = None


def run(job):
    global R
    R = R or fit.Robot(sys.argv[1]); k, mv, there, path = job; w, at = R.overlap(mv, there, path, 3.0); who = []
    if w > 20:
        a = R.join(mv); who = sorted(((R.overlap(a, R.body[n], path, 3.0)[0], n) for n in there), reverse=True)[:4]
    return k, mv, w, at, [x for x in who if x[0] > 5]


if __name__ == "__main__":
    jobs, units = plan(); n = 0; placed = [p for u in units.values() for p in u]
    with ProcessPoolExecutor(5) as ex:
        for k, mv, w, at, who in ex.map(run, jobs, chunksize=4):
            if w > 20: n += 1; print(f"{k:3} {mv[0] if len(mv) < 4 else 'unit with ' + mv[0]:34} {w:8.0f} mm3 at {at:.0f} mm  ", who)
    R = fit.Robot(sys.argv[1]); left = [p for p in R.body if p not in placed and "_right" not in p]
    print(f"{len(jobs)} moves, {n} blocked; units left {list(units)}; parts not placed: {left}")
