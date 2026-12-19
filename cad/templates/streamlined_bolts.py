"""Screw holes of the motor OUTPUT flanges, cut into the finished parts of the streamlined humanoid.

Patterns come from MyActuator's own 3D files (handoff/streamlined/maker_holes), compared with the 2D drawings where there is one.
`find(rig)` looks where each output plate has metal for a screw and room for its head, turns the motor to the best angle and writes
streamlined_bolts.json; `drill(rig)` cuts those holes, mirrored for the right side. Run find() again when an output plate changes:
    STREAMLINED_FIND_BOLTS=1 cad run cad/templates/streamlined.py
`housing(rig, ...)` cuts the screws that hold each motor's body to its ring, and the screws of the rings and cups themselves; these
follow from the maker's pattern alone, so there is nothing to search for."""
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


def face_centre(motor_part, d):
    """Centre of the motor's output face: on its axis, at the far end along d (a tilted bounding box would be off)."""
    c = max((f for f in motor_part.faces() if f.geom_type == bd.GeomType.CYLINDER), key=lambda f: f.area)
    p = c.axis_of_rotation.position
    return p + d * (max(V(*e.arc_center).dot(d) for e in motor_part.edges() if e.geom_type == bd.GeomType.CIRCLE) - p.dot(d))


def find(rig, motor, length, tilt):
    parts, out = {p.label: p for p in rig.parts}, {}
    for j, (d, child) in JOINTS.items():
        side = "" if j.startswith("waist") else "_left"
        d = V(*d).rotate(bd.Axis.X, tilt) if j in TILTED else V(*d)
        a, b = _frame(d)
        o = face_centre(parts[f"actuator_{j}{side}"], d)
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


def pad(part, h, d, m, boss):
    """Where the plate stands 1 mm off the motor's turning face, a raised ring under the screws touches it; it stays inside the turning boss."""
    f, pcd, size = V(h["face"][0], m * h["face"][1], h["face"][2]), OUTPUT[h["motor"]][0], h["size"]
    q = h["screws"][0]
    if part.is_inside(V(q[0], m * q[1], q[2]) + d * 0.5):
        return
    r0, r1 = pcd / 2 - size / 2 - 2.5, min(boss - 0.3, pcd / 2 + size / 2 + 2.5)
    ring = bd.Plane(f, z_dir=d) * (bd.Cylinder(r1, 1.2, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)) - bd.Cylinder(r0, 4))
    loc, base = part.location, bd.Part(part.wrapped)
    base.location = bd.Location()
    new = base + loc.inverse() * ring
    new.location = loc
    part.wrapped = new.wrapped


def drill(rig, motor, length, tilt, ring):
    if os.environ.get("STREAMLINED_FIND_BOLTS"):
        find(rig, motor, length, tilt)
    parts = {p.label: p for p in rig.parts}
    for j, h in json.loads(DATA.read_text()).items():
        for m in (1, -1) if j.endswith("_left") else (1,):                        # right side: mirrored across y
            f, part = V(1, m, 1), parts[h["part"] if m == 1 else h["part"].replace("_left", "_right")]
            d = V(h["dir"][0], m * h["dir"][1], h["dir"][2])
            pad(part, h, d, m, ring[motor[j.replace("_left", "")]]["boss"])
            cut = [bd.Plane(V(x, m * y, z), z_dir=d) * bd.Cylinder(r, L, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
                   for pts, r, L in ((h["screws"], CLEAR[h["size"]] / 2, max(h["plate_mm"], default=1) + 2), (h["pins"], h["pin_d"] / 2, 5))
                   for x, y, z in pts]
            if h["pocket_to_mm"]:
                g, r = h["plate_mm"][0] + 1, HEAD[h["size"]][0] / 2 + 0.5
                cut += [bd.Plane(V(x, m * y, z) + d * g, z_dir=d) * bd.Cylinder(r, h["pocket_to_mm"] - g, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
                        for x, y, z in h["screws"]]
            if cut:
                cut_holes(part, cut, j)


# ---- Housing side ---------------------------------------------------------------------------------
# Screw size, bolt circle, angles of the threaded holes, angles / circle / diameter of the maker's own cover screws (their heads stand
# proud and need a hole in our ring). Angles as seen in the maker's file, about the output direction. Countersunk where the ring is 3 mm.
_GRID = (45, 67.5, 112.5, 135, 157.5, 225, 247.5, 292.5, 315, 337.5)
HOUSING = {"myactuator-x8-120": (3, 88, [-a for a in _GRID], [-a for a in (78.75, 168.75, 258.75, 348.75)], 7.0, True),
           "myactuator-x6-60": (3, 72.5, [-a for a in _GRID], [-a for a in (77.5, 167.5, 257.5, 347.5)], 7.0, True),
           "myactuator-x10-200": (4, 116.5, [22.5 * k for k in range(16)], [], 0, False),
           "myactuator-x4-36-l": (3, 48, [-50 - 60 * k for k in range(6)], [], 0, True),
           "myactuator-rh-25": (4, 102, [30, 60, 120, 150, 210, 240, 300, 330], [0, 90, 180, 270], 8.5, False)}
# Two round pins of 5 mm on the motor's mounting face, opposite each other: angle, circle (they stand 2 to 2.5 mm proud).
MOTOR_PINS = {"myactuator-x8-120": (-22.5, 88.0), "myactuator-x6-60": (-22.5, 72.5)}
HOLDER = {"hip_pitch": "hip_pitch_ring", "hip_roll": "hip_pitch_bracket", "hip_yaw": "hip_yaw_cup", "knee": "link_thigh", "ankle_a": "link_shank",
          "ankle_b": "link_shank", "waist_yaw": "waist_yaw_cup", "waist_a": "waist_frame", "waist_b": "waist_ring_b", "shoulder_pitch": "shoulder_ring",
          "shoulder_roll": "shoulder_bracket", "shoulder_yaw": "shoulder_yaw_cup", "elbow": "elbow_bracket"}


def cyl(p, d, r, length):
    return bd.Plane(p, z_dir=d) * bd.Cylinder(r, length, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))


def cone(p, d, r0, r1, length):
    return bd.Plane(p, z_dir=d) * bd.Cone(r0, r1, length, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))


