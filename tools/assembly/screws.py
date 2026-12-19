"""Every screw of the streamlined humanoid that the CAD cuts a hole for: cad run tools/assembly/screws.py -> tools/assembly/screws.json
Each entry: the part under the head, the part with the thread, size, head position, direction it is driven in, clamped length."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "cad/templates"))
import build123d as bd
from cad import model
import streamlined as S
import streamlined_bolts as SB

out, seen = [], []
tup = lambda v: [round(v.X, 3), round(v.Y, 3), round(v.Z, 3)]


def add(under, thread, size, p, d, grip, csk, where):
    out.append(dict(under=under, thread=thread, size=size, at=tup(p), dir=tup(d), grip=round(grip, 2), csk=csk, where=where))


def housing(rig, motor, length, tilt, ring):
    import math
    for j, side, d, o, part in SB._ring_frames(rig, motor, length, tilt):
        (size, pcd, screws, *_, csk), m, (a, b) = SB.HOUSING[motor[j]], ring[motor[j]], SB._frame(d)
        for x in screws:
            p = o + d * (m["thk"] - m["back"]) + (a * math.cos(math.radians(x)) + b * math.sin(math.radians(x))) * (pcd / 2)
            add(part.label, f"actuator_{j}{side}", size, p, -d, m["thk"], csk, "motor body")
    return real(rig, motor, length, tilt, ring)


def attach(rig, specs):
    V, specs = bd.Vector, list(specs)
    for a, b, size, pts, d, la, lb, csk in specs:
        for m in (1, -1) if (a + b).count("_left") else (1,):
            n = (lambda t: t.replace("_left", "_right")) if m == -1 else (lambda t: t)
            for x, y, z in pts: add(n(a), n(b), size, V(x, m * y, z), V(d[0], m * d[1], d[2]), la, csk, "our parts")
    return real2(rig, specs)


real, real2 = SB.housing, SB.attach
SB.housing, SB.attach = housing, attach


@model
def screws():
    S.build(); V = bd.Vector
    for j, h in json.loads(SB.DATA.read_text()).items():
        for m in (1, -1) if j.endswith("_left") else (1,):
            n = (lambda t: t.replace("_left", "_right")) if m == -1 else (lambda t: t)
            d = V(h["dir"][0], m * h["dir"][1], h["dir"][2])
            for i, (x, y, z) in enumerate(h["screws"]):
                g = h["plate_mm"][i] if len(h["plate_mm"]) == len(h["screws"]) else h["plate_mm"][0]
                add(n(h["part"]), n("actuator_" + j), h["size"], V(x, m * y, z) + d * g, -d, g, False, "motor output")
    (HERE / "screws.json").write_text(json.dumps(out, separators=(",", ":")))
    return bd.Box(1, 1, 1)


if __name__ == "__main__":
    screws()
