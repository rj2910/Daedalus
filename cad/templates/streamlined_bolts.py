"""Screw holes of the motor OUTPUT flanges, cut into the finished parts of the streamlined humanoid.

Patterns come from MyActuator's own 3D files (handoff/streamlined/maker_holes), compared with the 2D drawings where there is one.
`find(rig)` looks where each output plate has metal for a screw and room for its head, turns the motor to the best angle and writes
streamlined_bolts.json; `drill(rig)` cuts those holes, mirrored for the right side. Run find() again when an output plate changes:
    STREAMLINED_FIND_BOLTS=1 cad run cad/templates/streamlined.py
The motors' HOUSING screws are not covered: no part reaches those rings yet (see handoff/streamlined/HANDOFF.md)."""
import json
import math
import os
from pathlib import Path

import build123d as bd

V = bd.Vector
DATA = Path(__file__).with_name("streamlined_bolts.json")
# output direction (left side) and the part each motor turns
JOINTS = {"hip_pitch": ((0, 1, 0), "hip_pitch_bracket"), "hip_roll": ((1, 0, 0), "hip_roll_bracket"), "hip_yaw": ((0, 0, -1), "link_thigh"),
          "knee": ((0, 1, 0), "link_shank"), "ankle_a": ((0, 1, 0), "ankle_crank_a"), "ankle_b": ((0, -1, 0), "ankle_crank_b"),
          "waist_yaw": ((0, 0, 1), "waist_bracket"), "waist_a": ((0, 1, 0), "waist_crank_a"), "waist_b": ((0, -1, 0), "waist_crank_b"),
          "shoulder_pitch": ((0, 1, 0), "shoulder_bracket"), "shoulder_roll": ((1, 0, 0), "link_upper"),
          "shoulder_yaw": ((0, 0, -1), "elbow_bracket"), "elbow": ((0, 1, 0), "link_forearm")}
# bolt circle, screws, thread, thread depth in the motor, locating pins (diameter, count, angle from a screw)
OUTPUT = {"myactuator-x8-120": (55, 12, 4, 8, (4, 2, 15)), "myactuator-x6-60": (44, 12, 4, 7, None),
          "myactuator-x10-200": (72, 12, 5, 7, (4, 3, 15)), "myactuator-x4-36-l": (26, 6, 3, 6, (3, 3, 30)),
          "myactuator-rh-25": (77, 16, 4, 6, None)}
TILTED = {"shoulder_yaw", "elbow"}                        # built leaning out by ARM_TILT
POCKET = {"hip_pitch": 8, "shoulder_pitch": 7}             # a motor cradle stands on the plate: heads sink into it, this much metal under them
CLEAR, HEAD = {3: 3.4, 4: 4.5, 5: 5.5}, {3: (5.5, 3), 4: (7, 4), 5: (8.5, 5)}      # close holes; cap screw heads (ISO 4762)


def _frame(d):
    a = V(1, 0, 0) if abs(d.X) < 0.8 else V(0, 0, 1)
    a = (a - d * a.dot(d)).normalized()
    return a, d.cross(a)