def cut_holes(part, cut, what):
    loc, base = part.location, bd.Part(part.wrapped)                              # in the part's own frame: its joints hang on it
    base.location = bd.Location()
    new = base - [loc.inverse() * c for c in cut]
    assert new.volume < base.volume - 1, f"{what}: the holes missed {part.label}"
    new.location = loc
    part.wrapped = new.wrapped


def _ring_frames(rig, motor, length, tilt):
    parts = {p.label: p for p in rig.parts}
    for j, (d, _) in JOINTS.items():
        for side in ("",) if j.startswith("waist") else ("_left", "_right"):
            m = -1 if side == "_right" else 1
            v = V(d[0], m * d[1], d[2])
            v = v.rotate(bd.Axis.X, m * tilt) if j in TILTED else v
            yield j, side, v, face_centre(parts[f"actuator_{j}{side}"], v), parts[HOLDER[j] + side]


def housing(rig, motor, length, tilt, ring):
    """Cuts the housing screws; returns, per joint and side, how many of their rims have metal all round."""
    out, cuts = {}, {}
    for j, side, d, o, part in _ring_frames(rig, motor, length, tilt):
        (size, pcd, screws, covers, cov_d, csk), m, (a, b) = HOUSING[motor[j]], ring[motor[j]], _frame(d)
        at = lambda ang, t, r: o + d * t + (a * math.cos(math.radians(ang)) + b * math.sin(math.radians(ang))) * r
        t0, thk, rc = -m["back"], m["thk"], CLEAR[size] / 2
        out[j + side] = sum(all(part.is_inside(at(x, t0 + thk * 0.4, pcd / 2 + q)) for q in (0, rc + 0.6, -rc - 0.6)) for x in screws), len(screws)
        c = cuts.setdefault(part.label, (part, []))[1]
        for x in screws:
            c.append(cyl(at(x, t0 - 0.5, pcd / 2), d, rc, thk + 1))
            if csk:                                                               # ISO 10642 M3: head 6 mm, 90 deg
                c.append(cone(at(x, t0 + thk - 1.6, pcd / 2), d, rc - 0.1, rc + 1.6, 1.7))
        c += [cyl(at(x, t0 - 0.5, pcd / 2), d, cov_d / 2, thk + 1) for x in covers]
        if motor[j] in MOTOR_PINS:
            x, pc = MOTOR_PINS[motor[j]]
            c += [cyl(at(x + k, t0 - 0.5, pc / 2), d, 2.51, thk + 1) for k in (0, 180)]                # reamed 5 H7: they locate the motor and take torque
    for part, c in cuts.values():
        cut_holes(part, c, "housing")
    return out


TAP = {2.5: 2.1, 3: 2.5, 4: 3.3, 5: 4.2}


def attach(rig, specs):
    """Screws between our own parts; every screw must find metal (or plastic) in both."""
    parts, cuts = {p.label: p for p in rig.parts}, {}
    for a, b, size, pts, d, la, lb, csk in specs:
        clear = CLEAR.get(size, size + 0.3) / 2
        pairs = (a.endswith("_left") or b.endswith("_left"))
        for m in (1, -1) if pairs else (1,):
            side = (lambda n: n.replace("_left", "_right")) if m == -1 else (lambda n: n)
            pa, pb, v = parts[side(a)], parts[side(b)], V(d[0], m * d[1], d[2])
            for x, y, z in pts:
                p = V(x, m * y, z)
                rim = _frame(v)[0] * (TAP[size] / 2 + 0.5)
                assert any(pa.is_inside(p + v * (la * q)) for q in (0.5, 0.8)), f"screw misses {pa.label} at {p}"
                assert any(pb.is_inside(p + v * (la + lb * q) + rim) for q in (0.15, 0.4)), f"screw misses {pb.label} at {p}"
                ca, cb = cuts.setdefault(pa.label, (pa, []))[1], cuts.setdefault(pb.label, (pb, []))[1]
                ca.append(cyl(p - v * 1, v, clear, la + 1))
                cb.append(cyl(p + v * (la - 0.3), v, TAP[size] / 2, lb + 0.3))
                if csk:
                    ca.append(cone(p + v * 1.7, -v, clear - 0.1, clear + 1.6, 1.75))
    for part, c in cuts.values():
        cut_holes(part, c, "attachment")
