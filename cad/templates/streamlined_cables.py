# /// script
# requires-python = ">=3.12"
# dependencies = ["cad[build123d]"]
# ///
"""Cable routes of the streamlined humanoid: every motor bus line and power feed, joint by joint, with the slack each moving joint needs.

    uv run cad/templates/streamlined_cables.py                  # table, and portal/src/data/humanoidCables.json for the Build page
    cad run cad/templates/streamlined_cables.py --draw          # the robot with every route drawn as a tube, in the cad app

Read from the CAD's own output (spec/examples/humanoid_streamlined.robot.json: joint origins, axes, limits, which part holds each motor)
and actuators/catalog.json (motor sizes). Nothing here is bought or built.

WHAT IS CHECKED AND WHAT IS PROPOSAL
  Checked, against the source named:
    - which motor is on which CAN line, its id, 500 Hz and 1 Mbit/s: rj2910/kokalos tools/gen_ros2_control.py (main 24f9b75);
    - the time per motor on a line (222-270 us per command and reply): kokalos README, worked from protocol V4.3;
    - joint ranges, positions and motor sizes: the CAD and the catalog (makers' drawings).
  Proposal (ours, to check on the bench and against the chosen cable's sheet):
    - which motors share a power feed, the wire sizes and fuse sizes;
    - where each cable crosses a joint (RADIAL mm outside the motor), and the rules below;
    - minimum bending radius 10 x the cable's outside diameter for cable that moves (continuous-flex rule of thumb);
    - twist at most 90 deg per 100 mm of free cable, clamped at both ends.

How a crossing is sized:
  - bend (pitch and roll joints) and wrap (the turning joints with large ranges: waist yaw, wrist roll, neck yaw, where the cable coils
    round the motor like a clock spring; shoulder yaw too): the cable passes at radius r from the axis, the motor's radius + RADIAL, or more where the
    thickest wire needs a larger bending radius. Slack = r x range x 1.2 (the connection plan's rule).
  - twist (TWIST: hip yaw, whose axis runs down the thigh): the cable runs along the axis, clamped
    at both ends of a free length of range / 90 deg x 100 mm, which must fit in the link.
Routes are centre lines from part to part through those crossing points. They give lengths and slack, not clearance: the real cable is
clipped to the parts, and its path round each part is fitted on the first robot."""
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SPEC = json.loads((REPO / "spec/examples/humanoid_streamlined.robot.json").read_text())
CATALOG = {a["id"]: a for a in json.loads((REPO / "actuators/catalog.json").read_text())["actuators"]}
OUT = REPO / "portal/src/data/humanoidCables.json"

RADIAL = 6.0                 # mm: the cable passes this far outside the motor's housing
UJOINT_R = 40.0              # mm: the waist's cross joint has no motor; cables pass outside its cross and bushings
SLACK = 1.2                  # the connection plan's rule: loop = r x angle + 20 %
TWIST_DEG_PER_100MM = 90.0
TWIST = ("hip_yaw",)                  # shoulder yaw has 89 mm of upper arm below it, too short for 180 deg of twist: it wraps
WRAP = ("waist_yaw", "shoulder_yaw", "wrist_roll", "neck_yaw")
ORDER_MARGIN = 1.10          # order 10 % longer than the route

# Wire: outside diameter mm, g per metre (fine-strand silicone; CAN as shielded twisted pair). Proposal, typical catalogue values.
WIRE = {"10 AWG": (5.5, 60.0), "12 AWG": (4.6, 41.0), "14 AWG": (3.7, 26.0), "16 AWG": (3.0, 17.0), "18 AWG": (2.4, 11.0),
        "CAN pair": (4.5, 25.0), "servo 3-core": (3.8, 20.0)}
BEND_X_OD = 10.0

