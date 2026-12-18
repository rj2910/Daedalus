# Streamlined humanoid: hand-off

Updated 18 Dec 2026, 16:45. To continue from any account: check out `wave6/streamlined-humanoid` from `rj2910/Daedalus` and tell
Claude: **"Read handoff/streamlined/HANDOFF.md and continue with Next steps."**

## Rules from the owner
- Plain language, a short progress note every few minutes. Aim: better than any other robot of this size.
- Do not change the existing robots. Shared code changes are additive. Push only to `rj2910/Daedalus`, never to `mkchoithani/Daedalus`.
- No purchases. No paid GPU time without giving the plan and the price and getting a yes.
- Keep this file current: update, commit and push after every finished piece, since the usage limit can stop work without warning.

## Where things are
| What | Where |
|---|---|
| Skeleton CAD, covers (concept only) | `cad/templates/streamlined.py`, `streamlined_concept.py` |
| Spec, simulation model | `spec/drafts/humanoid_streamlined.robot.json`, `sim/humanoid_streamlined/` |
| Decisions and all measured results | `docs/plans/STREAMLINED_HUMANOID_PLAN.md` |
| Walking check | `sim/walk_zmp.py`, gains `sim/walk_zmp_streamlined.json` |
| Check scripts; maker files | run `handoff/streamlined/setup.sh` (then `chk.sh` = clashes, `go2.sh` = spec and motor sizing, `fe*.py` = stress) |
| Screw holes read from the motor files | `handoff/streamlined/maker_holes/` |
| Strength tests and website | separate session, branch `claude/streamlined-strength-pages-256158` (see its own commits) |

## Done
Robot at 44.3 kg, 31 body joints, no clashes in 26 poses, motors at 1.5x or better, main leg and waist parts at 2x or better in stress.

## Half finished
1. **Walking.** One tuning now walks undisturbed at 0.25, 0.50 and 0.67 m/s, but falls at 0.33, 0.80 and 0.90. Pushes: 0.25 m/s 8 of 8 at
   100 N and 7 of 8 at 200 N; 0.50 m/s 8 of 8 and 1 of 8; 0.67 m/s 5 of 8 and 4 of 8; 300 N mostly falls. Recovery steps stay small
   (under 35 mm) and are not shown to help yet. Next: separate tunings for slow and fast walking (`GAITS=.15:.6,.2:.6 uv run sim/walk_zmp.py
   search ...`), chosen by speed. Hip roll reaches its peak torque limit at 0.5 m/s and above.
2. **Finger servos: chosen, not yet fitted.** Feetech **STS3032** (12 pieces). Holding 1 kg in four hooked fingers needs about
   0.15 N.m per finger: STS3032 rated 0.147, stall 0.44; the SCS0009 (the old stand-in) is rated 0.069 and would overheat. Same bus
   family as the wrist servos, metal gears, magnetic encoder, about 20.6 g, but it needs a 6 V supply (wrist servos use 12 V).
   Real shape: body 23 x 12 mm, ears 32 mm long with holes 28 mm apart, 31.9 mm high with the spline. The stand-in is
   23.2 x 12.1 x 25.25 mm without ears, and the palm is only 26 mm wide inside, so the palm must change (about 35 mm thick).
3. **Wrist and neck servo (Feetech STS3250) does NOT match the CAD.** The CAD uses a round cylinder, 35 mm across and 45.2 mm long on
   the joint axis. The real servo is a block: 45.2 x 24.7 mm across the axis and 36.5 mm along it, with the shaft 10 mm from one end
   and 35 mm from the other. Case screws: 4 x M2 on each face (spacing 20.5 mm across), M3 in the shaft. Forearm tube, wrist bracket,
   wrist link and neck bracket must be redrawn around it. Do not order or machine these parts before that.
4. **Bolt holes.** Output side: DONE for all 23 MyActuator motors (`cad/templates/streamlined_bolts.py` and `.json`). No clashes in
   26 poses, motor margins unchanged (knee 1.56x), drilled leg parts 2.4x or better at twice body weight (default mesh, 10 to 19 mm elements, so local stress at
   each hole is not resolved). Arm, waist and crank parts have not been stress-tested with holes.
   **Housing side: MISSING.** No part reaches the screw ring on any motor body; they are only drawn touching round the outside, or not
   held at all (hip yaw, knee, ankle a, waist). Rings to mount on, measured behind the output face: X8 16 x M3 on PCD 88 (3 mm back; the 2D drawing lists
   10 + 2 usable, check), X6 M3 on PCD 72.5 (3 mm), X10 16 x M4 on PCD 116.5 (9.5 mm), X4 6 x M3 on PCD 48 or 49 (3 mm), RH-25 8 x 4.5 mm
   through on PCD 102 (17.5 mm). Watch the mass: the knee is at 1.56x against a limit of 1.5x.

## Next steps, in this order
1. Walking: finish the two tunings, choose by speed, rerun the `test` mode.
2. Merge the strength session's changes to `streamlined.py` (torso mount webs, elbow bracket) BEFORE redrawing the wrist. If an output
   plate changes, run `STREAMLINED_FIND_BOLTS=1 cad run cad/templates/streamlined.py` again.
3. Housing mounts for all 23 motors, with their screw holes.
4. Wrist, neck and palm around the real servos, with screw holes.
5. Then clashes, sizing, stress, rebuild `sim/humanoid_streamlined`, update the plan, `docs/plans/STREAMLINED_ORDER_LIST.md` and the website.

## Not checked by anyone
Real hardware, prices and delivery times, cooling, wiring, bearings, fatigue.
