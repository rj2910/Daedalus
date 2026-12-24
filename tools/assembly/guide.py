"""The customer's assembly guide: which moves of steps.py make up each step, what to say, where to look from.
guide() checks that every move is used once, adds the screws of each step (screws.json) and returns plain data."""
import json, math, sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from steps import MOVES

HERE = Path(__file__).resolve().parent
STANDARD = (6, 8, 10, 12, 14, 16, 18, 20, 22, 25, 30, 35, 40, 45, 50, 55)
KEY = {(2.5, False): 2, (3, False): 2.5, (4, False): 3, (5, False): 4, (2.5, True): 1.5, (3, True): 2, (5, True): 3}                  # hexagon key, mm (cap head / countersunk)
# N.m. Into metal: 75 % of a 12.9 screw's proof load, dry (as in tools/streamlined_checks/bolts.py); countersunk M3 is held lower by its small socket.
TORQUE = {(2.5, False): 0.8, (3, False): 2.0, (4, False): 5.0, (5, False): 10.0, (2.5, True): 0.6, (3, True): 1.5, (5, True): 6.0}
PLASTIC = 0.6                                              # M2.5 and M3 into the printed parts' threaded inserts
SOFT = {"shank_plate": 1.0, "board_spacers": 0.5}          # M3 into rivet nuts in carbon; M3 nut on a circuit board over a nylon spacer
PRINTED = ("torso", "palm_", "converter_bracket", "relay_mount", "drum_hub", "cable_drum")