# Motor bus lines: copied from kokalos tools/gen_ros2_control.py (main 24f9b75), in id order. Each line is a chain through the motors'
# IN and OUT bus plugs, with 120 ohm at the adapter and at the last motor. can5 is the spare.
LINES = {
    "can0": ["hip_pitch_left", "hip_roll_left", "hip_yaw_left", "knee_left", "ankle_a_left", "ankle_b_left"],
    "can1": ["hip_pitch_right", "hip_roll_right", "hip_yaw_right", "knee_right", "ankle_a_right", "ankle_b_right"],
    "can2": ["waist_yaw", "waist_a", "waist_b"],
    "can3": ["shoulder_pitch_left", "shoulder_roll_left", "shoulder_yaw_left", "elbow_left"],
    "can4": ["shoulder_pitch_right", "shoulder_roll_right", "shoulder_yaw_right", "elbow_right"],
    "servo_12v": ["wrist_roll_left", "wrist_pitch_left", "wrist_yaw_left", "wrist_roll_right", "wrist_pitch_right", "wrist_yaw_right",
                  "neck_yaw", "neck_pitch"],
}
# The order the cable runs in, where it is not the id order: the waist line starts with the two motors in the torso's frame and ends at
# the waist turn motor in the pelvis, so it crosses the waist once. The ids stay as kokalos has them.
CHAIN = {"can2": ["waist_a", "waist_b", "waist_yaw"]}
LINE_NOTE = {"can0": "left leg", "can1": "right leg", "can2": "waist", "can3": "left arm", "can4": "right arm",
             "servo_12v": "wrists and neck, 12 V; the 6 V finger line is left with the fingers"}

# Power feeds (proposal). The leg feeds and the waist turn motor's feed start at the leg power board in the pelvis (owner, 23 Dec,
# revised after the waist coil check); the rest at the power board in the torso, which also feeds the leg board through two 12 AWG pairs
# (A: left leg and the waist turn motor, B: right leg), fused 30 A each. One fused cable each; a pair splits at a crimped Y next to its motors, so no motor carries
# another's current (the makers' sheets do not rate a motor's OUT plug for that).
FEEDS = [
    *[(f"{j}_{s}", [f"{j}_{s}"], w, a) for s in ("left", "right") for j, w, a in
      (("hip_pitch", "12 AWG", 20), ("hip_roll", "12 AWG", 15), ("hip_yaw", "14 AWG", 20), ("knee", "12 AWG", 20))],
    *[(f"ankle_{s}", [f"ankle_a_{s}", f"ankle_b_{s}"], "12 AWG", 25) for s in ("left", "right")],
    ("waist_yaw", ["waist_yaw"], "16 AWG", 15), ("waist_ab", ["waist_a", "waist_b"], "12 AWG", 25),
    *[(f"shoulder_{s}", [f"shoulder_pitch_{s}", f"shoulder_roll_{s}"], "14 AWG", 20) for s in ("left", "right")],
    *[(f"arm_{s}", [f"shoulder_yaw_{s}", f"elbow_{s}"], "18 AWG", 10) for s in ("left", "right")],
    ("servo_12v", LINES["servo_12v"], "16 AWG", 15),
]
LEG_FEEDS = {n for n, m, _, _ in FEEDS if any(x.endswith(("_left", "_right")) and not x.startswith(("shoulder", "elbow")) for x in m)} | {"waist_yaw"}
LEG_SUPPLY = [("leg_board_a", "left leg and waist turn", "12 AWG", 30), ("leg_board_b", "right leg", "12 AWG", 30)]

