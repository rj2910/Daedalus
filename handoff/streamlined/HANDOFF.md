# Streamlined humanoid: hand-off

Updated 18 Dec 2026, 16:15. To continue from any account: check out `wave6/streamlined-humanoid` from `rj2910/Daedalus` and tell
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
1. **Walking.** Works at 0.25 m/s; the old controller fell at 0.42 m/s and above and its recovery steps made it fall. `walk_zmp.py` is
   rewritten (steps react only to what differs from the undisturbed gait). Gains are still being searched; the full `test` mode has not
   produced a result yet, so nothing about faster walking is proven.
2. **Finger servos: chosen, not yet fitted.** Feetech **STS3032** (12 pieces). Holding 1 kg in four hooked fingers needs about
   0.15 N.m per finger: STS3032 rated 0.147, stall 0.44; the SCS0009 (the old stand-in) is rated 0.069 and would overheat. Same bus
   family as the wrist servos, metal gears, magnetic encoder, about 20.6 g, but it needs a 6 V supply (wrist servos use 12 V).
   Real shape: body 23 x 12 mm, ears 32 mm long with holes 28 mm apart, 31.9 mm high with the spline. The stand-in is
   23.2 x 12.1 x 25.25 mm without ears, and the palm is only 26 mm wide inside, so the palm must change (about 35 mm thick).
3. **Wrist and neck servo (Feetech STS3250) does NOT match the CAD.** The CAD uses a round cylinder, 35 mm across and 45.2 mm long on
   the joint axis. The real servo is a block: 45.2 x 24.7 mm across the axis and 36.5 mm along it, with the shaft 10 mm from one end
   and 35 mm from the other. Case screws: 4 x M2 on each face (spacing 20.5 mm across), M3 in the shaft. Forearm tube, wrist bracket,
   wrist link and neck bracket must be redrawn around it. Do not order or machine these parts before that.
4. **Bolt holes: none of the metal parts has them yet.** Patterns are read for RH-25, X10-200, X4-36-L and X6-60; the X8-120 file gave
   no plain holes on the axis tried (its axis is offset by about -0.1, 0.5 mm: rerun `holes.py ... z -0.13,0.5`). Next: choose the
   output and housing pattern for each motor, check it against the maker's drawing, cut the holes, recheck clashes and strength.

## Next steps, in this order
1. Run the walking test: `uv run sim/walk_zmp.py test sim/humanoid_streamlined/scene.xml sim/walk_zmp_streamlined.json`.
2. Merge the strength session's changes to `streamlined.py` (torso mount webs, wrist link) BEFORE redrawing the wrist.
3. Bolt holes, best as a separate file that cuts them into the finished parts, so it does not collide with other edits.
4. Wrist, neck and palm around the real servos; then clashes, sizing, stress, and rebuild `sim/humanoid_streamlined`.
5. Add STS3032 to the design and write the order list; update the plan and the website.

## Not checked by anyone
Real hardware, prices and delivery times, cooling, wiring, bearings, fatigue.
