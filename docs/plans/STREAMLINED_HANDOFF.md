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

## Left
1. Confirm clash check (`tools/streamlined_checks/clashes.sh`) and the last wrist-link and torso stress runs.
2. Stress of the worst-hit parts in a fall.
3. `cad run cad/templates/streamlined.py --spec`, re-run the sizing (motors at or above 1.5x), then `uv run sim/build.py humanoid_streamlined`.
4. Write the results into the plan.
5. Website: spec into `spec/examples/`, GLB in `portal/public/models/`, entry in `portal/src/data/robots.ts`, look at it locally,
   add this branch to `.github/workflows/pages.yml` and to the `github-pages` environment, enable Pages on the fork, check
   https://rj2910.github.io/Daedalus/.

The motor maker's STEP and PDF files are not in the repo (redistribution terms unknown).

**Also asked by the user:** simulation videos of this robot on the site, shown the same way as the earlier robots' videos
(walking with `sim/walk_zmp.py film`, and the falls).
Fall-stress pieces: `tools/streamlined_checks/fallparts.py`, then `CASES=out_fall python3 fe.py`.