# Where every cable leaves the electronics. Bus lines (layout C, owner 23 Dec): each from its adapter's CAN end (streamlined.py BUS_*).
# The legs and the waist start at the three adapters on the lower back panel (CAN at their bottom ends), nearest the waist; the arms at
# the tray's adapters (CAN at their front ends). The servo bus board (not drawn) has its space at the tray's front left corner, clear
# below the relay coil converter (x 54.5..70, y 50..87, z 1004..1046). Power feeds: the power board's feed pads, low on the board
# inside the back panel (streamlined.py PB_*).
LINE_START = {"can0": ("bus_adapter_3", (-56.2, 36.4, 917.5)), "can1": ("bus_adapter_1", (-56.2, -36.4, 917.5)),
              "can2": ("bus_adapter_2", (-56.2, 0.0, 917.5)), "can3": ("bus_adapter_6", (-4.6, -52.45, 1024.0)),
              "can4": ("bus_adapter_4", (-4.6, -80.05, 1024.0)), "servo_12v": ("electronics_tray", (52.0, 68.0, 1005.0))}
POWER_START = (-62.0, 0.0, 1025.0)
POWER_PART = "power_board"
LEG_START = (-80.0, 0.0, 728.0)          # the leg power board's feed pads, on the back of the pelvis (streamlined.py LB_*)
LEG_PART = "leg_board"
# The brake resistor's two wires (coordinator, 23 Dec): 2 x 14 AWG from the power board's brake pads, in through the hole in the back
# panel and the plate (streamlined.py BR_WIRE) to its terminals. 52 A for under 1 s at a time, about 9 A average through a stop.
BRAKE = ("brake_resistor", (-90.0, -44.0, 1050.0), "14 AWG")
# The waist turn is crossed in a clock-spring drum (streamlined.py DRUM_*): every cable there runs at the hub's radius and has the drum's
# loop as its slack, instead of the r x angle rule.
DRUM_JOINT, DRUM_R_IN, DRUM_LOOP = "waist_yaw", 46.5, 1400.0

# Clips (proposal): a nylon P-clip on an M3 screw on each side of every joint a bundle crosses, holding it where its loop starts, and a
# cable tie every TIE_EVERY mm along the links. A bundle of round cables is sqrt(sum OD^2 / PACK) across. P-clip sizes: the common
# nylon range, inches in mm.
TIE_EVERY = 100.0
PACK = 0.6
PCLIP = (4.8, 6.4, 9.5, 12.7, 15.9, 19.1, 25.4, 31.8)

JOINTS = {j["name"]: j for j in SPEC["joints"]}
PARENT = {j["child"]: j for j in SPEC["joints"]}


def motor_radius(joint):
    a = joint.get("actuator")
    return CATALOG[a]["size_mm"]["diameter"] / 2 if a in CATALOG else None


def chain_up(part):
    """Joints from a part up to the root (the pelvis)."""
    out = []
    while part in PARENT:
        j = PARENT[part]
        out.append(j)
        part = j["parent"]
    return out, part


def path(a, b):
    """Joints crossed going from part a to part b through the tree, each with the direction it is crossed in."""
    ua, _ = chain_up(a)
    ub, _ = chain_up(b)
    na, nb = [j["name"] for j in ua], [j["name"] for j in ub]
    common = next((n for n in na if n in nb), None)
    up = ua[:na.index(common)] if common else ua
    down = ub[:nb.index(common)] if common else ub
    return [(j, "up") for j in up] + [(j, "down") for j in reversed(down)]


def body_of(joint_name):
    return f"actuator_{joint_name}"


def sub(a, b): return [x - y for x, y in zip(a, b)]
def add(a, b): return [x + y for x, y in zip(a, b)]
def mul(a, k): return [x * k for x in a]
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def norm(a): return math.sqrt(dot(a, a))
def unit(a): n = norm(a); return [x / n for x in a]


def base(name):
    return name.replace("_left", "").replace("_right", "")


def link_room(j):
    """Length of the link a twisting cable runs along: from this joint to the next revolute joint below it."""
    kids = [k for k in SPEC["joints"] if k["type"] == "revolute" and k["parent"] == j["child"]]
    return min((norm(sub(k["origin_mm"], j["origin_mm"])) for k in kids), default=0.0)


