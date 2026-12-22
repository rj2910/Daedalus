# Handoff: strength tests and website for `humanoid_streamlined`

Branch `claude/streamlined-strength-pages-256158` on the fork `rj2910/Daedalus`. Updated after every finished piece.
To continue from another account: check out this branch, read this file, then `docs/plans/STREAMLINED_HUMANOID_PLAN.md`.

**Rules:** push to `fork` only, never `origin`. No purchases, no paid GPU. Do not change other robots. The CAD files and the
spec are being changed on `wave6/assembly-guide`: leave them alone here until that branch is merged.

## Done
- Arm, waist and torso stress tests. Scripts: `tools/streamlined_checks/` (`cad run armpart.py`, then `python3 fe.py`).
- CAD fixes in `cad/templates/streamlined.py`: wrist link was three loose pieces (now one); waist frame had no joint to the
  torso (now bolted flanges front and back); elbow bracket walls 4 -> 3 mm.
- Bolt hand calculation: `tools/streamlined_checks/bolts.py`.
- Fall simulation: `uv run sim/fall_test.py sim/humanoid_streamlined/scene.xml out.json`.

- Sizing re-run: all 31 motors pass (`engine/sizing/sizing.py` now understands belt reductions). Knee 1.55x.
- Website: robot is first in the picker; Pages enabled on the fork; this branch may deploy (every push deploys).
- Strength results written into the plan.

- Site is live: https://rj2910.github.io/Daedalus/design (new robot first).

- Simulation model rebuilt with the fixed parts; its checks pass; final fall results are in the plan.

- 17 videos recorded, checked and published.

- Merged `wave6/streamlined-humanoid` (motor rings, screw holes, wrist and neck around the real servo).
- Idler bearings drawn and stress-tested on hip roll, knee, shoulder roll and elbow (plan, last section; `tools/streamlined_checks/bearingparts.py`).
- Website shows the **finished look** (covers on) by default, with "Frame only", 16 poses and a picture gallery. Covers and poses come from
  `cad/templates/streamlined_concept.py`. **After any change to the frame, refresh them:** the three commands at the top of
  `tools/streamlined_checks/pose_pictures.py`. The covers are a design preview: no clearance, wall thickness or fixings checked.

- Motor rings finished: dowel pin holes, and stronger knee ring, shin and waist frame (plan, last section; `ringparts.py`). All at about 2x.

## Next
1. Walking gains tuned again on 19 Dec (results in `HANDOFF.md`); 18 clips on the website, the new one is a walk with a sideways push.
2. Cap ankle push-off torque at 52.5 N·m per crank motor in the controller (an absolute figure, kept from half of the old 105 N·m peak; about 44 % of the X8-120's 120 N·m): both ankle motors stalled together would overload the shin.
3. Check the carbon shin channel's screwed joint. Wrist bracket is at 1.6x at servo stall.
4. The knee is at 1.562x of a 1.5x target (Daedalus main 6bc34b4, 22 Dec; it was 1.503x before the covers above the knee came off): take mass out before adding any.

Done in the other session and merged: wrist, hand mount and neck redrawn round the real STS3250 and stress-tested. The full list of open work is in
`HANDOFF.md`; this file is newer on the motor rings.
