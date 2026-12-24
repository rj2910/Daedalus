# Streamlined humanoid: hand-off

Updated 19 Dec 2026, 06:20. To continue from any account: check out `main` from `rj2910/Daedalus` and tell
Claude: **"Read handoff/streamlined/HANDOFF.md and continue with Next steps."**

## Rules from the owner
- Plain language, a short progress note every few minutes. Aim: better than any other robot of this size.
- Do not change the existing robots. Shared code changes are additive. Push only to `rj2910/Daedalus`, never to `mkchoithani/Daedalus`.
- No purchases. No paid GPU time without giving the plan and the price and getting a yes.
- Keep this file current: update, commit and push after every finished piece, since the usage limit can stop work without warning.

## Where things are
| What | Where |
|---|---|
| Skeleton CAD; finished look (the same robot, coloured by material) | `cad/templates/streamlined.py`, `streamlined_concept.py` |
| Spec, simulation model | `spec/examples/humanoid_streamlined.robot.json`, `sim/humanoid_streamlined/` |
| Decisions and all measured results | `docs/plans/STREAMLINED_HUMANOID_PLAN.md` |
| Walking check | `sim/walk_zmp.py`, gains `sim/walk_zmp_streamlined.json` |
| Check scripts; maker files | run `handoff/streamlined/setup.sh` (then `chk.sh` = clashes, `go2.sh` = spec and motor sizing, `fe*.py` = stress) |
| Screw holes read from the motor files | `handoff/streamlined/maker_holes/` |
| Strength tests and website | `STRENGTH_AND_PAGES.md` here. Merged 18 Dec (bearings, website). The site deploys from `main` |

## Done
- Robot at 46.4 kg estimated (48.4 kg if every allowance is counted; the motor check uses the higher one), 31 body joints, 163 parts.
- **Motor mounts:** every one of the 23 MyActuator bodies is screwed to a ring in our parts (`housing()` in `streamlined_bolts.py`), and
  the rings and cups have their own screws (`attachments()` in `streamlined.py`, cut by `attach()`). The build stops if a screw misses metal.
- **Wrist and neck** redrawn round the real STS3250 (`STS`, `servo_mount_cut`, `wrist`, `neck_and_head`), screwed on with 4 x M2 each.
- **Palm** 35 mm thick, with ledges and screw holes for six real STS3032 per hand (`palm_hand`). The shared hand in `humanoid.py` is untouched.
- **Idler bearings** on hip roll, knee, shoulder roll and elbow, merged with the hoops and slimmer arm links from this branch.
- No clashes as built and in 25 poses (rechecked after the merge). Before the bearings, in 38 extreme poses the only hits are limb against limb: hand into belly, leg into a
  hanging hand, legs crossed. The controller must avoid those.