def crossing(j, toward, od):
    """Point where a cable crosses joint j: r from the axis, on the side facing `toward` (the next point of the route)."""
    o, ax = j["origin_mm"], unit(j["axis"])
    if base(j["name"]) in TWIST:
        return list(o), 0.0
    r = max(motor_radius(j) + RADIAL if motor_radius(j) else UJOINT_R, BEND_X_OD * od)
    d = sub(toward, o)
    d = sub(d, mul(ax, dot(d, ax)))
    for alt in ([-1.0, 0.0, 0.0], [0.0, 0.0, -1.0]):        # the route runs along the axis: pass behind it, or under it
        if norm(d) > 1e-6:
            break
        d = sub(alt, mul(ax, dot(alt, ax)))
    return add(o, mul(unit(d), r)), r


def motor_point(name):
    """The motor's centre (its mount origin). The plugs sit on the rear face, within half the motor's length of it."""
    return JOINTS[f"{name}_mount"]["origin_mm"]


def route(a_part, a_pt, b_part, b_pt, wires):
    """One cable from point a on part a to point b on part b: its centre line, the joints it crosses and their slack."""
    pts, xs, owners = [list(a_pt)], [], [a_part]
    crossed = [(j, d) for j, d in path(a_part, b_part) if j["type"] == "revolute"]
    js = [j for j, _ in crossed]
    for k, (j, d) in enumerate(crossed):
        owners.append(j["parent"] if d == "up" else j["child"])
        nxt = js[k + 1]["origin_mm"] if k + 1 < len(js) else b_pt
        od = max(WIRE[w][0] for w in wires)
        p, r = crossing(j, nxt, od)
        lo, hi = j["limits_deg"]
        rng = hi - lo
        if j["name"] == DRUM_JOINT:
            p = crossing(j, nxt, od)[0]
            x = dict(joint=j["name"], kind="drum", range_deg=rng, r_mm=DRUM_R_IN, slack_mm=round(DRUM_LOOP), bend_need_mm=round(BEND_X_OD * od, 1),
                     set_by="drum")
        elif base(j["name"]) in TWIST:
            free = rng / TWIST_DEG_PER_100MM * 100
            x = dict(joint=j["name"], kind="twist", range_deg=rng, free_mm=round(free), room_mm=round(link_room(j)),
                     fits=free <= link_room(j), slack_mm=0)
        else:
            x = dict(joint=j["name"], kind="wrap" if base(j["name"]) in WRAP else "bend", range_deg=rng, r_mm=round(r, 1),
                     slack_mm=round(r * math.radians(rng) * SLACK), bend_need_mm=round(BEND_X_OD * od, 1),
                     set_by="bend radius" if r > (motor_radius(j) or 0) + RADIAL + 1e-6 and motor_radius(j) or (not motor_radius(j) and r > UJOINT_R) else "motor")
        xs.append(x)
        pts.append(p)
    pts.append(list(b_pt))
    straight = sum(norm(sub(b, a)) for a, b in zip(pts, pts[1:]))
    slack = sum(x["slack_mm"] for x in xs)
    return dict(points=[[round(v, 1) for v in p] for p in pts], owners=owners, crossings=xs, route_mm=round(straight), slack_mm=round(slack),
                order_mm=round((straight + slack) * ORDER_MARGIN, -1))


