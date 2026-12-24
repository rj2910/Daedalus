# Streamlined humanoid: three open items, analysed (21 Dec 2026)

Covers the knee margin (`HANDOFF.md` next step 1), the ankle push-off cap (open item 1), and the finger drive and servo splines
(next step 3 and open items 2 and 3). Every number here can be rerun:
- `uv run tools/streamlined_checks/knee_margin.py` (sizing engine, about 1 s);
- `python3 tools/streamlined_checks/finger_drive.py`;
- the S1 results in `training/locomotion/results/2026-12-22-humanoid-streamlined-rtx4090-s1/`.

**No CAD file is changed on this branch.** The CAD edits below wait for the owner's yes and for `wave6/assembly-guide`. That
branch changes `cad/templates/streamlined.py` (the waist frame, lines about 643-710) and is still adding mass (46.5 to 47 kg),
so any CAD edit here would go into the same file.

## 1. Knee margin: 1.50x of a 1.5x target

The committed sizing report says 1.503x. Run again on the current overrides, it is **1.501x (right knee, 39.99 N.m of the
X10-200's 60 N.m rated)**. That is the deep squat (knee 90°, ankles at their -40° limit, 1 kg in each hand). The next case
down is standing on one leg with the knee at 30° and the centre of pressure at the heel: 39.39 N.m, 1.523x.

**Mass below the knee does nothing for this margin.** Both worst cases are stance cases, where the knee carries what is
above it. Taking 0.5 kg out of the shins, or putting 1 kg into them, leaves the knee at 1.501x. Mass above the knee costs
about 0.03x per kg. The assembly changes in progress (+0.5 kg) **would take the knee to 1.479x, under the target**, if that mass lands
in the torso, unless mass comes out first.

| Option | Mass, kg | Knee, N.m | Knee margin | CAD? |
|---|---|---|---|---|
| As it is | 48.45 | 39.99 | **1.501** | |
| Shin covers left off (-0.5 kg, below the knee) | 47.95 | 39.99 | 1.500 | |
| Shin 0.5 kg heavier each side (a stronger shin) | 49.45 | 39.99 | 1.501 | |
| Thigh link 20 % lighter (-0.22 kg) | 48.23 | 39.93 | 1.503 | yes |
| Hip roll and hip pitch brackets 20 % lighter (-0.40 kg) | 48.25 | 39.76 | 1.509 | yes |
| Elbow brackets and upper arm links 20 % lighter (-0.33 kg) | 48.28 | 39.78 | 1.508 | yes |
| Battery 0.5 kg lighter (1.4 to 0.9 kg of cells) | 47.95 | 39.37 | 1.524 | spec |
| Cover allowance above the knee halved (-0.75 kg) | 47.70 | 39.33 | 1.526 | allowance |
| Cover allowance above the knee left off (-1.5 kg) | 46.95 | 38.67 | 1.552 | allowance |
| **+0.5 kg in the torso (the assembly changes)** | 48.95 | 40.57 | **1.479** | |
| +1 kg in the torso | 49.45 | 41.16 | 1.458 | |
| No 1 kg payload per hand in any pose | 46.45 | 37.66 | 1.593 | requirement |
| Deep squat leaning 5° further forward (hip pitch -55°) | 48.45 | 39.39 | 1.523 | controller |
| Deep squat left out of the poses | 48.45 | 39.39 | 1.523 | requirement |
| Lean -55° + covers above the knee halved | 47.70 | 38.69 | 1.551 | |
| Lean -55° + covers above the knee halved + battery -0.5 kg | 47.20 | 38.05 | **1.577** | |
| Lean -55° + covers above the knee left off + battery -0.5 kg | 46.45 | 37.35 | 1.606 | |

What this means:
- **Pocketing aluminium parts is not worth it here.** The heaviest machined parts near the knee (thigh link, hip brackets)
  give 0.002x to 0.008x each. They sit close to the leg's line of load.
- **The squat alone can only reach 1.523x.** Leaning 5° further forward in the deep squat (a controller choice, no CAD) puts
  the centre of mass over the knee and takes the squat out of the lead. After that, the single-leg heel case sets 1.523x.
- **The mass that counts is high and heavy:** the 2.0 kg cover allowance (1.5 kg of it above the knee), the 1.4 kg battery and
  the 1 kg per hand of payload.
- **Recommended:** lean -55° in the deep squat, plus half the cover allowance above the knee (lighter covers: thinner shells
  or covers only where they protect), plus 0.5 kg off the battery. Together these give 1.577x and leave room for the
  assembly's +0.5 kg (about 1.55x after it). If the battery has to stay, the lean plus no covers above the knee gives about
  1.55x. Which to give up is the owner's choice: covers, run time or payload.
- **Walking is a separate limit.** In S1 the left knee briefly needs 10.0 rad/s, more than the X10-200's 8.4 rad/s at no load.
  There the shin's mass does matter, because the swing leg has to be accelerated. A lighter shin helps the speed problem but
  not the static margin. Training with `--real-motors` in S2 is the planned fix.

## 2. Ankle push-off cap: software cap, not a stronger shin

**Why it is needed.** The two X8-120 crank motors drive the ankle through the RSU linkage. The pitch moment is about the sum
of the two crank torques: J is about [[0.87, 1.0], [-0.87, 1.0]] (`engine/ankle/rsu.py`). With both at their 105 N.m peak,
pitch is 201-227 N.m, depending on the pose. The stress run at that load gives the shin 0.9x (`STREAMLINED_HUMANOID_PLAN.md`,
"Motor rings finished"). At 52.5 N.m per crank, pitch is at most half of that and the shin about **1.8x**.

**The cap is 52.5 N.m, a fixed torque (owner, 22 Dec).**
- 52.5 was half of the 105 N.m peak used above. MyActuator's X8-120 sheet gives 120 N.m, and the catalog is being corrected to
  that in a separate pull request.
- The cap stays at 52.5 N.m, about 44 % of 120, and does not go up to 60. At 120 N.m, two stalled cranks load the shin harder
  than the 0.9x above (roughly 0.8x), which is why the cap is kept.
The shin's separate 2 g toe case (2.0x at about 118 N.m) agrees.

**What S1 does** (`ankle_cranks.json`, mapped to the cranks through the RSU):

| Ankle | Crank peaks, N.m | Both over the cap at once | Pitch peak, N.m | Share of stall pitch | Shin, about |
|---|---|---|---|---|---|
| Left | 77.0 / 88.2 | 0.01 % of the course, weaker at 1.00x | 104.0 | 0.46-0.52 | 1.75-1.95x |
| Right | 55.3 / 84.7 | never (0.93x at most) | **116.0** | 0.51-0.58 | **1.55-1.75x** |

"Both over the cap" understates the shin load. The right ankle never had both cranks over the cap, yet it reached the higher
pitch moment, because one crank went far over while the other stayed under. The shin carries the pitch moment, so that is
what to watch. `walk_checks.py ankle` now reports it (`shin_load_of_stall_peak`, `shin_fos_est`). S1 stayed above 1.5x, but
only just, and nothing in the controller stops both cranks reaching peak together (a hard push-off, a jump, a fall, a fault).

**Stronger shin (CAD).** To reach 1.5x with both cranks at peak, the shin's stress must drop by 40 % (Z +67 %). To reach the
2.0x the other leg parts have, it must drop by 55 % (Z +120 %). That is about 0.3-0.5 kg per shin. It costs nothing at the
knee's static margin (table above), but:
- it adds mass to the swing leg, where the knee is already over its speed;
- it does not finish the job. At both-crank stall the ankle rings (2.0x at 2 g), the foot, the U-joint cross, the rods and the
  crank pins all see twice their 2 g design load, so the whole lower leg would need reworking for about 4 x body weight;
- it is in `streamlined.py`, which `wave6/assembly-guide` is changing.

**Software cap.**
- Normal walking needs much less: crank 99th percentile 38-44 N.m, sizing requirement 24 N.m per crank, 47 N.m at the ankle.
- With the cap at 52.5 N.m: pitch up to 105-113 N.m (depending on the pose) and roll up to 91 N.m. That is 2.2x and 4.5x the sizing
  requirement (47 and 20 N.m).
- S1 went over the cap for only 0.03-0.35 % of the course.
- It holds the whole lower leg to its design load, adds no mass and needs no CAD.

**Decision: the evidence points to the software cap.** Done on this branch:
- `training/locomotion/motors.py`: `MotorLimits(..., crank_cap_nm=)` caps each ankle crank motor at that torque in N.m,
  pushing and braking, inside the existing crank-motor limits.
  - It is a torque, not a share of the catalog peak, so the peak correction doesn't move it.
  - The first version on this branch used a fraction (0.5). That would have become 60 N.m once the catalog says 120.
- `env.py`: `TaskConfig.ankle_crank_cap_nm` (default 0, no cap, so earlier runs are unchanged). `demand.py` passes it on.
- `train.py`: `--real-motors --ankle-crank-cap-nm 52.5`. The flag needs `--real-motors`, because the cap acts at the crank
  motors. Values under 5 are refused, so the old `--ankle-crank-cap 0.5` form fails loudly instead of capping at 0.5 N.m.
- `walk_checks.py ankle`:
  - The shin load as a share of both cranks at 105 N.m, the load the 0.9x stress result is for, and the estimated shin safety
    factor.
  - "Over the cap" is counted against 52.5 N.m for this robot (`CRANK_CAP_NM`), not against half of the catalog peak.
- Checked on CPU with the streamlined model, cap at 52.5:
  - An asked 300 N.m of pitch comes out as 105.0 N.m.
  - 120 N.m of roll comes out as 91.0 N.m.
  - 80 N.m of pitch passes unchanged.
  - With no cap, it gives 210 N.m.
  - With the catalog's X8-120 peak patched to 120 N.m, the cap still gives 105.0 N.m of pitch; with no cap, 240 N.m.
  - `train.py` refuses `--ankle-crank-cap 0.5`, and refuses the cap without `--real-motors`. A smoke run with
    `--real-motors --ankle-crank-cap-nm 52.5` completes and records `ankle_crank_cap_nm: 52.5` in `run.json`.

Still to do:
- **On the robot:** set each crank motor's current limit in its driver to the current for 52.5 N.m, as a backstop under the
  controller's clip.
- **In simulation:** `sim2sim.py` applies only the joint effort today, not `motors.py`. S2's checks should run with the crank
  limits too.
- A finer cap would limit the pitch moment (the crank sum) and leave each crank free up to peak for roll. It needs its own
  stress case (one crank at peak), so it is left for later.

## 3. Finger drive and servo splines (built 22 Dec 2026)

**Servo outputs.** The hubs and pulleys used to sit on the 25-tooth spline in a plain 6 mm hole, held by an M3 screw. That
holds by friction only: an M3 at full preload, μ 0.15 at about 3 mm radius, gives about 1-3 N.m. The STS3250's peak is 4.9 N.m
and its rated torque 1.57 N.m, so the pulleys would slip at peak.

The first plan was to put the maker's aluminium disc horn on each output and screw our part to it. It does not fit:
- The STS3250 horn (from the maker's files) is Ø19.95, 4.5 mm overall, with 4×M3 on a Ø14 circle. (The earlier note said M2:
  that was wrong.)
- On the wrist and neck the servo's plate sits on the output face. A horn would move each belt plane about 4 mm, which means
  redesigning the wrist.

**Built instead: each hub has an internal 25-tooth spline, held on by a screw down the middle.**
- STS3250: 25 teeth on 5.9 mm, M3. STS3032: 25 teeth on 4.95 mm, M2.3. See `SPLINE` / `spline_cut` / `screw_path` in
  `streamlined.py`.
- The teeth carry the torque and the screw only holds the hub on.
- The teeth are too small to cut with an end mill (module about 0.24). Wire EDM cuts them in aluminium for a few dollars a hole.
  A printed hub would strip.
- Applied to the 8 STS3250 outputs:
  - wrist roll bracket;
  - wrist pitch and yaw drive pulleys, both sides;
  - neck yaw bracket;
  - neck pitch horn, which now carries 3×M2 into the head.
- Also applied to the 8 finger spools.
- The servo models draw their spline at the tooth roots, so the hubs fit them.

**Finger drive, as built** (in `finger_drive()` in `streamlined.py`; numbers from `finger_drive.py`):
- Each finger's STS3032 turns an aluminium spool on its spline: drum radius 3 mm with two flanges, M2.3 from below.
- A closed loop of 0.8 mm braided UHMWPE leaves the drum at two heights and turns down over two MR52 bearings (2×5×2.5) on
  2 mm steel pins. The pins sit in a post on the palm floor.
- The loop goes through slots in the floor and wraps two grooves (radius 6.5 mm) in the proximal phalanx's knuckle, one either
  side, where it is anchored.
- The servo pulls both ways, so there is no return spring. Tension the loop on the spool before the M2.3 goes in.
- PIP and DIP are coupled by two fixed cables in grooves and channels cut in the segments:
  - palm floor → MCP groove r 5 → middle phalanx r 5: PIP = 1.0×MCP;
  - proximal phalanx → PIP groove r 3.75 → distal r 5: DIP = 0.75×PIP.
  This matches the model's `mimic` coupling.
- The cables themselves are not drawn.
- **The thumb's two servos are not connected yet.** The palm has no room left above their shafts for a spool and idlers. That
  needs a layout change of its own.
- Mass: about 30 g a hand (spools, pins, idlers). The sizing does not change at three decimals.

| | Value (drum r 3 mm, MCP groove r 6.5 mm) |
|---|---|
| Reduction, servo travel for the 95° MCP range | 2.17, 206° (the servo turns 360°) |
| Full close, no load | 0.31 s |
| Cable tension at servo peak | 147 N (2.7x on a 400 N line; check the reel's rating) |
| Index fingertip force, rated / peak, open to closed | 2.0-4.0 N / 6.1-12.1 N |
| Thumb tip force, rated / peak (once it is connected) | 3.1 N / 9.3 N |
| 1 kg hook grip (bag handle) | 4.4x on rated: passes |
| Pinch between thumb and index (friction 0.5) | 0.32 kg rated, 0.95 kg peak: **1 kg pinch does not pass** |

The STS3032 is fine for hook and wrap grips but weak for pinching. A 1 kg pinch at rated torque needs about 3× more thumb
torque. A smaller drum can't give that, because 2 mm is about the least a 0.8 mm line will bend round. It would take a geared
thumb drive or a larger thumb servo, which needs room in the palm. This is the fingertip load case the sizing check lacks
(open item 5).

## CAD changes (all in `cad/templates/streamlined.py`): made 22 Dec 2026

**Approved by the owner on 22 Dec 2026**, to be applied once `wave6/assembly-guide` is merged (it was not merged then:
`e870007`, no pull request). **The battery stays at 1.4 kg** (owner, 22 Dec), so its row below is dropped.

Knee with the battery kept, the deep squat leaning to -55° and the assembly's +0.5 kg counted in the torso:

| Covers above the knee | Before the assembly mass | After +0.5 kg |
|---|---|---|
| Halved (-0.75 kg) | 1.551x | 1.526x |
| **Left off (-1.5 kg): chosen by the owner, 22 Dec** | 1.579x | 1.554x |

The hands' new parts (about +0.2 kg, at the palms) take about 0.01x more.

**Covers above the knee are left off** (owner, 22 Dec). The torso, pelvis, head, thigh and arm allowances come out of
`COVERS`, and the shin covers (0.5 kg, below the knee) stay. With the hand parts in, the knee came out at 1.578x (see the result below). The finished-look
covers in `streamlined_concept.py` and the website then show covers the robot will not carry: they need dropping or a
"not fitted" note when the CAD changes go in.

| Change | Where in the file | Mass | Knee | Overlap with `wave6/assembly-guide` |
|---|---|---|---|---|
| Cover allowance above the knee left off (owner, 22 Dec) | `COVERS` (line ~175) | -1.5 kg | +0.05x | same file, other lines |
| ~~Battery 1.4 to 0.9 kg~~ kept, owner 22 Dec | | | | |
| ~~Maker's horn~~ internal 25-tooth spline and retaining screw on 8 STS3250 outputs | `wrist`, `neck_and_head`, `attachments` | ±0 | 0 | same file, other lines |
| Finger drive, four fingers: spools, idlers, grooves, cable passages | `palm_hand`, new `finger_drive()` | about +0.03 kg per hand | 0.000x | same file, other lines |
| Deep squat lean -55° | `engine/sizing/poses/humanoid_streamlined.realistic.json` | | +0.022x | none |

- **Order:** take the mass out (covers, battery) before adding the hands' parts.
- **After the CAD edits:** rebuild `sim/humanoid_streamlined` (`uv run sim/build_fast.py humanoid_streamlined 8`, about 1 h of
  CPU) and rerun the sizing (`handoff/streamlined/setup.sh`, then `go2.sh`).
- **These go on top of `wave6/assembly-guide`** once it is merged, so the 1 h rebuild happens once.

## Result of the CAD changes (22 Dec 2026)

All in `cad/templates/streamlined.py` unless noted:
- `COVERS = {"link_shank": 0.25}`.
- `squat_knee90` hip pitch is set to -55.
- Spline hubs on the servo outputs.
- Finger drive for the four fingers.

Checks:
- **Interference:** none. 235 parts at 25 poses, with `handoff/streamlined/checks/chk.sh`.
  - `chk.sh` used to call the clash check with a fixed document id from another checkout, so it checked a different copy of the
    robot. It now reads the id that `cad run` prints.
- **Sizing (100,000 poses plus the realistic set):** 30 of 30 joints pass. Estimated mass 45.0 kg (46.5 before).
  - Knee: **1.578x** (38.02 N.m). The worst case is now `single_leg_knee30@cop_heel`, no longer the deep squat.
  - Next lowest: wrist pitch 1.714x, wrist yaw 1.733x.
- **Still open:**
  - The thumb drive.
  - Once the assembly guide's fasteners are counted in the torso, the knee is expected near 1.55x.
  - ~~The concept covers on the website (`streamlined_concept.py`) show covers the robot no longer carries.~~ Done 23 Dec: the
    finished look is now the robot as built, coloured by material, with no added covers; its GLB and pose pictures are re-rendered.

### Hip pitch bracket gussets (added 22 Dec at the owner's go, from the perdix finding)

**The problem.** Commit d2fe5a2 (19 Dec) opened the bracket behind the hip roll motor so the motor can slide in. With twice body
weight on the toe, the bracket fell from 3.2x to 2.0x (246 MPa). The peak is where the 8 mm plate meets the motor's front ring,
above the axis. `HANDOFF.md` still said 3.3x, from a run before that commit.

**The fix.** Two gussets (`HIP_RIB` in `streamlined.py`), one above and one below the roll motor, at the front:
- x 18-38 mm, 22 mm out from the plate's face, from 10 to 44 mm off the axis.
- Everything inside the motor's radius is cut away, so the slide-in path stays open. Checked with `tools/assembly/check.py`:
  113 moves, none blocked.

| Toe case, `mountparts.py` + `fe.py` | 8 mm elements | 5 mm elements | Mid-foot |
|---|---|---|---|
| Before (open back) | 2.0x (246 MPa) | 2.0x | 3.3-3.5x |
| With the gussets | **3.3x** (152 MPa) | 2.9x (173 MPa) | 4.8x |

Smaller gussets tried:

| Gusset | Toe case, 8 mm elements |
|---|---|
| 20-36 mm, 18 out | 2.5x |
| 22-34 mm, 12 out | 2.4x |
| 24-34 mm, 8 out | 2.4x |

The chosen size is the smallest of those tried that gets back to the old 3.3x.
- **Cost:** +20 g per bracket (0.228 to 0.248 kg).
- **Knee:** 1.578x to 1.577x; then 1.562x once PR #27 (converter bracket, relay mount) was merged with #18 into main (PR #30).
- **Clash check:** none.
- `tools/assembly/steps.py` now also places the finger spools and idlers, so every part has an assembly step.


## 4. Covers, battery straps, board screws and cable routes (22 Dec 2026)

Branch `claude/build-open-items`. All in `cad/templates/streamlined.py` unless noted.

| Part | What | Mass |
|---|---|---|
| `cover_shank_*` | Shin cover: PA12 printed solid, 2 mm, over the open front of the carbon channel, 1.5 mm clear of it all round. 4 x M3 x 8 into rivet nuts in the channel's flanges | 0.04 kg each (allowance was 0.25) |
| `battery_strap_rear/front` | 20 mm hook-and-loop webbing, 1.2 mm, round battery and tray at x = -27 / +27, through slots at \|y\| 84.4-86.4 (inside the torso's rails at \|y\| > 87.5) and over the tray under the boards | 0.01 kg each |
| `board_spacers` | 8 nylon spacers, 6 x 3 mm, under the computer and the bus adapters' carrier plate. Countersunk M3 x 10 from under the tray for the computer (nut on the board); countersunk M2.5 x 22 through the corner adapters for the bus board (23 Dec, §5) | 0.007 kg |

Why the tray moved: the battery was 0.8 mm above the waist frame and 0.1 mm under the tray, and the computer is 2.7 mm under the
shoulder motors, so a strap had no way round. The old slots (|y| 87-90) sat over the torso's lower rails. Now `TRAY_Z` is 1001.9
(3 mm lower, its grooves with it), the battery's space is 130 x 168 x 33 mm (the 12S1P pack: 22 mm of cells; still 1.4 kg), and the
boards stay where they were on 3 mm spacers.

`COVERS` is now empty. Estimate 44.9 kg (45.3), drawn 41.29 kg (41.18). Knee 1.563x (`knee_margin.py`). Checks: 245 parts, no
interference at 25 poses; `tools/assembly/check.py` 120 moves, none blocked; `access.py` every screw reachable; no new overlaps in the
built pose.

**Cable routes** (`cad/templates/streamlined_cables.py`, writes `portal/src/data/humanoidCables.json`; `cad run ... --draw` shows them on
the robot). Lines from kokalos, feeds and wire sizes ours. Each crossing: radius = motor radius + 6 mm, or 10 x the thickest wire's
diameter; slack = radius x range x 1.2; hip yaw twists along the thigh (100 mm free of 162). 47 cables, 33.6 m to order, 1.62 kg of
wire, inside the 10 % allowance for fasteners, bearings and wiring. The waist's turning joint carries 14 cables with 0.29 m of coil each:
room not checked. Decided 23 Dec (owner): keep the central board; check the coil room when the power board is placed, and switch to a leg power board in the pelvis (leaves 4) if it does not fit.

## 5. Power board, waist cables, board holes, cables and clips, knee recount (23 Dec 2026)

Branch `claude/build-round-2`, the second build round. Everything here is a proposal; nothing is bought or built.

**Power board** (`cad/templates/streamlined.py` `PB_*`, `power_board()`; circuit in `POWER_BOARD.md`):
- A custom board, defined by us: main fuse, pre-charge, the 16 fused feeds of the #40 feed table, brake switch, TVS, and the converters
  (12 V Bel UIQ48T20120 and 6 V Pololu D24V150F6 since 23 Dec, were SQE48T20120 and D42V110F6; computer converter Mean Well RSDW40G-12).
- 176 × 90 mm. It stands upright inside the back panel on five M3 × 6 screws into heat-set inserts in printed bosses, and comes off
  with the panel. 0.25 kg allowed (0.22 kg once the leg board took nine of its fuses, 0.26 kg with the 12 V quarter brick).
- No clashes at 25 poses. Closest parts: the computer 1.2 mm, the shoulder motors 2.4 mm.
- Assembly: a new bench step, "Screw the power board into the back panel"; `check.py` 121 moves, 0 blocked; `access.py` 0 blocked
  screws.
- Mass: estimate 44.9 to 45.2 kg; drawn 41.29 to 41.54 kg. With the brake resistor: 45.3 kg, drawn 41.58 kg. With the leg board and the
  cable drum: 45.4 kg, drawn 41.71 kg, 250 parts. With the torso trim, NVIDIA's computer (0.175 kg, was 0.35 allowed) and the 12 V
  quarter brick (power board 0.26 kg): **45.25 kg**, 250 parts; knee 1.542x (1.495x with the screws above the knee counted twice).
- Owner's decisions from the electrical model (23 Dec), in `POWER_BOARD.md`: a 1.0 Ω (was 1.2 Ω), 50 W brake resistor switched at 52 V, outside the
  back panel (rating pending an S3a fall trace); a pre-charge sequencer; charge to 48.0 V at most; no walking below about 42 V when the
  battery is cold or aged.
- Checks after the sim rebuild (246 parts, 41.539 kg; the same 3 touching pairs as main), against main's model:

  | Check | This branch | Main |
  |---|---|---|
  | Walker (knossos 194cff1, six weights 46.0-47.2 kg) | walk 6/6, pushes 19/24 (79 %) | 6/6, 18/24 |
  | S2 sim2sim | 9/9 walk, 8.93-9.38 m | 9/9 |
  | S3a sim2sim | 9/9 walk, 9.66-10.08 m | 9/9, about 10.07 m |
  | Stand test | all pass, peak 16.1 / 170 N.m | |
  | `pytest sim/tests` | 33 passed | |
  | Consistency, default and `--local-models` | 0 new, 0 stale | |

- Checks again with the leg board, drum and brake resistor (sim rebuilt: 250 parts, 41.708 kg, the same 3 touching pairs):
  walker 6/6 and pushes 18/24 (75 %); S2 9/9, 8.91-9.36 m; S3a 9/9, 9.65-10.06 m; stand all pass (peak 16.2 / 170 N.m); 33 sim
  tests pass; consistency 0 new, 0 stale (default and `--local-models`); validate OK; assembly 125 moves and 0 blocked screws.
  The 25-pose clash check passes except `lean_corner` (the drum: see the waist below).
- Training mass: keep 46.3 kg. The estimate is now 45.25 kg (45.4 with the leg board and drum before the computer's real mass), which leaves 1.05 kg of margin. Earlier, at an estimate of 45.2 kg, so 46.3 still leaves 1.1 kg of margin, and the walker passes at every weight
  from 46.0 to 47.2 kg.

**Waist coil room** (the owner's check, 23 Dec; `tools/streamlined_checks/waist_coil.py`). With the board placed, the room round the
waist motor is a band 54.5 mm tall (z 753 to 807.5), from the motor's cup (r 46 with 2 mm clear) to the pelvis's sides (r 64.5).

| Cables crossing the waist | Wires | Layers | Clock spring in the room | For ±150° |
|---|---|---|---|---|
| Central board (owner, 23 Dec): 14 cables | 25, 108 mm side by side | 3 (12.9 mm) | **43°** | outer wall at r 104 mm, 1.06 m loop: wider than the body |
| Leg board in the pelvis, one 10 AWG pair | 5, 24.5 mm | 1 (5.5 mm) | 101° | r 80 mm, 1.25 m; 10 AWG bends too tight round the motor (46 < 55 mm) |
| Leg board in the pelvis, two 12 AWG pairs | 7, 31.9 mm | 1 (4.6 mm) | 120° | r 78 mm, 1.34 m loop |

A rolling loop needs 92 mm or more between hub and wall; the room has 18.5. **The 14 cables do not fit.** The board has not been
switched. That needs the owner's go.

**Decision: revised 23 Dec.** The central board (the owner's choice of 23 Dec) failed this check. The owner then chose option 1 of the
three put to them: **a leg power board in the pelvis, fed by two 12 AWG pairs, plus a printed cable drum round the waist motor**, keeping
the full ±150°. (The other two options were a pelvis board with waist yaw limited to about ±60°, and the central board with about ±20°.)

Drawn (`streamlined.py` `LB_*`, `leg_board()`, `DRUM_*`, `cable_drum()`, `drum_hub()`; circuit in `POWER_BOARD.md`):
- Leg board on the back of the pelvis: 11 fused feeds (both legs and the waist turning motor), two 12 AWG supply pairs from the central
  board, fused 30 A each there. 0.10 kg. The central board keeps 7 feeds.
- 5 cables cross the waist turn (two 12 AWG pairs and three CAN pairs: the two leg lines and the waist line's last cable): 7 wires,
  31.9 mm side by side, one layer. (The owner's note said 4; it is 5, the same 7 wires as the check above.)
- Drum: hub sleeve r 46.5 (turns with the waist bracket), wall inside r 79 (fixed to the motor's cup), floor z 758 to 760.5, wall top
  z 793.5. Loop 1.40 m: 324° of turn for the 300° needed (`waist_coil.py`). Tightest bend 46.5 mm, at least 10 × 4.6 mm everywhere.
- The routes now run the leg feeds from the leg board, and every cable across the waist turn carries the drum's 1.40 m loop
  (`streamlined_cables.py` `DRUM_*`, `LEG_*`).

Checked in the CAD (`cad model interference`, 25 poses and a grid of waist pitch -30 to 40, roll 0 to 30, yaw 0 / 90 / ±150):
- The leg board: clear at every pose.
- The drum: clear at every yaw, at full pitch alone (-30° and 40°) and at full roll alone (±30°).
- **Before the trim it clashed at the combined forward-and-side lean:** the torso's lower edge (and at the very end the waist ring) came down into the
  drum's wall. Pitch 30° with roll 30°: 47 mm³. 35° with 25°: 67 mm³. 38° with 20°: 40 mm³. 40° with 30° (the `lean_corner` pose):
  594 mm³. Clear: roll up to 25° at 30° of pitch, 20° at 35°, 15° at 38 to 40°.
- The wall cannot be lower: the band needs 31.9 mm and the floor already lies on the cup's foot.

**Decided 23 Dec (owner): trim the torso and the waist frame where they come down onto the drum.** Every pose stays; no joint or
combined-lean limit. (The other options were a combined-lean limit in software and thinner bus cable.) Drawn: `streamlined.py`
`DRUM_CLEAR`, `DRUM_TRIM`, `drum_room()`, `drum_trim()`; the poses from `tools/streamlined_checks/drum_trim.py`.
- How: at each waist pitch and roll of the limits, in 5° steps, the drum's outside and top grown by 2.5 mm (`DRUM_CLEAR`) are cut from the
  torso and the waist frame (ring b is cut out of the frame afterwards, so it is trimmed too). 26 of the 195 poses cut: pitch 25° to 40°
  with roll 15° to 30° each way, and pitch -25° to -30° with roll 25° to 30°. Yaw does not matter: the drum is round about its axis.
- What it takes off: the torso 6.9 cm³ at its four lower corners, **up to 18.7 mm high at the worst corner** (more than the "about 10 mm"
  expected). The waist frame 0.8 cm³ and ring b 0.9 cm³, off the bottom of the hoops at the front, up to 10.1 mm. The back panel: nothing.
- Clearance: the drum's wall grown by 2.0 mm and by 2.4 mm in the CAD (`DRUM_CHECK_MM`): no part touches it at any of 339 poses (the full
  pitch × roll grid at yaw 0, and every corner with pitch 25° or more and roll 20° or more at yaw ±90° and ±150°). Grown by 2.6 mm, only
  the torso's corner (38 mm³) and ring b (9 mm³) touch it, both at pitch 40° with roll 30° (`lean_corner`). **Smallest gap: 2.4 to 2.6 mm.**
- The waist cable count is 5 (two 12 AWG pairs and three CAN pairs, 7 wires), as above.

Strength, before and after the trim (same scripts, same loads):

| Part | Test | Before | After |
|---|---|---|---|
| Waist frame and ring b (`ringparts.py`) | both lean motors at peak, lean / roll | 1.9x / 2.1x | 2.0x / 2.3x |
| Waist frame and ring b, ring b screwed on (`strapparts.py`) | lean / roll | 1.7x / 1.9x | 1.7x / 1.6x: the peak is on the same face before and after, the held screw pad at x 69.3, z 954, 80 mm above the trim: mesh, not the trim |
| Waist frame, a knock from behind (`fallparts.py`) | 1 kN | 24x | 24x |
| Torso, back panel screwed on (`second.py`, fTetWild + CalculiX, peak node) | full reach / peak sideways / peak forward | 6.0x / 2.08x / 4.2x | 5.0x / 1.72x / 3.7x |
| Torso, closed shell (`second.py`) | same | 5.9x / 2.02x / 6.7x | 4.7x / 1.61x / 3.5x |
| Torso, back panel off (`strapparts.py`, the usual mesher) | same | 2.3x / 0.8x / 1.0x | 2.3x / 0.8x / 1.0x (this test has no panel: as before) |

The printed torso keeps above 1.5x everywhere; its forward-lean peak is now at the trimmed front corner (x 69, z 876). The ring holds 2x
on its own test. Torso material PA12-CF at 50 MPa, aluminium 7075-T6 at 503 MPa.

**Board holes** (item 3). From the makers' files: ODrive's datasheet page, and Adafruit's STEP of the 5997 hub
(`vendor/adafruit/`, downloaded 23 Dec with the owner's yes; not in git).

| Board | Pattern (maker) | How it is held (drawn in `streamlined.py`: `BUS_AT`, `BUS_HOLES`, `HUB_HOLES`) |
|---|---|---|
| Bus adapters, 6 (ODrive USB-CAN, 36.14 × 40.16 × 13.65 mm cased) | 25 × 32 mm, M2.5 | 3 × 2 on a 1.5 mm carbon carrier plate over the tray windows, long side along y, centres x 0, ±36.14 and y 26.92, 67.08. The six fill 108.4 × 80.3 mm, so no screw fits between them: the plate's four tray screws are the corner adapters' outer holes, at x ±48.64, y 10.92 and 83.08 (they were at x ±48, y 11 and 83). M2.5 × 22 countersunk from under the tray, through the tray (2.3 mm), spacer (3), plate (1.5) and adapter (13.65), with a thin nut on top. The other 20 holes hold each adapter to the plate (M2.5 × 18, nut under the plate) |
| USB hubs, 2 (Adafruit 5997, 20.32 × 31.59 mm) | 15.24 × 25.4 mm, holes 2.5 mm, 2.54 mm in from the board's edges | On a 3 mm printed deck over the adapters, hub centres x ±30, y 47, M2.5 × 6 into heat-set inserts. The deck is held by four M2.5 × 22 through the middle adapters' holes. The deck is not drawn; the hubs stay inside the drawn bus board box |
| Power board (ours) | 5 × M3, see `POWER_BOARD.md` | drawn |
| Computer (NVIDIA Jetson Orin Nano developer kit) | Carrier 100 × 79 × 1.57 mm; four 2.75 mm corner holes (M2.5) on **92 × 58 mm**, 4 mm in from the side edges, 17 mm from the I/O edge, 4 mm from the far edge; a second pair at 86 mm gives the older 86 × 58 pattern. Kit 103.0 × 90.9 × 34.8 mm with its fan heatsink, 4.9 mm of it under the board; 0.175 kg. Source: NVIDIA's STEP `P3766-P3768SKU4-P3767ENVELOPE.stp` (zip sha256 9f00ff9b…fe1c), checked against the carrier spec SP-11324-001 v1.3, ch. 4 p29 (100.00 × 79.00 mm, 16.70 mm above and 4.30 mm below the board) and p30 (kit 103.00 × 90.50 × 34.77 mm; the STEP's 90.9 is to its plugs' faces) | Drawn: `COMPUTE_HOLES` (x ±46, y -68.11 and -10.11), `COMPUTE_SPACER` 8 mm, M2.5 × 14 countersunk from under the tray; box 103 × 90.9 × 34.8, I/O edge toward -y. **Open: cable room and air** (below) |

**Computer: cable room and air (checked 23 Dec, open).** The kit's I/O edge (DC jack, four USB-A in two stacks, Ethernet, USB-C) is one of
its 103 mm sides, so in the tray it faces either the torso's right side wall (0.5 mm away, as drawn) or the bus adapters (about 3 mm): no
plug fits either way. Its fan draws air from above, and the right shoulder pitch motor is 2.7 mm over the kit's top. The camera ribbons
(two CSI on the far short side) and the 40-pin header (the other short side) have room. Options are with the owner (put to the coordinator
23 Dec): power through the carrier's back-power header and a side-wall window for right-angle USB plugs; a compact carrier for the module;
or moving the bus adapters and hubs upright onto the back panel.

**Decided 23 Dec (owner): layout C, with the bus adapters split (option 1).** Drawn and the default in `streamlined.py` (the switch is
gone). Checked against every part at 25 poses and over the waist's 338-pose lean grid (no clash with any new part), and the assembly
order, screw access and clash checks:
- The kit turns 180° so its I/O edge faces +y, centred at y 0 and 2.5 mm back (x -54..49), clear of the relay coil converter's bracket
  (1.4 mm). Its holes move with it (x -48.5 and 43.5, y -31.44 and 26.56); the tray's front windows stop 7 mm shorter so the front holes
  are in solid plate.
- **Plug room:** 42 mm from the I/O edge (y 45.5) to the rails (y 87.4), z 1012-1042.6, clear once the adapters leave. Right-angle plugs
  fit with about 20 mm for the cable's bend; straight USB-A (about 38 mm body plus the bend) does not, so right-angle plugs are required
  (parts and wiring lists).
- **Fan:** its intake area (78 × 45 mm, x -43.6..34.3, y -35..10) is now wholly between the shoulder motors (their inner faces at y ±37.5),
  so the 2.7 mm gap under the right one is gone. Above it the nearest part is the relay mount, 12.4 mm up over x 11..34; elsewhere open
  to the neck motor. Open area round the intake at 12.4 mm: about 3,050 mm² (its 246 mm edge × 12.4), against its own 3,500 mm².
- **Exhaust (the heatsink's sides):** front 21 mm to the front wall (1.4 mm only under the bracket, y 4..44 above z 1039); back 4.4 mm
  to the power board's low parts; the +y side is the plug edge; the -y side faces the space the adapters may take (option 1 of the
  coordinator's note), now the tray adapters, 9 mm away. Which sides NVIDIA's heatsink blows out of is not in the spec: on the bench
  check list below.
- **IMU:** off the fan, upright on a printed L-bracket (`imu_bracket`, 4 mm walls, heat-set inserts) at the tray's front right corner
  (x 56..66, y -82..-52, z 1010-1040), 2 × countersunk M3 × 6 up through the tray and 2 × M2.5 × 12 through the IMU. Both clear of every part.
- **The bus adapters, split (owner, option 1).** ODrive's datasheet page gives 36.14 × 40.16 × 13.65 mm, 11.8 g, holes 25 × 32 mm M2.5,
  USB-C at one end and CAN (JST-GH 4-pin, 4-way screw terminal) at the other (its pictures); its CAD is an OnShape publication, no STEP.
  - Three (can0 left leg, can1 right leg, can2 waist) stand upright on a 3 mm printed plate (`bus_plate`) on four bosses of the lower
    back panel, below the power board: x -63..-49.4, y -54.5..54.5, z 917-957, USB-C up, CAN down toward the waist. 11 mm of plug
    room each end. The battery passes 11 mm under them, so it comes out to fit or reach them (assembly guide).
  - Three (can3, can4 and the spare can5) stand in the grooves of a printed rack (`bus_rack`) on the tray, x -44..-4, y -87..-45.6,
    z 1006-1042, tied in with two cable ties; USB-C back, CAN forward. The two USB hubs lie flat on the rack in front of them (x 10.5..42).
  - The servo bus board (not drawn) has its space at the tray's front left corner, x 54.5..70, y 50..87, z 1004-1046 (checked clear).
  - Each bus line's cable now starts at its own adapter (`streamlined_cables.py` `LINE_START`): CAN pair 11.1 m, was 11.3.

Confirmed (round 3): ODrive's datasheet page lists the 25 × 32 mm pattern as "M2.5 Clearance", and its CAD picture (can_usb_cad.jpg) shows
the four corner holes counterbored and running down through the clear lid and the black base: through-holes across the 13.65 mm height,
as drawn.

**Bench check list (layout C):**
- Which sides the computer's heatsink blows out of (front 21 mm, back 4.4 mm, -y toward the tray adapters 9 mm, +y the plug edge), and
  its temperature in the closed torso under a full load.
- The fan's intake with the relay mount 12.4 mm above it: the computer's own temperature report at full load.
- The right-angle plugs' fit at the I/O edge with the back closed.
- The panel adapters' cables with the battery back in.

**Cables and clips** (`streamlined_cables.py` `bill()`, on the Build page's connection plan). The rule (ours): a nylon P-clip on M3 each
side of every joint a bundle crosses, a tie every 100 mm of link, bundle = sqrt(Σ OD² / 0.6).

| Item | Count |
|---|---|
| Wire to order (with 10 % spare) | 12 AWG 19.6 m, 14 AWG 4.7 m (with the brake resistor's pair), 16 AWG 0.2 m, 18 AWG 3.6 m |
| Bus cable | CAN pair 11.1 m (each of the three pairs across the waist carries the drum's 1.40 m loop) |
| Servo cable | 3-core 7.0 m |
| P-clips | 6.4 mm 2, 9.5 mm 16, 12.7 mm 12, 15.9 mm 11, 19.1 mm 4: 45, drawn (round 3; none on the waist cross or at the drum's entry) |
| Cable ties | 82 |
| Y splices | 7 |

With the leg board and the drum (revised 23 Dec; 50 cables, 32.2 m with the brake pair in round 3): 49 cables, 32.4 m to order, 1.39 kg of wire. Before (central board): 47 cables,
33.8 m, 1.64 kg; the waist then needed six 31.8 mm P-clips for its 28 mm bundle.

**Knee recount with the assembly fasteners.** The assembly guide draws 658 screws: 1.23 kg of steel, counted from `screws.json`, 0.97 kg
of it above the knee.

| Case | Knee | Set by |
|---|---|---|
| With the trim, NVIDIA's computer and the 12 V quarter brick (23 Dec, last) | **1.542x** | single leg, knee 30°, centre of pressure at the heel |
| +0.98 kg in the torso (double counted), same model | 1.495x, under 1.5x | same |
| With the leg board, drum and brake resistor (23 Dec, revised) | 1.534x | single leg, knee 30°, centre of pressure at the heel |
| +0.98 kg in the torso (double counted), same model | **1.489x, under 1.5x** | same |
| As it is, with the power board only (first commit) | 1.545x | same |
| Each drawn screw at its own part, taken out of the 10 % allowance (no double count) | **1.545x** | same |
| +0.5 kg in the torso (the 22 Dec notes' assembly case) | 1.521x | same |
| +0.97 kg in the torso: every screw above the knee on top of the allowance (double counted) | **1.499x, under 1.5x** | same |

It is near the expected 1.55x and above 1.5x, as long as the screws stay inside the 10 % allowance (3.67 kg). The screws take 1.23 kg
of it (1.25 kg with the leg board and drum) and the wire 1.64 kg (1.39 kg now), which leaves about 1 kg for nuts, inserts, plugs, clips and the parts not yet drawn. **Flag:** if those come
to more, the knee falls under 1.5x. Weigh the hardware as it arrives.

## 6. Round 3: wiring steps and clips, torso corners, brake guard, part figures (23 Dec 2026)

**Wiring.** The assembly guide has a Wiring chapter, one step per cable group: legs through the leg board and drum, waist, arms,
servo bus, computer and USB, stop circuit, brake pair and guard. The cables list's P-clips are drawn (`pclip_*`, nylon, from
`cad/templates/streamlined_clips.json`, which `streamlined_cables.py` writes and `tools/assembly/clipfit.py` places clear of every part):
45, not 48. The waist's pitch and roll axes cross in one small part, so there is no clip on that cross, and the drum's entry holds the
band in place of the clip on the yaw's torso side. No part shares volume at the 25 poses; the lean grid is unchanged. The clips come
out of the 10 % allowance (drawn kind "cable clips"), so the total is unchanged. Tension and slack: checked on the first robot.

**Torso, back panel screwed on, sideways peak (the shoulder at peak torque).** With the panel and torso in one mesh, the mesher
bridges their 0.3 mm gap, in effect gluing the panel's edges: the peak then does not converge (perdix's rerun of 79812a6: 1.34x at
8 mm, 1.67x at 11 mm, 0.91x at 14 mm), and round 2's 1.51x was inflated by it. Judged instead with the panel held 2 mm off the torso
everywhere but its screws (`strapparts.py` torso_screwed_apart; test only, the model keeps 0.3 mm; the test panel is 1.7 mm thinner,
so it leans low), which converges:

| Peak sideways (panel held apart) | 6 mm | 8 mm | 11 mm |
|---|---|---|---|
| 79812a6 (round 2) | – | 0.76x | 0.82x |
| Pads and fillet | 1.03x | 0.92x | 1.00x |
| + five screws per side edge (test) | – | 1.90x | 1.73x |
| + six screws per side edge (test) | – | 2.11x | 1.98x |
| **As drawn: six per side, M3 × 10 into inserts in bosses on the pads** | – | **1.85x** | **1.95x** |
| As drawn, element average / reach sideways | – | 1.97x / 5.4x | 2.17x / 5.7x |

**Governing figure: 1.85x** (as drawn, 8 mm mesh; 1.95x at 11 mm, within 5 %). M3 × 10, not the M3 × 8 first estimated: the panel is 5.1 mm along the screw at the curved corner and the insert hole 6 mm deep, so M3 × 10 gives 4.9 mm of thread in the insert (M3 × 8 would give 2.9 mm).

**Owner, 24 Dec (option A):** the back panel carries load down its side edges. Twelve more M3 × 10 cap-head screws, six per side at
z 902, 928, 954 (below the battery) and 1018, 1056, 1094, on the corner arc 10 mm out from its centre, through the panel (flat seats
for the heads) into brass M3 heat-set inserts in printed bosses on the corner pads. The lower bosses stay 2 mm clear of the waist
cranks' plates; the upper ones clear of the shoulder motors. "Close the back" now has 20 screws. Mass about 15 g (screws and inserts,
our estimate); the knee stays 1.528x. Clear at the 25 poses and on the lean grid; every screw reachable with a key; 132 moves free.

Also in the torso, round 3: pads 6 mm thick inside the side walls round the back corners (z 1010–1106 and 893–962, the lower ones clear
of the waist cranks' swing), and a 3.5 mm fillet along each side edge of the opening, with the panel relieved to match. Tried and
dropped: cutting the opening's side edges square to the wall (0.22x at the loft joint, z 1033; not understood).

**Brake resistor and guard.** Arcol HS100 1R J from Arcol's sheet: four 4.4 mm holes on 35.0 × 37.0 mm (M4 × 6 into the tapped plate),
115 g, 93.2 mm over the terminals, body 65.2 × 47.5 mm, finned body 27.3 mm wide, 24.1 mm high. The printed vented guard (`brake_guard`,
PA12-CF 2.5 mm, slots top, bottom and back) stands 6 mm clear of the resistor all round, on four M3 × 6 into the plate. Clear at the
25 poses and on the lean grid.

**Superseded 24 Dec (owner):** the RECOM RPMGQ12-20 replaces the Bel and is drawn (15.0 mm, 29 g; pins cut to 2.5 mm behind the board; the board's top-right screw moved to z 1040), with a 20 A output fuse, a 13.5 V crowbar and a reserve fan frame for a 6.8 mm 40 mm fan (POWER_BOARD.md). **Other figures (round 3).** Bel UIQ48T20120-NDABG: 62 g and 13.21 mm with its baseplate (Bel's sheet), drawn 13.2 mm. **Every page of that sheet
is stamped end of life** (#60): the 12 V brick is to be replaced, and active candidates are with the owner. The ODrive adapter's
holes go through its case (its datasheet page and CAD picture). Tightening: M4 into metal 4.9 N·m (under Zimmer's 4.95 N·m for 12.9
at friction 0.12; Accu's table gives 5.25); the newer printed parts (IMU bracket, bus plate and rack, guard) now get the insert torque.

Mass 45.41 kg (drawn 41.7 kg). Knee 1.528x (sizing record and knee check agree; 1.505x with +0.5 kg in the torso).
