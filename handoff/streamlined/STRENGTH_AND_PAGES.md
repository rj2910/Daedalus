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

- Site is live: https://rj2910.github.io/Daedalus/design (new robot first, no videos yet).
- 17 video clips pass in a trial on the previous simulation model, not rendered yet.

## Half done
- `uv run sim/build.py humanoid_streamlined` is running with the fixed parts (about 20 min); its output is not committed.
- Fall numbers so far are from the previous model. Findings: upper arm link, printed torso, pelvis barrel and head do not survive an
  uncontrolled fall. The text goes into the plan once the final run is in.

## Next
1. `uv run sim/checks.py humanoid_streamlined`, `uv run sim/fall_test.py sim/humanoid_streamlined/scene.xml out.json`; fall section into the plan.
2. `uv run sim/streamlined_clips.py`, look at the clips, commit, push (every push to this branch deploys).
3. Check robot and videos on the live page.

## Do not touch here
The other session redraws the wrist, hand mount and neck: the real STS3250 is a 45.2 x 24.7 x 36.5 mm block with its shaft 10 mm from one
end, not a 35 mm cylinder. No edits from this branch to `wrist()`, `hand_mount()` or `neck_and_head()`. The wrist and hand-mount stress
results in the plan are for the old shapes and must be repeated after the redraw.

The motor maker's STEP and PDF files are not in the repo (redistribution terms unknown).

**Also asked by the user:** simulation videos of this robot on the site, shown the same way as the earlier robots' videos
(walking with `sim/walk_zmp.py film`, and the falls).
Fall-stress pieces: `tools/streamlined_checks/fallparts.py`, then `CASES=out_fall python3 fe.py`.