def segments():
    """Every bus cable (adapter to first motor, then motor to motor) and every power feed (power board to its motors)."""
    out = []
    for line, motors in LINES.items():
        wire = "servo 3-core" if line.startswith("servo") else "CAN pair"
        prev_part, prev_pt = LINE_START[line]
        for m in CHAIN.get(line, motors):
            r = route(prev_part, prev_pt, body_of(m), motor_point(m), [wire])
            out.append(dict(kind="bus", line=line, to=m, wire=wire, **r))
            prev_part, prev_pt = body_of(m), motor_point(m)
    for name, motors, wire, fuse in FEEDS:
        if name == "servo_12v":
            continue                                       # in the servo line's own 3-core cable
        first = motors[0]
        src, at = (LEG_PART, LEG_START) if name in LEG_FEEDS else (POWER_PART, POWER_START)
        r = route(src, at, body_of(first), motor_point(first), [wire])
        tail = 0
        for a, b in zip(motors, motors[1:]):              # the Y branch to the pair's second motor
            tail += route(body_of(a), motor_point(a), body_of(b), motor_point(b), [wire])["order_mm"]
        out.append(dict(kind="power", feed=name, to=" + ".join(motors), wire=f"2 x {wire}", fuse_a=fuse, branch_mm=tail,
                        board="leg" if name in LEG_FEEDS else "main", **r))
    for name, what, wire, fuse in LEG_SUPPLY:
        r = route(POWER_PART, POWER_START, LEG_PART, LEG_START, [wire])
        # kind "supply", not "power": a power row's "to" names its motors (tools/electrical reads them); this one feeds a board
        out.append(dict(kind="supply", feed=name, to=f"leg power board ({what})", wire=f"2 x {wire}", fuse_a=fuse, branch_mm=0, board="main", **r))
    part, at, wire = BRAKE
    r = route(POWER_PART, POWER_START, part, at, [wire])
    # kind "brake", not "power": it feeds no motor (tools/electrical reads the power rows' motors)
    out.append(dict(kind="brake", feed="brake_resistor", to="brake resistor (via the panel hole)", wire=f"2 x {wire}", fuse_a=0, branch_mm=0, board="main", **r))
    return out


def mass_kg(segs):
    g = 0.0
    for s in segs:
        w = s["wire"].replace("2 x ", "")
        n = 2 if s["wire"].startswith("2 x") else 1
        g += n * WIRE[w][1] * (s["order_mm"] + s.get("branch_mm", 0)) / 1000
    return g / 1000


def conductors(s):
    """Outside diameters of the separate wires in a cable: a feed is two wires."""
    w = s["wire"].replace("2 x ", "")
    return [WIRE[w][0]] * (2 if s["wire"].startswith("2 x") else 1)


def bill(segs):
    """What to order for the routes: wire by kind, Y splices, and the clips. Proposal: the rules above, not a fitted harness."""
    wire = {}
    for s in segs:
        w = s["wire"].replace("2 x ", "")
        n = 2 if s["wire"].startswith("2 x") else 1
        wire[w] = wire.get(w, 0.0) + n * (s["order_mm"] + s.get("branch_mm", 0)) / 1000
    crossings, links = {}, {}
    for s in segs:
        for k, x in enumerate(s["crossings"]):
            crossings.setdefault(x["joint"], []).append(s)
        for k, (a, b) in enumerate(zip(s["points"], s["points"][1:])):
            o = s["owners"][k]
            links.setdefault(o, {})[id(s)] = max(links.get(o, {}).get(id(s), 0.0), norm(sub(b, a)))
    clips, rows = {}, []
    for j, ss in crossings.items():
        d = math.sqrt(sum(od * od for c in ss for od in conductors(c)) / PACK)
        size = next((c for c in PCLIP if c >= d), None)
        rows.append(dict(joint=j, cables=len(ss), bundle_mm=round(d, 1), pclip_mm=size))
        key = f"{size} mm" if size else f"none fits: {d:.0f} mm bundle, split it"
        clips[key] = clips.get(key, 0) + 2 - sum((j, e) in NO_CLIP for e in "ab")
    ties = sum(math.ceil(max(v.values()) / TIE_EVERY) for v in links.values())
    ys = sum(len(motors) - 1 for name, motors, _, _ in FEEDS if name != "servo_12v")      # one Y per pair: two crimps, + and -
    return dict(wire_m={k: round(v, 1) for k, v in sorted(wire.items())}, pclips=dict(sorted(clips.items())), cable_ties=ties,
                y_splices=ys, crossings=sorted(rows, key=lambda r: -r["bundle_mm"]),
                rules=f"P-clip each side of every joint crossed (not on the waist cross, nor at the drum's entry); a tie every {TIE_EVERY:g} mm of link; bundle = sqrt(sum OD^2 / {PACK})")