F, B, R_, L_, T_, U_ = "front", "back", "right", "left", "top", "under"
# (chapter, title, first part of each move in order (or unit name), view (azimuth from the front towards the robot's left, elevation), text, check, times)
STEPS = [
 ("Legs", "Press in the ankle bushings", ["link_shank", "bushing_ankle_a", "bushing_ankle_b"], (50, 15), "Press a plain bushing into each side of the ankle fork at the bottom of the shin frame, from the inside, until its collar sits flat.", "Both collars face each other and sit flat.", 2),
 ("Legs", "Fit the two ankle motors", ["actuator_ankle_a", "actuator_ankle_b"], (115, 15), "Slide the upper motor in from the inner side and the lower one from the outer side. Line up the two round pins, then put in the countersunk screws from the output side.", "Both motors sit flat on their rings. Screw heads are flush.", 2),
 ("Legs", "Screw on the shin plate and its cover", ["shank_plate", "cover_shank"], (40, 12), "Set the carbon shin plate against the front of the frame and fasten it with eight screws. Tighten crosswise. Then push the printed shin cover over the open front of the plate and screw it on with four M3 screws, two each side, into the rivet nuts already set in the plate's flanges.", "No gap between plate and frame. The cover sits flat and does not rattle.", 2),
 ("Legs", "Add the ankle cranks", ["ankle_crank_a", "ankle_crank_b"], (150, 18), "Turn both motor outputs to zero, then screw one crank to each output so that both arms point straight back.", "Both arms are level and point to the heel.", 2),
 ("Legs", "Build the ankle joint on the foot", ["foot", "bushing_ankle_front", "bushing_ankle_rear", "ankle_cross", "pin_ankle_shaft", "clip_ankle"], (40, 28), "Press the two bushings into the foot's lugs. Drop the cross between them, slide the hollow steel shaft through from the front and snap the clip on behind. Lock the shaft with the M4 set screw in the cross.", "The cross rocks freely, with no play.", 2),
 ("Legs", "Join foot and shin", ["foot*", "pin_ankle_a", "pin_ankle_b"], (55, 12), "Bring the foot up into the ankle fork. Screw one steel pin into the cross from each side, with thread lock, until its head stops.", "The foot tips up and down and side to side without scraping.", 2),
 ("Legs", "Clip in the ankle rods", ["ankle_rod_a", "ankle_rod_b"], (150, 14), "Connect each crank to the ball on the heel with its rod: the long rod on the outer side, the short one on the inner side.", "With both cranks level, the foot is level too.", 2),
 ("Legs", "Prepare the hip turning motor", ["hip_yaw_cup", "actuator_hip_yaw", "hip_roll_bracket"], (50, 22), "Lower the motor into its cup from above and screw it in from below. Then set the hip bracket on top and fasten the cup's feet with four M5 screws.", "The motor's plugs are free and point the same way.", 2),
 ("Legs", "Screw the thigh to the hip motor", ["link_thigh", "hip*"], (35, -14), "The carbon thigh tube comes already bonded to its metal ends. Hold the hip unit on top and put in the screws from below, through the empty knee, with a long 3 mm key (at least 150 mm).", "Do this before the knee motor goes in: afterwards the screws cannot be reached.", 2),
 ("Legs", "Fit the knee motor and its strap", ["actuator_knee", "knee_strap"], (-60, 15), "Slide the knee motor in from the inner side and screw it in from the outer side. Then close the back of the motor with the strap.", "The strap does not touch the motor: you can pass a sheet of paper between them.", 2),
 ("Legs", "Hang the shin on the knee", ["shin*", "bearing_knee", "pin_knee"], (-55, 10), "Push the shin up over the motor and screw its outer arm to the motor's output. On the inner side, press the bearing into the arm, then screw the steel pin through it into the strap, with thread lock.", "The knee swings freely through its whole range.", 2),
 ("Pelvis and hips", "Fit the hip swing motors", ["pelvis", "hip_pitch_ring", "actuator_hip_pitch", "ring*"], (60, 14), "Screw each motor to its ring on the bench. Slide one into each side of the pelvis and fasten the ring with eight screws around the rim.", "Plugs line up with the window at the back of the pelvis.", 1),
 ("Pelvis and hips", "Add the hip brackets", ["hip_pitch_bracket"], (65, 12), "Screw a bracket to each motor's output. These screws sit behind the next motor, so use thread lock and check each one twice.", "All screws tightened and marked with paint.", 1),
 ("Pelvis and hips", "Fit the hip side motors and straps", ["actuator_hip_roll", "hip_strap"], (135, 16), "Slide each motor in from behind and screw it in from the front. Close it from behind with the strap: two M5 screws outside, two M4 inside.", "The plugs come out above and below the strap.", 1),
 ("Pelvis and hips", "Hang the legs", ["thigh*", "bearing_hip_roll", "pin_hip_roll"], (135, 10), "Support the pelvis on a stand. Lift each leg from below over its motor and screw the front arm to the output. Press the bearing in behind and screw in the steel pin. Two people: each leg weighs almost 9 kg.", "Both legs swing freely out and back.", 1),
 ("Pelvis and hips", "Fit the leg power board", ["leg_board"], (-160, 10), "Behind the pelvis: hold the leg power board with its parts facing the pelvis, slide a 46 mm spacer tube over each of its four M3 × 55 screws and screw them into the pelvis's rear wall. Connect the ten leg feeds and the waist turning motor's feed to its pads (the connection plan). The two supply pairs come later, down through the waist drum.", "The board stands square on all four tubes. No feed wire is tight when the legs swing.", 1),
 ("Waist", "Fit the waist turning motor", ["waist_yaw_cup", "actuator_waist_yaw", "cup*"], (45, 20), "Push the motor into its cup from below and screw it in from above. Stand the cup on the pelvis and fasten its four corners.", "The cup sits flat on the pelvis.", 1),
 ("Waist", "Fit the cable drum", ["cable_drum", "drum_hub"], (45, 25), "Lay the drum on the cup's foot, its slot to the back, and fasten it with four countersunk M3 screws. Lower the hub sleeve over the motor's cup, its two tabs to the sides. Lay the cable band in the drum: the two 12 AWG supply pairs and the three bus pairs side by side, in one layer, wound once round the hub and out through the slot to the leg board. Turn the waist to the middle of its range before clamping the band's inner end to the hub.", "With the waist turned 150 degrees each way, the band neither pulls tight on the hub nor jams against the wall.", 1),
 ("Waist", "Add the waist bracket", ["waist_bracket"], (140, 28), "Screw the bracket to the motor's output, with the two ball posts to the back. Then fasten the drum's hub to it with two M3 × 25 down through the bracket into the hub's inserts.", "Do this before the cross goes in: it covers the screws.", 1),
 ("Waist", "Build the waist joint", ["bushing_waist_front", "bushing_waist_rear", "waist_cross", "pin_waist_shaft", "clip_waist"], (45, 26), "Press in the two bushings, drop in the cross, slide the steel shaft through from the front and snap the clip on behind. Lock it with the set screw.", "The cross rocks freely, with no play.", 1),
 ("Waist", "Start the waist frame", ["waist_frame", "bushing_waist_a", "bushing_waist_b", "actuator_waist_a"], (-60, 18), "Press the two bushings into the frame. Slide the first motor in from the open side, through to its ring on the robot's left, and screw it in from outside.", "Bushing collars face each other.", 1),
 ("Waist", "Close the frame with the second motor", ["waist_ring_b", "actuator_waist_b", "ringb*"], (-55, 18), "Screw the second motor to the loose ring on the bench. Press two 5 x 16 mm steel pins into the frame. Slide motor and ring in together, over the pins, and fasten with one M5 and two M4 screws.", "The two motors sit back to back with a 2 mm gap.", 1),
 ("Waist", "Add the waist cranks", ["waist_crank_a", "waist_crank_b"], (150, 18), "With both motors at zero, screw on the cranks so that their arms point straight back.", "Both arms are level.", 1),
 ("Waist", "Set the frame on the waist joint", ["frame*", "pin_waist_a", "pin_waist_b"], (60, 14), "Lower the frame over the cross. Screw in one steel pin from each side, with thread lock.", "The frame tips in all directions without scraping.", 1),
 ("Waist", "Clip in the waist rods", ["waist_rod_a", "waist_rod_b"], (145, 12), "Connect each crank to the ball post below it.", "With both cranks level, the frame is level.", 1),
 ("Torso", "Fit the converter bracket and relay mount", ["torso", "converter_bracket", "converter_rail", "converter_12v", "cbr*", "relay_mount", "contactor", "rly*"], (150, 20), "On the bench: screw the DIN rail to the bracket and clip the 12 V converter onto it, wired first, as its terminals cannot be reached in the chest. Screw the motor relay to the end wall of its mount from outside, studs to the robot's left, and fit its cable lugs pointing up. Then reach in through the open back: hold the bracket against the front wall and screw it on from outside, and push the relay mount up under the top plate and screw it on from above.", "The bracket sits flat on the front wall and the mount flat under the top plate. The lugs point up, clear of the shoulder motor openings.", 1),
 ("Torso", "Fit the neck servo", ["actuator_neck_yaw"], (160, -12), "Reach in through the open back, push the servo up against the roof and screw it in from above with four M2 screws.", "The shaft stands in the middle of the hole.", 1),
 ("Torso", "Fit the shoulder motors", ["shoulder_ring", "actuator_shoulder_pitch", "sring*"], (55, 16), "Screw each motor to its ring on the bench, push it into the side of the torso and fasten the ring with eight countersunk screws. The torso is printed: tighten these gently.", "The ring is flush with the torso's wall.", 1),
 ("Torso", "Lower the torso onto the waist", ["torso*"], (50, 14), "Lower the torso over the waist frame. Fasten it with six screws at the front and four at the back.", "Start all ten screws by hand before tightening any.", 1),
 ("Torso", "Load the electronics tray", ["electronics_tray", "board_spacers", "bus_rack", "bus_adapter_4", "usb_hub_1", "compute", "imu_bracket", "imu", "battery", "battery_strap_rear"], (140, 28), "On the bench, solder a short USB-C cable to each USB hub. Screw the printed bus rack (four countersunk M3 × 6) and the IMU bracket (two) up through the tray from below into their heat-set inserts, and push the computer's four countersunk M2.5 × 14 up through it. Put an 8 mm nylon spacer on each computer screw (its underside parts need 4.9 mm), lay the computer (NVIDIA Orin Nano developer kit) over them with its plug edge toward the robot's left, and fasten it with M2.5 nylon-insert nuts. Plug the right-angle cables into the computer now: there is no room for straight plugs. Stand the three tray bus adapters in the rack's grooves, USB-C toward the back, and tie them in with two cable ties through the rack's slots; screw the two hubs flat on the rack in front of them. Screw the motion sensor upright to its bracket with two M2.5 × 12. Then hold the battery under the tray and pull the two hook-and-loop straps round battery and tray: through the slots beside the battery, over the tray under the computer and the rack. Leave the battery unplugged.", "Straps tight and lying flat; the battery cannot slide. The adapters stand straight in their grooves. Board screw heads are flush under the tray.", 1),
 ("Torso", "Slide the tray into the torso", ["tray*"], (155, 18), "Slide the tray into the grooves from behind until it stops.", "It slides without force and does not touch the shoulder motors.", 1),
 ("Arms", "Add the shoulder brackets", ["shoulder_bracket"], (55, 14), "Screw a bracket to each shoulder motor's output. The next motor covers these screws, so use thread lock and check each one twice.", "All screws tightened and marked with paint.", 1),
 ("Arms", "Fit the shoulder side motors and straps", ["actuator_shoulder_roll", "shoulder_strap"], (135, 14), "Slide each motor in from behind and screw it in from the front. Close it from behind with the strap.", "The strap does not touch the motor.", 1),
 ("Arms", "Build the elbow", ["elbow_bracket", "actuator_elbow", "elbow_strap"], (-60, 16), "Slide the elbow motor into its bracket from the inner side and screw it in from the outer side. Close it with the strap and four countersunk screws.", "Screw heads are flush: the forearm passes close over them.", 2),
 ("Arms", "Add the upper-arm turning motor", ["shoulder_yaw_cup", "actuator_shoulder_yaw", "scup*", "link_upper"], (50, 12), "Push the motor into its cup and screw it in. Screw the elbow to its output with a short key, then fasten the upper link to the cup's feet.", "The elbow turns freely under the cup.", 2),
 ("Arms", "Hang the upper arms", ["elbow*", "bearing_shoulder_roll", "pin_shoulder_roll"], (130, 10), "Push each arm up over its shoulder motor and screw the front arm to the output. Press in the bearing from behind and screw in the steel pin.", "The arm swings out to the side freely.", 1),
 ("Forearms and hands", "Fit the wrist turning servo", ["link_forearm", "forearm_end", "actuator_wrist_roll"], (40, 18), "Screw the servo to the forearm's end plate with four M2 screws. The carbon forearm tube comes already bonded to its upper end; set it aside.", "The shaft points down, out of the plate.", 2),
 ("Forearms and hands", "Fit the two wrist servos", ["wrist_bracket", "actuator_wrist_pitch", "wrist_link", "actuator_wrist_yaw"], (140, 12), "Slide one servo into the wrist bracket from behind, then 3 mm sideways onto its plate. Screw the other servo to the wrist link. Four M2 screws each.", "Set both servos to their middle position first.", 2),
 ("Forearms and hands", "Join the wrist", ["wlink*", "wrist_pitch_pin", "wrist_pitch_pulley"], (60, 12), "Hold the link between the bracket's arms. Push in the pin from the inner side. From the outer side, push in the large pulley together with its belt and the small pulley on the servo.", "The link swings freely. The belt gives 2 to 3 mm when pressed.", 2),
 ("Forearms and hands", "Put the servos in the palm", ["palm", *[f"pin_finger_idler_{f}_{k}" for f in ("index", "middle", "ring", "little") for k in "ab"], "actuator_finger_index_mcp", "actuator_finger_middle_mcp", "actuator_finger_ring_mcp", "actuator_finger_little_mcp", "actuator_thumb_rotation", "actuator_thumb_mcp", *[f"spool_finger_{f}" for f in ("index", "middle", "ring", "little")]], (65, 14), "Push the eight small idler pins, each with its bearing, into the post on the palm floor. Lay the six small servos into their pockets in the open palm: their ears drop into slots, so they need no screws. The four finger spools sit on their servos' shafts; the finger cables are not designed yet.", "All six lie flush. Cables run out at the wrist.", 2),
 ("Forearms and hands", "Close the palm", ["palm_back", "hand_mount", "hand_mount_front", "finger_index_proximal"], (60, 16), "Close the palm with four long M2.5 screws. Screw the two wrist feet on top. The fingers are shown in place only: how they are held and driven is still being designed.", "No cable is trapped between the halves.", 2),
 ("Forearms and hands", "Join hand and wrist", ["hand*", "wrist_yaw_pin", "wrist_pulley_yaw", "wrist_belt_yaw"], (40, 10), "Lay the belt over the hand's pulley. Bring the hand up to the wrist link, slide the axle through from the front, then fit the small pulley and the belt.", "The hand swings side to side. The belt gives 2 to 3 mm when pressed.", 2),
 ("Forearms and hands", "Close the forearm", ["wrist*", "fend*"], (45, 10), "Screw the wrist to the servo's shaft. Slide the whole unit up into the forearm tube and fasten it with four screws through the tube.", "Pull the servo cables through first.", 2),
 ("Forearms and hands", "Hang the forearms", ["fore*", "bearing_elbow", "pin_elbow"], (-40, 8), "Push each forearm up over the elbow motor and screw the outer arm to the output. On the inner side, press in the bearing and screw in the steel pin. Swing the upper arm out for room.", "The elbow bends freely through its whole range.", 1),
 ("Head and closing", "Fit the neck and head", ["neck_bracket", "actuator_neck_pitch", "horn_neck_pitch", "head", "headu*"], (50, 14), "Push the neck bracket onto the neck servo's shaft. Screw the second servo to it, press the round horn onto its shaft, then lower the head over it and screw the head to the horn.", "The head nods and turns freely.", 1),
 ("Head and closing", "Screw the power board, the bus adapters and the brake resistor to the back panel", ["torso_back", "power_board", "bus_plate", "bus_adapter_1", "brake_plate", "brake_resistor"], (25, 12), "On the bench, lay the back panel face down. Set the power board on the five bosses inside it, parts facing up, and fasten it with five M3 × 6 cap-head screws into the heat-set inserts. Fit the seven branch fuses and the main fuse. Screw the three panel bus adapters to their printed plate (four M2.5 × 16 each, nuts behind the plate), USB-C at the top, and the plate to the four bosses below the board with four M3 × 6. Plug a right-angle USB-C cable into the top of each and its CAN cable into the bottom now. Turn the panel over: smear thermal compound on the brake resistor's base and screw it to its aluminium plate (four M3 × 8 into the tapped holes), then screw the plate to the panel through its four 6 mm spacers with four M3 × 12. Pass the resistor's two wires in through the holes in the plate and panel and solder them to the board's brake pads. Fit its vented guard.", "The board sits flat on all five bosses. Every fuse is pushed fully home. The resistor sits flat on its plate, and the plate stands 6 mm off the panel all round.", 1),
 ("Head and closing", "Close the back", ["back*"], (150, 14), "Take the battery out first: unstrap it and lift it out from behind, as the three panel bus adapters pass 11 mm under it. Hold the panel behind the torso and connect the power board: the five arm and waist feeds, the two leg-board supply pairs, the converter leads and the relay leads, then the battery lead last. Route the panel adapters\u2019 USB cables up to the hubs on the tray and their CAN cables down to the waist. Put the battery back and strap it, then close the back with eight screws. The torso is printed: tighten gently. The back panel carries load: never switch the robot on without it.", "All eight screws are in, and the robot hangs from a safety line before it is switched on.", 1),
]
EXTRA = {"Screw the thigh to the hip motor": dict(glass=["thigh_tube", "link_thigh"])}                            # drawn see-through
for _t in ("Fit the neck servo", "Fit the wrist turning servo"): EXTRA[_t] = dict(note="4 x M2, supplied with the servo")
for _t in ("Build the ankle joint on the foot", "Build the waist joint"): EXTRA[_t] = dict(note="1 x M4 set screw")
for _t in ("Join foot and shin", "Set the frame on the waist joint"): EXTRA[_t] = dict(note="2 screw-in steel pins")
EXTRA["Close the frame with the second motor"] = dict(note="2 steel pins, 5 x 16 mm")
EXTRA["Load the electronics tray"] = dict(note="4 M2.5 nylon-insert nuts, 4 nylon spacers 5 x 8 mm, 2 hook-and-loop straps 20 x 450 mm, 2 cable ties; 2 USB-C cables soldered to the hubs")
EXTRA["Fit the converter bracket and relay mount"] = dict(note="Button head M3: 2 x 12, 3 x 10, 2 x 8; 7 M3 nuts; 2 x M4 x 8 countersunk")
EXTRA["Fit the neck and head"] = dict(note="M2 servo and horn screws, supplied with the servo")
EXTRA["Fit the two wrist servos"] = dict(note="8 x M2, supplied with the servos")
TWO_SIDED = ("pelvis", "torso")                            # units on which the right side's twin goes in at the same time


