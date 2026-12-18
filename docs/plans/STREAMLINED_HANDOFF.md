# Handoff: strength tests and website for `humanoid_streamlined`

Branch `claude/streamlined-strength-pages-256158` on the fork `rj2910/Daedalus`. Updated after every finished piece.
To continue from another account: check out this branch, read this file, then `STREAMLINED_HUMANOID_PLAN.md`.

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

## Left
1. `uv run sim/build.py humanoid_streamlined` (10 min), then `uv run sim/checks.py humanoid_streamlined`.
2. `uv run sim/fall_test.py sim/humanoid_streamlined/scene.xml out.json`; write the fall table into the plan.
   Stress per 1 kN is in `tools/streamlined_checks/out_fall` (rebuild with `fallparts.py` and `CASES=out_fall python3 fe.py`).
3. Videos: `uv run sim/streamlined_clips.py` writes `portal/public/capabilities/humanoid_streamlined/`; look at them, commit, push.
4. Open https://rj2910.github.io/Daedalus/ and check the robot and the videos load.

The motor maker's STEP and PDF files are not in the repo (redistribution terms unknown).

**Also asked by the user:** simulation videos of this robot on the site, shown the same way as the earlier robots' videos
(walking with `sim/walk_zmp.py film`, and the falls).
Fall-stress pieces: `tools/streamlined_checks/fallparts.py`, then `CASES=out_fall python3 fe.py`.