def find(rig, motor, length, tilt):
    parts, out = {p.label: p for p in rig.parts}, {}
    for j, (d, child) in JOINTS.items():
        side = "" if j.startswith("waist") else "_left"
        d = V(*d).rotate(bd.Axis.X, tilt) if j in TILTED else V(*d)
        a, b = _frame(d)
        o = parts[f"actuator_{j}{side}"].bounding_box().center() + d * (length(j) / 2)
        part, (pcd, n, size, _, pins) = parts[child + side], OUTPUT[motor[j]]
        rc, (hd, hh) = CLEAR[size] / 2, HEAD[size]
        at = lambda ang, t, r=pcd / 2: o + d * t + (a * math.cos(math.radians(ang)) + b * math.sin(math.radians(ang))) * r
        grip, deep = {}, {}
        for ang in range(0, 360, 5):
            col = [part.is_inside(at(ang, t + 0.5)) for t in range(1, 22)]        # 1.5, 2.5, ... from the motor's face
            if not col[0]:
                continue
            g = col.index(False) if False in col else 99                          # metal thickness, whole mm
            if j in POCKET and g > POCKET[j]:
                deep[ang], g = g + 3, POCKET[j]
            w = math.degrees((rc + 1.2) / (pcd / 2))                              # 1.2 mm of metal left round the hole
            rim = all(part.is_inside(at(ang + q, 1 + g / 2, pcd / 2 + r)) for q, r in ((w, 0), (-w, 0), (0, rc + 1.2), (0, -rc - 1.2)))
            hw = math.degrees((hd / 2 + 0.3) / (pcd / 2))
            room = not any(part.is_inside(at(ang + q, 1 + g + t, pcd / 2 + r)) for t in (0.6, hh) for q, r in
                           ((0, 0), (hw, 0), (-hw, 0), (0, hd / 2 + 0.3), (0, -hd / 2 - 0.3)))
            if 3 <= g <= 14 and rim and (room or j in POCKET):
                grip[ang] = g
        best = max((sum((p + round(k * 360 / n, 1)) % 360 in grip for k in range(n)), -p) for p in range(0, 360 // n + 1, 5)) if 360 / n % 5 == 0 else None
        if best is None:                                                          # 16 screws, 22.5 deg apart: nearest samples
            near = lambda x: min(grip, key=lambda q: abs((q - x + 180) % 360 - 180), default=None)
            ok = lambda x: near(x) is not None and abs((near(x) - x + 180) % 360 - 180) <= 2.5
            best = max((sum(ok(p + k * 360 / n) for k in range(n)), -p) for p in range(0, 25, 5))
            angles = [(-best[1] + k * 360 / n) % 360 for k in range(n) if ok(-best[1] + k * 360 / n)]
            gr = [grip[near(x)] for x in angles]
        else:
            angles = [x for x in ((-best[1] + k * 360 // n) % 360 for k in range(n)) if x in grip]
            gr = [grip[x] for x in angles]
        pin = []
        if pins:
            for s in range(0, 360, 360 // n):                                     # the pins' place among the screws
                c = [(-best[1] + s + pins[2] + k * 360 / pins[1]) % 360 for k in range(pins[1])]
                good = [x for x in c if all(part.is_inside(at(x + q, t)) for t in (1.6, 4) for q in (0, 5, -5))]
                pin = max(pin, good, key=len)
        out[j + side] = {"part": child + side, "motor": motor[j], "dir": list(d), "face": [round(v, 3) for v in o], "size": size,
                         "of": n, "screws": [[round(v, 3) for v in at(x, 0)] for x in angles], "plate_mm": gr, "pocket_to_mm": 46 if j in POCKET else 0,
                         "pin_d": pins[0] if pin else 0, "pins": [[round(v, 3) for v in at(x, 0)] for x in pin], "pins_of": pins[1] if pins else 0}
    DATA.write_text(json.dumps(out, indent=1) + "\n")


def drill(rig, motor, length, tilt):
    if os.environ.get("STREAMLINED_FIND_BOLTS"):
        find(rig, motor, length, tilt)
    parts = {p.label: p for p in rig.parts}
    for j, h in json.loads(DATA.read_text()).items():
        for m in (1, -1) if j.endswith("_left") else (1,):                        # right side: mirrored across y
            f, part = V(1, m, 1), parts[h["part"] if m == 1 else h["part"].replace("_left", "_right")]
            d = V(h["dir"][0], m * h["dir"][1], h["dir"][2])
            cut = [bd.Plane(V(x, m * y, z), z_dir=d) * bd.Cylinder(r, L, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
                   for pts, r, L in ((h["screws"], CLEAR[h["size"]] / 2, max(h["plate_mm"], default=1) + 2), (h["pins"], h["pin_d"] / 2, 5))
                   for x, y, z in pts]
            if h["pocket_to_mm"]:
                g, r = h["plate_mm"][0] + 1, HEAD[h["size"]][0] / 2 + 0.5
                cut += [bd.Plane(V(x, m * y, z) + d * g, z_dir=d) * bd.Cylinder(r, h["pocket_to_mm"] - g, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
                        for x, y, z in h["screws"]]
            if cut:
                loc, base = part.location, bd.Part(part.wrapped)                  # cut in the part's own frame: its joints hang on it
                base.location = bd.Location()
                new = base - [loc.inverse() * c for c in cut]
                assert new.volume < base.volume - 1, f"{j}: the holes missed {part.label}"
                new.location = loc
                part.wrapped = new.wrapped