def table(segs):
    worst = {}
    for s in segs:
        for x in s["crossings"]:
            k = x["joint"].replace("_right", "_left")
            w = worst.setdefault(k, dict(joint=k, kind=x["kind"], range_deg=x["range_deg"], r_mm=0.0, slack_mm=0, free_mm=0,
                                         room_mm=x.get("room_mm"), fits=x.get("fits", True), set_by=set(), cables=set()))
            w["slack_mm"] = max(w["slack_mm"], x["slack_mm"])
            w["free_mm"] = max(w["free_mm"], x.get("free_mm", 0))
            w["r_mm"] = max(w["r_mm"], x.get("r_mm", 0.0))
            if "set_by" in x:
                w["set_by"].add(x["set_by"])
            if not x["joint"].endswith("_right"):           # one side of a limb; joints on the middle line carry both sides
                w["cables"].add((s["kind"], s.get("line") or s.get("feed"), s["to"]))
    rows = sorted(worst.values(), key=lambda w: list(JOINTS).index(w["joint"]) if w["joint"] in JOINTS else 999)
    for w in rows:
        w["cables"] = len(w["cables"])
        w["set_by"] = "drum" if "drum" in w["set_by"] else "bend radius" if "bend radius" in w["set_by"] else ("motor" if w["set_by"] else None)
    return rows


CLIPS = Path(__file__).resolve().parent / "streamlined_clips.json"
CLIP_D = 25.0          # mm from the crossing point along the route, each side: where the bundle's loop starts (our rule)
CLIP_D_AT = {}         # per clip, where 25 mm lands in a part: {(joint, "a"|"b"): mm}
# Clip ends left out (round 3, the 25-pose check): the waist's pitch and roll axes cross in one small part, so the bundle is clipped
# on the torso before them and on the pelvis after them, not on the cross between; and the drum's entry holds it before the turn.
NO_CLIP = {("waist_pitch", "b"): "on the waist cross, between the waist's two axes", ("waist_roll", "a"): "on the waist cross",
           ("waist_yaw", "a"): "held by the cable drum's entry"}


def clips(segs, rows):
    """The P-clips as drawn in the model (streamlined.py reads this file): two per joint a bundle crosses, one on each side of the
    crossing point, on the part the route runs along there, sized for the bundle (bill()). Built pose, mm."""
    size = {r["joint"]: r["pclip_mm"] for r in rows}
    out, seen = [], set()
    for sg in segs:
        pts, owners = sg["points"], sg["owners"]
        for i, x in enumerate(sg["crossings"]):
            j = x["joint"]
            if j in seen or j not in size:
                continue
            seen.add(j)
            p = pts[i + 1]
            for end, q, owner in (("a", pts[i], owners[i]), ("b", pts[i + 2], owners[i + 1])):
                if (j, end) in NO_CLIP:
                    continue
                d = sub(q, p)
                if norm(d) < 1:
                    continue
                k = min(CLIP_D_AT.get((j, end), CLIP_D), 0.5 * norm(d))
                out.append(dict(joint=j, end=end, owner=owner, at=[round(v, 1) for v in add(p, mul(unit(d), k))],
                                dir=[round(v, 3) for v in unit(d)], bore_mm=size[j], cross=[round(v, 1) for v in p], run_mm=round(norm(d), 1)))
    CLIPS.write_text(json.dumps(out, indent=1) + "\n")
    return out


