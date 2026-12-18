import json
b=json.load(open('engine/sizing/poses/humanoid.realistic.json'))
two=["foot_left","foot_right"]
def both(**v): return {f"{j}_{s}":(-a if s=="right" and j.endswith(("roll","yaw")) else a) for s in("left","right") for j,a in v.items()}
def m(*d):
    o={}
    for x in d: o.update(x)
    return o
add=[("lean_forward_30","Torso 30 deg forward, arms hanging down",m({"waist_pitch":30},both(shoulder_pitch=-30))),
("lean_forward_30_carry","Torso 30 deg forward, forearms level with the payload",m({"waist_pitch":30},both(shoulder_pitch=-30,elbow=-60))),
("lean_forward_20_reach","Torso 20 deg forward, both arms level in front with the payload",m({"waist_pitch":20},both(shoulder_pitch=-70))),
("lean_side_20","Torso 20 deg to the left, arms hanging",{"waist_roll":-20}),
("lean_side_25_carry","Torso 25 deg to the right, carrying",m({"waist_roll":25},both(elbow=-90))),
("side_reach_one_arm","One arm level to the side with the payload, torso upright",{"shoulder_roll_left":74}),
("lean_back_15","Torso 15 deg back",{"waist_pitch":-15}),
("twist_lean","Torso turned 45, leaning 20 forward and 15 sideways",{"waist_yaw":45,"waist_pitch":20,"waist_roll":15}),
("carry_palms_up","Forearms level and turned 90 deg, so the wrist yaw holds the payload",both(elbow=-90,wrist_roll=90)),
("carry_wrist_up","Forearms level, wrists bent up 45",both(elbow=-90,wrist_pitch=-45))]
b["_about"]="humanoid.realistic.json plus leaning and wrist poses for humanoid_streamlined, which has waist roll/pitch and wrist pitch/yaw. "+b["_about"]
b["poses"]+=[{"name":n,"description":d,"contact":two,"q_deg":q} for n,d,q in add]
json.dump(b,open('engine/sizing/poses/humanoid_streamlined.realistic.json','w'),indent=2)