def guide():
    units, k, out, made_twice = {}, 0, [], {}
    by_pair = defaultdict(list)
    for s in json.loads((HERE / "screws.json").read_text()):
        by_pair[(s["under"], s["thread"])].append(s)
    side = lambda n: n.replace("_left", "_right")
    for chapter, title, names, view, text, check, times in STEPS:
        moves, screws, made = [], [], set()
        base = None
        for nm in names:
            unit, what, path = MOVES[k]
            # a unit's bare first part may be listed a little later than the unit it joins: look ahead among the next moves
            first = what + "*" if isinstance(what, str) else what[0].replace("_left", "")
            assert first == nm, f"step '{title}': expected {nm}, steps.py has {first} (move {k})"
            parts = units.pop(what) if isinstance(what, str) else list(what)
            have = units.setdefault(unit, [])
            twin = unit in TWO_SIDED
            both = parts + ([side(p) for p in parts if "_left" in p] if twin else [])
            both = list(dict.fromkeys(both))
            here = []
            for a in both:
                for b in have + both:
                    for q in {(a, b), (b, a)}:
                        if q not in by_pair: continue
                        found = by_pair.pop(q)
                        if times == 1 and made_twice.get((q[0].replace("_right", "_left"), q[1].replace("_right", "_left"))): continue      # the right side's twin: already screwed together on the bench
                        made_twice[q] = times == 2; here += found
            moves.append(dict(unit=unit, parts=both, path=None if path in (None, "flexible") else [list(v) for v in path], there=list(have), screws=here))
            units[unit] = have + both
            screws += here; k += 1
        out.append(dict(chapter=chapter, title=title, view=view, text=text, check=check, times=times, moves=moves, screws=screw_list(screws), **EXTRA.get(title, {})))
    assert k == len(MOVES), f"{len(MOVES) - k} moves are in no step, next: {MOVES[k]}"
    left = {p: len(v) for p, v in by_pair.items() if "_right" not in p[0] + p[1]}
    assert not left, f"screws in no step: {left}"
    return out


def screw_list(screws):
    c = Counter()
    for s in screws:
        want = s["grip"] + s["deep"]; n = max([x for x in STANDARD if x <= want + 0.01], default=STANDARD[0])
        plastic = s["thread"].startswith(PRINTED) or next((v for k, v in SOFT.items() if s["thread"].startswith(k)), False)
        c[(s["size"], n, s["csk"], plastic)] += 1
    return [dict(size=f"M{z:g} x {n}", head="countersunk" if csk else "cap head", count=q, key=KEY[(z, csk)], torque=(PLASTIC if pl is True else pl) if pl else TORQUE[(z, csk)]) for (z, n, csk, pl), q in sorted(c.items())]


if __name__ == "__main__":
    g = guide()
    for i, s in enumerate(g, 1): print(i, s["title"], "|", ", ".join(f"{q['count']} {q['size']} {q['head']} {q['torque']}" for q in s["screws"]), "| x", s["times"])
