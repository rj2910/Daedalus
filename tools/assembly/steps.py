"""The order in which the streamlined humanoid goes together, and the way every part moves. One list for the fit check (check.py), the
pictures, the video and the website page, so they cannot disagree.

A move is (parts that travel together, [directions in mm it LEAVES along, in order], parts already in place that it must pass).
"there" lists what is on the bench or the robot at that moment; a part already placed in an earlier step of the same build is found by itself.
Left side only where a part exists twice; the right side is the mirror image."""
import math

TILT = math.radians(16.0)                                                               # the arms lean out as built
DOWN, OUT = (0, math.sin(TILT), -math.cos(TILT)), (0, math.cos(TILT), math.sin(TILT))   # along the arm, across it
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def m(v, k):
    return tuple(a * k for a in v)


def L(*names):
    return [n + "_left" for n in names]


LIFT = 160.0
FLEX = "flexible"                                                                       # a belt: pushed over its pulleys, no path to check
FINGERS = [f"finger_{f}_{p}" for f in ("index", "middle", "ring", "little") for p in ("proximal", "middle", "distal")] + [f"finger_thumb_{p}" for p in ("metacarpal", "proximal", "distal")]
# (unit, moving parts, path out). A unit is a sub-assembly built on the bench; JOIN moves whole units.
MOVES = [
    # ---- foot and shin
    ("shin", L("link_shank"), None),
    ("shin", L("bushing_ankle_a"), [m(Y, -13), m(Z, -80)]), ("shin", L("bushing_ankle_b"), [m(Y, 13), m(Z, -80)]),
    ("shin", L("actuator_ankle_a"), [m(Y, -LIFT)]), ("shin", L("actuator_ankle_b"), [m(Y, LIFT)]),
    ("shin", L("shank_plate"), [m(X, LIFT)]),
    ("shin", L("cover_shank"), [m(X, LIFT)]),                                            # rivet nuts already set in the plate's flanges
    ("shin", L("ankle_crank_a"), [m(Y, LIFT)]), ("shin", L("ankle_crank_b"), [m(Y, -LIFT)]),
    ("foot", L("foot"), None),
    ("foot", L("bushing_ankle_front"), [m(X, -13), m(Z, 80)]), ("foot", L("bushing_ankle_rear"), [m(X, 13), m(Z, 80)]),
    ("foot", L("ankle_cross"), [m(Z, 100)]), ("foot", L("pin_ankle_shaft"), [m(X, LIFT)]), ("foot", L("clip_ankle"), [m(X, -80)]),
    ("shin", "foot", [m(Z, -LIFT)]),
    ("shin", L("pin_ankle_a"), [m(Y, 100)]), ("shin", L("pin_ankle_b"), [m(Y, -100)]),
    ("shin", L("ankle_rod_a"), [m(Y, 100)]), ("shin", L("ankle_rod_b"), [m(Y, -100)]),
    # ---- thigh and hip. The screws into the yaw motor are reached through the empty knee, with a long key.
    ("hip", L("hip_yaw_cup"), None), ("hip", L("actuator_hip_yaw"), [m(Z, LIFT)]), ("hip", L("hip_roll_bracket"), [m(Z, LIFT)]),
    ("thigh", L("link_thigh", "thigh_tube"), None), ("thigh", "hip", [m(Z, LIFT)]),
    ("thigh", L("actuator_knee"), [m(Y, -LIFT)]), ("thigh", L("knee_strap"), [m(Y, -100)]),
    ("thigh", "shin", [m(Z, -260)]), ("thigh", L("bearing_knee"), [m(Y, -100)]), ("thigh", L("pin_knee"), [m(Y, -100)]),
    ("pelvis", ["pelvis"], None),
    ("ring", L("hip_pitch_ring"), None), ("ring", L("actuator_hip_pitch"), [m(Y, -LIFT)]), ("pelvis", "ring", [m(Y, LIFT)]),
    ("pelvis", L("hip_pitch_bracket"), [m(Y, LIFT)]), ("pelvis", L("actuator_hip_roll"), [m(X, -LIFT)]), ("pelvis", L("hip_strap"), [m(X, -100)]),
    ("pelvis", "thigh", [m(Z, -300)]), ("pelvis", L("bearing_hip_roll"), [m(X, -100)]), ("pelvis", L("pin_hip_roll"), [m(X, -100)]), ("pelvis", ["leg_board"], [m(X, -LIFT)]),
    # ---- waist
    ("cup", ["waist_yaw_cup"], None), ("cup", ["actuator_waist_yaw"], [m(Z, -LIFT)]), ("pelvis", "cup", [m(Z, LIFT)]), ("pelvis", ["cable_drum"], [m(Z, LIFT)]), ("pelvis", ["drum_hub"], [m(Z, LIFT)]),
    ("pelvis", ["waist_bracket"], [m(Z, LIFT)]),                                         # bare: its screws lie under the cross
    ("pelvis", ["bushing_waist_front"], [m(X, -13), m(Z, 80)]), ("pelvis", ["bushing_waist_rear"], [m(X, 13), m(Z, 80)]),
    ("pelvis", ["waist_cross"], [m(Z, 100)]), ("pelvis", ["pin_waist_shaft"], [m(X, LIFT)]), ("pelvis", ["clip_waist"], [m(X, -80)]),
    ("frame", ["waist_frame"], None), ("frame", ["bushing_waist_a"], [m(Y, -13), m(Z, -80)]), ("frame", ["bushing_waist_b"], [m(Y, 13), m(Z, -80)]),
    ("frame", ["actuator_waist_a"], [m(Y, -LIFT)]), ("ringb", ["waist_ring_b"], None), ("ringb", ["actuator_waist_b"], [m(Y, LIFT)]),
    ("frame", "ringb", [m(Y, -LIFT)]), ("frame", ["waist_crank_a"], [m(Y, LIFT)]), ("frame", ["waist_crank_b"], [m(Y, -LIFT)]),
    ("pelvis", "frame", [m(Z, LIFT)]), ("pelvis", ["pin_waist_a"], [m(Y, 100)]), ("pelvis", ["pin_waist_b"], [m(Y, -100)]),
    ("pelvis", ["waist_rod_a"], [m(Y, 100)]), ("pelvis", ["waist_rod_b"], [m(Y, -100)]),
    # ---- torso
    ("torso", ["torso"], None),
    ("cbr", ["converter_bracket"], None), ("cbr", ["converter_rail"], [m(Z, 60)]), ("cbr", ["converter_12v"], [m(Z, 80)]),
    ("torso", "cbr", [m(X, -170)]),                                                      # through the open back, before the neck servo
    ("rly", ["relay_mount"], None), ("rly", ["contactor"], [m(Y, 80)]),
    ("torso", "rly", [m(Z, -24), m(X, -200)]),                                           # down under the back panel's upper screw strip, then out
    ("torso", ["actuator_neck_yaw"], [m(Z, -60), m(X, -260)]),
    ("sring", L("shoulder_ring"), None), ("sring", L("actuator_shoulder_pitch"), [m(Y, -LIFT)]), ("torso", "sring", [m(Y, LIFT)]),
    ("pelvis", "torso", [m(Z, 300)]),
    ("tray", ["electronics_tray"], None), ("tray", ["board_spacers"], [m(Z, 80)]),         # board screws go in from under the tray, before the battery
    ("tray", ["bus_rack"], [m(Z, 80)]), ("tray", ["bus_adapter_4", "bus_adapter_5", "bus_adapter_6"], [m(Z, 80)]),   # stood in the rack's grooves
    ("tray", ["usb_hub_1", "usb_hub_2"], [m(Z, 80)]), ("tray", ["compute"], [m(Z, 80)]),
    ("tray", ["imu_bracket"], [m(Z, 80)]), ("tray", ["imu"], [m(X, 80)]),
    ("tray", ["battery"], [m(Z, -80)]), ("tray", ["battery_strap_rear", "battery_strap_front"], FLEX),   # webbing: threaded through the slots, no path
    ("pelvis", "tray", [m(X, -300)]),
    # ---- arm
    ("pelvis", L("shoulder_bracket"), [m(Y, LIFT)]), ("pelvis", L("actuator_shoulder_roll"), [m(X, -LIFT)]), ("pelvis", L("shoulder_strap"), [m(X, -100)]),
    ("elbow", L("elbow_bracket"), None), ("elbow", L("actuator_elbow"), [m(OUT, -LIFT)]), ("elbow", L("elbow_strap"), [m(OUT, -100)]),
    ("scup", L("shoulder_yaw_cup"), None), ("scup", L("actuator_shoulder_yaw"), [m(DOWN, -LIFT)]),
    ("elbow", "scup", [m(DOWN, -LIFT)]), ("elbow", L("link_upper"), [m(DOWN, -LIFT)]),
    ("pelvis", "elbow", [m(DOWN, 260)]), ("pelvis", L("bearing_shoulder_roll"), [m(X, -100)]), ("pelvis", L("pin_shoulder_roll"), [m(X, -100)]),
    # ---- forearm, wrist, hand
    ("fore", L("link_forearm", "forearm_tube"), None), ("fend", L("forearm_end"), None), ("fend", L("actuator_wrist_roll"), [m(DOWN, -100)]),
    ("wrist", L("wrist_bracket"), None), ("wrist", L("actuator_wrist_pitch"), [m(OUT, -3), m(X, -100)]),
    ("wlink", L("wrist_link"), None), ("wlink", L("actuator_wrist_yaw"), [m(X, -100)]),
    ("wrist", "wlink", [m(DOWN, 120)]), ("wrist", L("wrist_pitch_pin"), [m(OUT, -80)]), ("wrist", L("wrist_pitch_pulley", "wrist_pulley_pitch", "wrist_belt_pitch"), [m(OUT, 80)]),
    ("hand", L("palm"), None),
    *[("hand", L(f"pin_finger_idler_{f}_{k}"), [m(OUT, 80)]) for f in ("index", "middle", "ring", "little") for k in "ab"],   # MR52 on its pin
    *[("hand", L("actuator_" + f), [m(OUT, 80)]) for f in
      ("finger_index_mcp", "finger_middle_mcp", "finger_ring_mcp", "finger_little_mcp", "thumb_rotation", "thumb_mcp")],
    *[("hand", L(f"spool_finger_{f}"), [m(OUT, 80)]) for f in ("index", "middle", "ring", "little")],   # on the servo's spline; goes in with it
    ("hand", L("palm_back"), [m(OUT, 80)]), ("hand", L("hand_mount"), [m(DOWN, -80)]), ("hand", L("hand_mount_front"), [m(DOWN, -80)]),
    ("hand", L(*FINGERS), FLEX),                                                         # shown only: how they are held and driven is not designed yet
    ("wrist", "hand", [m(DOWN, 120)]), ("wrist", L("wrist_yaw_pin"), [m(X, 100)]), ("wrist", L("wrist_pulley_yaw"), [m(X, 80)]), ("wrist", L("wrist_belt_yaw"), FLEX),
    ("fend", "wrist", [m(DOWN, 120)]), ("fore", "fend", [m(DOWN, 160)]),
    ("pelvis", "fore", [m(DOWN, 220)]), ("pelvis", L("bearing_elbow"), [m(OUT, -60)]), ("pelvis", L("pin_elbow"), [m(OUT, -60)]),
    # ---- neck and head
    ("pelvis", ["neck_bracket"], [m(Z, 100)]), ("pelvis", ["actuator_neck_pitch"], [m(Y, -80)]), ("pelvis", ["horn_neck_pitch"], [m(Y, 60)]), ("headu", ["head"], None), ("pelvis", "headu", [m(Z, 120)]),
    ("back", ["torso_back"], None), ("back", ["power_board"], [m(X, 60)]), ("back", ["bus_plate"], [m(X, 60)]),            # on the bench: the boards forward,
    ("back", ["bus_adapter_1", "bus_adapter_2", "bus_adapter_3"], [m(X, 60)]),
    ("back", ["brake_plate"], [m(X, -60)]), ("back", ["brake_resistor"], [m(X, -60)]),                                   # the resistor's plate behind
    # ---- wiring (round 3): the P-clips of the cables list (streamlined_clips.json), slipped round their bundles, so no path to check
    ("pelvis", [f"pclip_{j}_left_{e}" for j in ("hip_pitch", "hip_roll", "hip_yaw", "knee") for e in "ab"], FLEX),
    ("pelvis", ["pclip_waist_pitch_a", "pclip_waist_roll_b", "pclip_waist_yaw_b"], FLEX),
    ("pelvis", [f"pclip_{j}_left_{e}" for j in ("shoulder_pitch", "shoulder_roll", "shoulder_yaw", "elbow") for e in "ab"], FLEX),
    ("pelvis", [f"pclip_{j}_left_{e}" for j in ("wrist_roll", "wrist_pitch") for e in "ab"], FLEX), ("pelvis", ["pclip_neck_yaw_a", "pclip_neck_yaw_b"], FLEX),
    ("back", ["brake_guard"], [m(X, -60)]),
    ("pelvis", "back", [m(X, -LIFT)]),
]
