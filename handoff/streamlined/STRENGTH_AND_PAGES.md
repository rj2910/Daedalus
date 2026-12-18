# Handoff: strength tests and website for `humanoid_streamlined`

Branch `claude/streamlined-strength-pages-256158` on the fork `rj2910/Daedalus`. Updated after every finished piece.
To continue from another account: check out this branch, read this file, then `docs/plans/STREAMLINED_HUMANOID_PLAN.md`.

**Rules:** push to `fork` only, never `origin`. No purchases, no paid GPU. Do not change other robots. Do not edit
`sim/walk_zmp.py` or `sim/walk_zmp_streamlined.json` (another session tunes them on `wave6/streamlined-humanoid`).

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

## Next
1. Pockets in the mounting rings for the motors' 2 mm locating pins; strength of the rings and their screws.
2. Repeat the wrist, hand mount and neck stress runs on the redrawn parts.
3. Rebuild the simulation model (about 25 min), repeat checks and falls, record the 17 clips again (`sim/streamlined_clips.py`).
4. The knee is at 1.505x of a 1.5x target: take mass out before adding any.

## Do not touch here
The other session redraws the wrist, hand mount and neck: the real STS3250 is a 45.2 x 24.7 x 36.5 mm block with its shaft 10 mm from one
end, not a 35 mm cylinder. No edits from this branch to `wrist()`, `hand_mount()` or `neck_and_head()`. The wrist and hand-mount stress
results in the plan are for the old shapes and must be repeated after the redraw.

The motor maker's STEP and PDF files are not in the repo (redistribution terms unknown).

**Also asked by the user:** simulation videos of this robot on the site, shown the same way as the earlier robots' videos
(walking with `sim/walk_zmp.py film`, and the falls).
Fall-stress pieces: `tools/streamlined_checks/fallparts.py`, then `CASES=out_fall python3 fe.py`.
