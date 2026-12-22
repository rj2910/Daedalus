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
"Motor rings finished"). At half of peak per crank (52.5 N.m), pitch is at most half of that and the shin about **1.8x**.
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
- With the cap at 0.5: pitch up to 105-113 N.m (depending on the pose) and roll up to 91 N.m. That is 2.2x and 4.5x the sizing
  requirement (47 and 20 N.m).
- S1 went over the cap for only 0.03-0.35 % of the course.
- It holds the whole lower leg to its design load, adds no mass and needs no CAD.

**Decision: the evidence points to the software cap.** Done on this branch:
- `training/locomotion/motors.py`: `MotorLimits(..., crank_cap=)` caps each ankle crank motor at that fraction of its catalog
  peak, pushing and braking, inside the existing crank-motor limits.
- `env.py`: `TaskConfig.ankle_crank_cap` (default 1.0, so earlier runs are unchanged). `demand.py` passes it on.
- `train.py`: `--ankle-crank-cap 0.5`, which needs `--real-motors` (the cap acts at the crank motors). S2 runs with
  `--real-motors --ankle-crank-cap 0.5`.
- `walk_checks.py ankle`: the shin load as a share of the stall pitch moment, and the estimated shin safety factor.
- Checked on CPU with the streamlined model: at 0.5, an asked 300 N.m of pitch comes out as 105.0 N.m, 120 N.m of roll as
  91.0 N.m, and 80 N.m of pitch passes unchanged. The default 1.0 still gives 210 N.m.

Still to do:
- **On the robot:** set each crank motor's current limit in its driver to the current for 52.5 N.m, as a backstop under the
  controller's clip.
- **In simulation:** `sim2sim.py` applies only the joint effort today, not `motors.py`. S2's checks should run with the crank
  limits too.
- A finer cap would limit the pitch moment (the crank sum) and leave each crank free up to peak for roll. It needs its own
  stress case (one crank at peak), so it is left for later.

## 3. Finger drive and servo splines (plan, waits for the yes)

**Servo outputs today.** The hubs and pulleys sit on the 25-tooth spline in a plain 6 mm hole, held by an M3 screw. That holds
by friction only: an M3 at full preload, μ 0.15 at about 3 mm radius, gives about 1-3 N.m. The STS3250's peak is 4.9 N.m and
its rated torque 1.57 N.m, so the pulleys would slip at peak. A 25-tooth spline on 5.9 mm (module about 0.24) cannot be
machined in aluminium without broaching or EDM, and printed teeth that small strip. **Plan: use the maker's 25-tooth aluminium
disc horn on every servo output, and screw our hub or pulley to it.**
- Four M2 on the horn's hole circle carry about 175 N each at 4.9 N.m. Assuming a 14 mm circle (to be measured), that is far
  under an M2's shear strength.
- The outputs: wrist roll bracket hub, wrist pitch and yaw drive pulleys (2 each), neck yaw bracket, and the neck pitch horn.
  That is 8 STS3250 outputs, plus the 12 STS3032 finger spools below.
- The horn's sizes (diameter, thickness, hole circle, hole size) must come from the maker's drawing or a measured horn. None
  are invented here.

**Finger drive** (open item 2; numbers from `finger_drive.py`):
- Each of the six STS3032 per hand turns a spool, radius 4 mm, on its horn.
- A closed cable loop (flexor and extensor, so no return spring) of 0.8 mm braided UHMWPE runs over two redirect idlers
  (MR63-size bearings on 3 mm pins in the palm). The idlers turn it from the spool's plane to run down through the knuckle.
- The loop ends on a pulley, radius 6.5 mm, on the proximal phalanx (the most the 16 mm finger takes).
- PIP and DIP follow through fixed cross cables over pulleys sized 1.0 and 0.75: the coupling the model already uses
  (`FINGER_RATIO`, the MJCF `mimic`).
- A screw anchor on the proximal phalanx tensions the loop. The thumb uses the same parts.

