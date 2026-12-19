# Streamlined humanoid: hand-off

Updated 18 Dec 2026, 17:20. To continue from any account: check out `wave6/streamlined-humanoid` from `rj2910/Daedalus` and tell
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
| Spec, simulation model | `spec/examples/humanoid_streamlined.robot.json`, `sim/humanoid_streamlined/` |
| Decisions and all measured results | `docs/plans/STREAMLINED_HUMANOID_PLAN.md` |
| Walking check | `sim/walk_zmp.py`, gains `sim/walk_zmp_streamlined.json` |
| Check scripts; maker files | run `handoff/streamlined/setup.sh` (then `chk.sh` = clashes, `go2.sh` = spec and motor sizing, `fe*.py` = stress) |
| Screw holes read from the motor files | `handoff/streamlined/maker_holes/` |
| Strength tests and website | separate session, branch `claude/streamlined-strength-pages-256158` (see its own commits) |

## Done
- Robot at 45.4 kg estimated (47.4 kg if every allowance is counted; the motor check uses the higher one), 31 body joints, 155 parts.
- **Motor mounts:** every one of the 23 MyActuator bodies is screwed to a ring in our parts (`housing()` in `streamlined_bolts.py`), and
  the rings and cups have their own screws (`attachments()` in `streamlined.py`, cut by `attach()`). The build stops if a screw misses metal.
- **Wrist and neck** redrawn round the real STS3250 (`STS`, `servo_mount_cut`, `wrist`, `neck_and_head`), screwed on with 4 x M2 each.
- **Palm** 35 mm thick, with ledges and screw holes for six real STS3032 per hand (`palm_hand`). The shared hand in `humanoid.py` is untouched.
- No clashes as built and in 25 poses. In 38 extreme poses the only hits are limb against limb: hand into belly, leg into a
  hanging hand, legs crossed. The controller must avoid those.
- All 31 sized motor joints pass. Tightest: knee 1.52x, wrist pitch 1.72x, wrist yaw 1.74x, hip roll 1.76x (limit 1.5x).
- Stress, 7075-T6 at yield: hip yaw cup 4.3x, hip pitch bracket 2.1x, hip yoke 2.4x, thigh 2.9x, shank 3.0x (all at twice body
  weight on the toe); waist yaw cup 5.2x; at full motor stall: shoulder bracket 2.2x, shoulder yaw cup 7.2x, elbow bracket 3.3x,
  wrist bracket 1.6x, wrist link 2.8x, hand mount 5.8x, upper link 2.5x, forearm link 1.6x.
  Scripts: `tools/streamlined_checks/` (`cad run mountparts.py`, then `CASES=out_mounts python3 fe.py`; `armpart.py` for the two links).

## Still open
1. **Idler bearings for the shoulder roll and elbow forks are needed but not drawn.** Without them the upper link and the
   forearm link drop to 0.9x at motor stall. The figures above assume they are there. Knee and hip roll have one in the same way.
2. **Finger drive is not designed.** The servos sit in the palm; the tendons and pulleys to the fingers do not exist yet.
3. **Servo output:** the hubs and pulleys have a plain hole and an M3 screw. They need the 25-tooth spline or the maker's horn.
4. Pulleys are plain cylinders (no teeth), no belt tensioners, no cable paths, sharp inner corners where a cutter needs a radius.
5. The STS3032 needs 6 V, the wrist servos 12 V. Neither supply is in the CAD. The sizing check has no fingertip load case.
6. Neck bracket: 3.0x at servo stall and 3.3x for a 100 N knock from the front. For a knock from the side the plate is at about 2x, but the model
   peaks far higher in two points where the servo stand-in is bonded on; not resolved. Printed palm: 10x or better with 2 kg at 2 g.
7. Walking: see below.

<!-- walk -->
**Walking** (simulation, no learning, `sim/walk_zmp.py`; two sets of gains chosen by speed, the fast one from 0.6 m/s). Measured at
45.4 kg with the model that has the motor mounts and new wrists, but NOT the idler bearings (46 kg, on the other branch).
- Walks undisturbed at 0.25, 0.33, 0.50 and 0.67 m/s; falls at 0.80 and 0.90.
- Slippery floor (grip 0.35): fine to 0.50, falls at 0.67. Motors at 60 %: fine to 0.33, falls at 0.50 and 0.67.
- Stayed up when pushed with 100 / 200 / 300 N, of 8: 0.25 m/s 8, 6, 4; 0.33 m/s 5, 0, 0; 0.50 m/s 5, 2, 1; 0.67 m/s 4, 2, 0.
- Recovery steps show no clear gain: 0.25 m/s at 200 N is 6 of 8 with them and 3 of 4 without (sideways pushes only).
- Hip pitch (200 N.m) and hip roll (142 N.m) reach their peak torque at 0.50 m/s and above.
<!-- /walk -->

**Website:** shows the finished look with 16 poses since 18 Dec; code on `claude/streamlined-strength-pages-256158` (it deploys on every
push) and `wave6/streamlined-final-look`. Refresh steps: top of `tools/streamlined_checks/pose_pictures.py` there.

## Next steps, in this order
1. Idler bearings (item 1): being drawn by the session "Strength tests and GitHub Pages site" on `claude/streamlined-strength-pages-256158`,
   so do not draw them here. After merging its branch: rerun clashes, sizing (knee is at 1.52x, limit 1.5x) and the two arm stress cases.
2. Walking faster than 0.67 m/s and harder pushes; the learned policy is the likely way there (needs the owner's yes for GPU cost).
3. Finger drive and servo splines.
4. Refresh the website's model and spec from this branch (session "Strength tests and GitHub Pages site").

## Not checked by anyone
Real hardware, prices and delivery times, cooling, wiring, bearings, fatigue.