def main():
    segs = segments()
    rows = table(segs)
    kg = mass_kg(segs)
    data = {
        "_source": "written by cad/templates/streamlined_cables.py from the CAD's spec; lines from rj2910/kokalos 24f9b75. Proposal: routes, feeds, wire sizes, rules.",
        "rules": {"radial_mm": RADIAL, "slack_factor": SLACK, "bend_x_od": BEND_X_OD, "twist_deg_per_100mm": TWIST_DEG_PER_100MM,
                  "order_margin": ORDER_MARGIN},
        "lines": [{"line": k, "note": LINE_NOTE[k], "motors": v, "chain": CHAIN.get(k, v)} for k, v in LINES.items()],
        "joints": rows,
        "cables": [{k: v for k, v in s.items() if k not in ("points", "owners")} for s in segs],
        "copper_kg": round(kg, 2),
        "bill": bill(segs),
        "total_order_m": round(sum(s["order_mm"] + s.get("branch_mm", 0) for s in segs) / 1000, 1),
    }
    OUT.write_text(json.dumps(data, indent=1) + "\n")
    print(f"{'joint':22s} {'kind':6s} {'range':>6s} {'r':>6s} {'slack':>6s} {'free':>5s} {'room':>5s}  r set by   cables")
    for w in rows:
        print(f"{w['joint']:22s} {w['kind']:6s} {w['range_deg']:6.0f} {w['r_mm']:6.1f} {w['slack_mm']:6d} {w['free_mm']:5d} {w['room_mm'] or 0:5d}  "
              f"{w['set_by'] or ('fits' if w['fits'] else 'DOES NOT FIT'):10s} {w['cables']}")
    b = data["bill"]
    print("wire to order, m:", b["wire_m"], "| P-clips:", b["pclips"], "| ties:", b["cable_ties"], "| Y splices:", b["y_splices"], "(two crimps each)")
    cl = clips(segs, b["crossings"])
    print(f"{len(cl)} P-clips placed for the model: {CLIPS.name}")
    for r in b["crossings"][:6]:
        print(f"  {r['joint']:22s} {r['cables']:2d} cables, bundle {r['bundle_mm']:5.1f} mm, P-clip {r['pclip_mm']}")
    print(f"{len(segs)} cables, {data['total_order_m']} m to order, about {kg:.2f} kg of wire; wrote {OUT.relative_to(REPO)}")
    return segs


def draw(segs):
    """The robot with every route as a 4 mm tube. Each piece between two crossings is fastened to the part it lies on, so the
    tubes move with the robot's poses; the slack loops are not drawn."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build123d as bd
    from cad.build123d import free, mechanism_state
    import streamlined as S
    rig = S.build()
    parts = {p.label: p for p in rig.parts}
    colour = {"bus": "#3FB4C6", "power": "#F5B454", "supply": "#F5B454", "brake": "#E0604F"}
    n = 0
    for s in segs:
        owners = s["owners"]
        for k, (p, q) in enumerate(zip(s["points"], s["points"][1:])):
            v = bd.Vector(*q) - bd.Vector(*p)
            if v.length < 1:
                continue
            tube = bd.Solid.make_cylinder(2.0, v.length, bd.Plane(origin=p, z_dir=v)) + bd.Solid.make_sphere(2.0).moved(bd.Location(q))
            tube.label, tube.color = f"cable_{n:03d}", colour[s["kind"]]
            n += 1
            rig.fasten(f"{tube.label}_fix", parts[owners[k]], rig.add(tube))
    assembly = bd.Compound(children=rig.parts, label="daedalus_humanoid_streamlined_cables")
    free(assembly)
    mechanism_state(assembly, "standing")
    for name, q in S.POSES.items():
        mechanism_state(assembly, name, **S.with_linkage(q))
    return assembly


try:                                                      # the cad app, under `cad run`; plain `uv run` only writes the table
    from cad import model
except ImportError:
    def model(f):
        return f


@model
def humanoid_streamlined_cables():
    return draw(segments())


if __name__ == "__main__":
    main()
    if "--draw" in sys.argv:
        humanoid_streamlined_cables()