- All sized motor joints pass. Tightest: knee 1.562x (1.578x before PR #27's converter bracket and relay mount were merged with #18, 22 Dec), wrist pitch 1.71x, wrist yaw 1.73x (limit 1.5x).
  Rerun 22 Dec after two changes: covers above the knee left off, deep squat leaning to -55°. The estimate is 45.0 kg.
  See `CAD_OPEN_ITEMS.md`.
- Stress, 7075-T6 at yield, rerun on the merged parts: hip yaw cup 4.3x, hip pitch bracket 3.3x (it was 2.0x from 19 Dec, when d2fe5a2 opened its back for the roll motor to slide in, until the front
  gussets of 22 Dec; 2.9x at 5 mm elements), hip yoke 2.2x, shank 3.1x, knee bearing
  pin 2.8x (all at twice body weight on the toe); waist yaw cup 5.2x; at full motor stall: shoulder bracket 2.5x, shoulder bearing pin
  3.6x, shoulder yaw cup 7.2x, elbow bracket 3.3x, elbow bearing pin 3.0x, upper link 2.2x, forearm link 2.2x, wrist bracket 1.6x.
  Not changed by the merge, earlier run: wrist link 2.8x, hand mount 5.8x.
  Scripts: `tools/streamlined_checks/` (`cad run mountparts.py` and `bearingparts.py`, then `CASES=out_mounts python3 fe.py` and
  `CASES=out_bearing python3 fe.py`).

## Battery and power rules (owner, 23 Dec 2026)
- **Battery charge limit: 48.0 V (4.0 V a cell).** Set the charger to this. The 12S P50B pack is 50.4 V when full, but above 48 V the
  X10-200 sheet's note 2 limits the knee to its rated 74 rpm (7.75 rad/s), and S3a's knees reach 8.3 to 8.6 rad/s.
- **Until the cells' resistance is measured, don't walk below about 42 V when the battery is cold or aged.**
- A brake resistor (1.0 Ω since 23 Dec, was 1.2 Ω; switched on at 52 V, on the motor side of the relay) and a pre-charge sequencer are on the power board.
  Their values are in `POWER_BOARD.md`. The brake resistor (owner, 23 Dec, option A) is an Arcol HS100 1R J class on a 170 × 120 mm
  aluminium plate outside the back panel, 0.27 kg with the plate (the smallest plate passing the five-stop 2× rule); its 1 s overload rating is in Arcol's datasheet only (not read).
- Layout C (owner, 23 Dec): the computer turned, plugs to +y with right-angle plugs; three bus adapters on the lower back panel and
  three plus the hubs on a rack on the tray (`CAD_OPEN_ITEMS.md` §5). Estimate 45.3 kg, knee 1.532x.
- Source: the electrical model, `tools/electrical/README.md`, "Results in short".

## Still open
1. Ankle push-off torque needs a cap at 52.5 N.m per crank motor (kept from the earlier half-of-105 figure, about 44 % of the X8-120's 120 N.m peak): both ankle motors stalled together overload the shin (0.9x). The ring pin holes are done.
   Analysed 21 Dec in `CAD_OPEN_ITEMS.md` with the knee margin and the finger drive: software cap chosen, `train.py --real-motors --ankle-crank-cap-nm 52.5`.
2. **Finger drive:** the four fingers are drawn (22 Dec): spool, idlers, grooves and PIP/DIP coupling (see `CAD_OPEN_ITEMS.md` item 3).
   Still to do: the thumb's two servos are not connected, the cables are not drawn, and a 1 kg pinch does not pass.
3. **Servo output:** done 22 Dec. The hubs have an internal 25-tooth spline (wire EDM) and a retaining screw (the maker's horn does not fit).
4. Pulleys are plain cylinders (no teeth), no belt tensioners, sharp inner corners where a cutter needs a radius. **Cable paths:** drawn 22 Dec
   as routes with their slack at every joint (`cad/templates/streamlined_cables.py`, see `ASSEMBLY.md`); clips and clearance are fitted on the first robot.
   **Covers, battery straps, board screws:** drawn 22 Dec (`ASSEMBLY.md`, "Still open"). Estimate 44.9 kg (45.3 before), knee 1.563x.
   **Power board:** defined and drawn 23 Dec (`POWER_BOARD.md`, `CAD_OPEN_ITEMS.md` §5). Estimate 45.2 kg, knee 1.545x. The waist's 14 cables
   do not fit a coil round the waist motor (`tools/streamlined_checks/waist_coil.py`). **Revised 23 Dec (owner):** a leg power board in
   the pelvis, fed by two 12 AWG pairs through a printed cable drum round the waist motor (full ±150°); 5 cables cross the waist.
   **Decided 23 Dec (owner):** the torso's lower corners and the waist frame are trimmed where they came down onto the drum in a combined
   lean (up to 18.7 mm at the torso's worst corner), so every pose stays with at least 2 mm; strength rechecked (`CAD_OPEN_ITEMS.md` §5).
   Brake resistor, pre-charge sequencer, bus adapter and hub holes: 23 Dec. Estimate 45.25 kg with the leg board, drum, trim and NVIDIA's computer; knee 1.542x. The computer: NVIDIA's holes (92 × 58 mm, M2.5), size and mass are drawn (owner's downloads, 23 Dec); its converter is proposed (Mean Well RSDW40G-12, 12 V); its plugs' and fan's room is open (`CAD_OPEN_ITEMS.md` §5).
5. Converters, on the power board (12 V since 24 Dec, owner: RECOM RPMGQ12-20, drawn, with an output fuse and a 13.5 V crowbar and a reserve fan frame; POWER_BOARD.md. Before:) (changed 23 Dec, owner, from the electrical round 2; proposals; the Bel datasheet is read, the others asked for): 12 V Bel UIQ48T20120 (18-75 V in, 20 A; its datasheet, saved 23 Dec, confirms a non-latching hiccup current limit at 22-28 A, retry every 500 ms, UVLO on 17.2 V / off 15.5 V typical, turn-on 100-130 ms, so the stall-onset option 1 condition is met), 6 V Pololu D24V150F6 (15 A), computer Mean Well RSDW40G-12 (12 V, 40 W). **Servo stall rule for theseus:** a finger over 0.8 A for 0.3 s eases to 30 % torque, a wrist or neck servo over 3.0 A for 0.3 s to 40 % (`POWER_BOARD.md`). Everything blocked at once is a fault (owner, 23 Dec): the rule, the 12 V brick's own current limit (it must recover by itself, not latch: to confirm from the datasheet; fallback the Delta backup or a standing torque limit), and **theseus re-homing the 12 V servos after a dropout**. The legs, the stop circuit and the computer are on other supplies and keep running. The sizing check has no fingertip load case.
6. Neck bracket: 3.0x at servo stall and 3.3x for a 100 N knock from the front. For a knock from the side the plate is at about 2x, but the model
   peaks far higher in two points where the servo stand-in is bonded on; not resolved. Printed palm: 10x or better with 2 kg at 2 g.
7. Walking: see below.

<!-- walk -->
**Walking** (simulation, no learning, `sim/walk_zmp.py`; three sets of gains chosen by speed: slow, mid from 0.45 m/s, fast from 0.6). Tuned again
19 Dec on the finished design (rings, bearings, 46.4 kg). Judge changes over several weights (`MASS=46.0` to `47.2`): one run is partly luck.

| Same test at six weights, 46.0 to 47.2 kg | 0.25 m/s | 0.33 m/s | 0.50 m/s | 0.67 m/s |
|---|---|---|---|---|
| Undisturbed, stayed up | 6/6 (old 6/6) | 6/6 (6/6) | 6/6 | 4/6 |
| Slippery floor (grip 0.35), stayed up | 6/6 (6/6) | 6/6 (6/6) | 5/6 | 0/6 |
| Slippery floor, share of the distance covered | 89 % (61 %) | 88 % (77 %) | 75 % | falls |
| Motors at 60 %, stayed up | 6/6 (6/6) | 4/6 (2/6) | 0/6 | 0/6 |
| Pushed 100 N, stayed up | 100 % (100 %) | 94 % (58 %) | 46 % | 27 % |
| Pushed 200 N | 85 % (98 %) | 85 % (31 %) | 19 % | 6 % |
| Pushed 300 N | 69 % (60 %) | 29 % (19 %) | 12 % | 2 % |

Brackets: gains before 19 Dec. 0.80 and 0.90 m/s always fall. Hip pitch (200 N.m) and hip roll (142 N.m) reach peak torque from 0.50 m/s.

**22 Dec: mid and fast gains re-tuned for the rebuilt model (f5e5b5f).** The rebuild (PR #33, more drawn mass, covers above the knee off)
broke the plain 0.50 m/s walk at 46.0 kg with the old gains. `sim/walk_zmp_streamlined.json` now keeps the old slow set and has re-tuned
mid and fast sets (searched at 46.6 kg by the knossos session). Same six weights, rebuilt model, pushes stayed up out of 12 (walks out of 6):

| Gains | Walk 0.25 / 0.33 / 0.50 / 0.67 / 0.80 | 100 N push 0.33 m/s, left / right | 0.50 m/s | 0.67 m/s |
|---|---|---|---|---|
| Before (old model) | 6 / 6 / 6 / 3 / 0 | 11 / 10 | 7 / 4 (46 %) | 2 / 1 |
| Old gains, rebuilt model | 6 / 6 / **5** / 1 / 0 | 8 / 12 | 8 / 4 (50 %) | 1 / 0 |
| **Now** | 6 / 6 / 6 / 2 / 0 | 8 / 12 | 9 / 8 (71 %) | 4 / 2 |

Hip pitch is now 170 N.m and hip roll 157 N.m (the corrected peaks); 0.67 m/s stays weak and 0.80 m/s still falls.
<!-- /walk -->

**Website:** shows the finished look with 16 poses since 18 Dec; code on `main` (it deploys on every
push) and `wave6/streamlined-final-look`. Refresh steps: top of `tools/streamlined_checks/pose_pictures.py` there.

## Next steps, in this order
1. Simulation model, walking, falls and all website clips are done on the 46.4 kg design (19 Dec). The CAD is being changed for assembly on
   `wave6/assembly-guide` (46.5 to 47 kg): when it is final, rebuild (`uv run sim/build_fast.py humanoid_streamlined 8`, about 1 h) and record
   and publish all 18 clips again (`uv run sim/streamlined_clips.py --jobs 4`). The owner said yes to both on 19 Dec. First check the knee margin. The knee has no margin left: take mass out before adding any.
2. Walking faster than 0.67 m/s and harder pushes; the learned policy is the likely way there (needs the owner's yes for GPU cost).
3. Finger drive and servo splines.
4. Website: models, pictures and all 18 clips show the 46.4 kg design (19 Dec).

## Not checked by anyone
Real hardware, prices and delivery times, cooling, bearings, fatigue. The wiring plan is checked against the makers' sheets and
kokalos/theseus where it says so; the rest of it is our proposal, and none of it is wired or tested.