| | Value |
|---|---|
| Reduction, servo travel for the 95° MCP range | 1.62, 154° (the servo turns 360°) |
| Full close, no load | 0.23 s |
| Cable tension at servo peak | 110 N (3.6x on a 400 N line; check the reel's rating) |
| Index fingertip force, rated / peak, open to closed | 1.5-3.0 N / 4.6-9.1 N |
| Thumb tip force, rated / peak | 2.3 N / 7.0 N |
| 1 kg hook grip (bag handle) | 3.3x on rated: passes |
| Pinch between thumb and index (friction 0.5) | 0.24 kg rated, 0.71 kg peak: **1 kg pinch does not pass** |

The STS3032 is fine for hook and wrap grips but weak for pinching. A 1 kg pinch needs about 1.4x more thumb torque. The pulleys
cannot give it, because the finger's thickness limits the MCP pulley. It would take a geared thumb drive or a larger thumb
servo, which needs room in the palm. This is the fingertip load case the sizing check lacks (open item 5).

## CAD changes proposed (all in `cad/templates/streamlined.py`, none made yet)

**Approved by the owner on 22 Dec 2026**, to be applied once `wave6/assembly-guide` is merged (it was not merged then:
`e870007`, no pull request). **The battery stays at 1.4 kg** (owner, 22 Dec), so its row below is dropped.

Knee with the battery kept, the deep squat leaning to -55° and the assembly's +0.5 kg counted in the torso:

| Covers above the knee | Before the assembly mass | After +0.5 kg |
|---|---|---|
| Halved (-0.75 kg) | 1.551x | 1.526x |
| **Left off (-1.5 kg): chosen by the owner, 22 Dec** | 1.579x | 1.554x |

The hands' new parts (about +0.2 kg, at the palms) take about 0.01x more.

**Covers above the knee are left off** (owner, 22 Dec). The torso, pelvis, head, thigh and arm allowances come out of
`COVERS`, and the shin covers (0.5 kg, below the knee) stay. The knee should end near 1.54x with the hand parts in. The finished-look
covers in `streamlined_concept.py` and the website then show covers the robot will not carry: they need dropping or a
"not fitted" note when the CAD changes go in.

| Change | Where in the file | Mass | Knee | Overlap with `wave6/assembly-guide` |
|---|---|---|---|---|
| Cover allowance above the knee left off (owner, 22 Dec) | `COVERS` (line ~175) | -1.5 kg | +0.05x | same file, other lines |
| ~~Battery 1.4 to 0.9 kg~~ kept, owner 22 Dec | | | | |
| Maker's horn on 8 STS3250 outputs | `wrist`, `neck_and_head`, `attachments` (lines ~727-1040) | about +0.03 kg | -0.001x | same file, other lines |
| Finger drive: spools, idlers, MCP and coupling pulleys, cable paths, anchors | `palm_hand`, `finger_servo` (lines ~806-850), new parts | about +0.1 kg per hand | -0.006x | same file, other lines |
| Deep squat lean -55° | `engine/sizing/poses/humanoid_streamlined.realistic.json` | | +0.022x | none |

- **Order:** take the mass out (covers, battery) before adding the hands' parts.
- **After the CAD edits:** rebuild `sim/humanoid_streamlined` (`uv run sim/build_fast.py humanoid_streamlined 8`, about 1 h of
  CPU) and rerun the sizing (`handoff/streamlined/setup.sh`, then `go2.sh`).
- **These go on top of `wave6/assembly-guide`** once it is merged, so the 1 h rebuild happens once.

## Hand-over: CAD changes in progress (22 Dec 2026)

`wave6/assembly-guide` is merged (#21, `d4f0a6b`) and merged into this branch. The owner said "Start the CAD changes", all in `cad/templates/streamlined.py`
unless noted. Done so far: none. To do, in this order:
1. `COVERS`: drop the allowances above the knee (torso, pelvis, head, link_thigh, link_upper, link_forearm). Keep link_shank.
2. `engine/sizing/poses/humanoid_streamlined.realistic.json`: in `squat_knee90`, set hip pitch to -55 on both sides.
3. Horns on the 8 STS3250 outputs: wrist roll hub, wrist pitch and yaw drive pulleys, neck yaw, neck pitch. Take the horn's sizes from the maker's
   files in `.claude/worktrees/streamlined/vendor/feetech/` (STEP and spec PDFs) and do not invent them.
4. Finger drive in `palm_hand`, adding parts only. `humanoid.py` is shared and stays untouched.
5. Run `cad run cad/templates/streamlined.py --spec`, the clash check (`setup.sh`, then `chk.sh`) and the sizing (`go2.sh`). Then rebuild with
   `uv run sim/build_fast.py humanoid_streamlined 8` (about 1 h on CPU, approved). Then the clips, and update `HANDOFF.md`.
