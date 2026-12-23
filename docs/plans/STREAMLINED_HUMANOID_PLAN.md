# Plan: a streamlined humanoid for Daedalus (`humanoid_streamlined`)

Written 2026-12-18 against `feat/portal-ui` @ 8717627 (what GitHub Pages deploys) and `wave5/dynamic-legs` @ daaffd2 (the latest branch). Nothing has been built or pushed.

**Goal:** a new robot with the proportions and covered look of the Unitree G1 in the reference picture. It is Daedalus's own CAD, with an aluminium structure and printed covers. Existing robots do not change.

![Daedalus today beside the G1](comparison.png)

## 1. Why today's robot looks different

| Measured from the simulation models | Daedalus parallel-ankle | Unitree G1 | RoboParty RP1 |
|---|---|---|---|
| Height | 1418 mm | 1323 mm | 1321 mm |
| Hip joint order, from the body down | yaw, roll, pitch | pitch, roll, yaw | pitch, roll, yaw |
| Pelvis width | 368 mm | 136 mm | not measured |
| Torso width | 387 mm (from the CAD rule) | 215 mm | not measured |
| Arm line from centre | 247 mm | 147 mm | not measured |
| Hip pitch axis height | 584 mm | 690 mm | 724 mm |
| Hip pitch axis to knee, vertical | 200 mm | 337 mm | 355 mm |
| Knee to ankle, vertical | 331 mm | 300 mm | 305 mm |
| Mass of one leg in simulation | 10.7 kg | 7.2 kg | not measured |

One choice causes most of it:

1. `cad/templates/biped.py` puts the **hip yaw motors first**, standing upright in the pelvis: 124 mm diameter, 110 mm either side of centre. The pelvis becomes 368 mm wide.
2. `layout()` in `cad/templates/humanoid.py` keeps the hanging arms outside the pelvis's turning circle. That pushes the arms out to 247 mm.
3. `layout()` then widens the torso to reach the shoulders: 387 mm.
4. The stacked hip uses up height, so the thigh is only 200 mm.

Two more causes:

- **No outer body.** Motors are plain cylinders, and links are boxes and plates. The G1's links are shaped housings that contain the motors.
- **Large motors.** Sizing asks for 1.5x margin on *continuous* torque, which led to RH-25 knees (110 x 89.5 mm).

Adding covers alone would not fix it: they would wrap a 387 mm torso and 200 mm thighs.

**Wave 5 does not fix this.** It shortens the shank to 275 mm for running and jumping, and keeps the same hip order, `HIP_Y` = 110 mm, torso and arms. Its CAD (phase 3) has not started, so decide on the hip before starting it.

## 2. Materials

| Robot | Structure | Covers | Carbon fibre | Source |
|---|---|---|---|---|
| Unitree G1 | Aluminium, many parts machined from billet | Aluminium and engineering plastic | Some manuals and resellers claim it; Unitree's page and the teardown coverage found do not mention it | [Unitree](https://www.unitree.com/robocup), [teardown](https://humanoid.guide/unitree-g1-teardown-reveals-actuator-and-cooling-tradeoffs/) |
| RoboParty RP1 | CNC 6061 aluminium; 7075-T6 at the foot; some 1045 steel | Painted ABS, resin and PC; PU pads | None listed in the CNC and 3D-print BOMs | [RP1_hardware](https://github.com/Roboparty/RP1_hardware) |
| RoboParty RPO (Roboto Origin) | CNC metal, black anodised (so almost certainly aluminium; the BOM does not name the alloy) | Separate shell files, for static display only | None listed | [roboto_origin](https://github.com/Roboparty/roboto_origin) |
| Asimov 1 | CNC 7075 aluminium, 316L steel | MJF PA12 nylon (3D-printed) | None listed | [asimov-1](https://github.com/asimovinc/asimov-1) |
| Berkeley Humanoid Lite | 3D-printed | 3D-printed | None mentioned in its README | [repo](https://github.com/HybridRobotics/berkeley-humanoid-lite) |
| Daedalus today | 3D-printed PA12-CF (nylon with chopped carbon fibre) | None | Only as filler in the filament | `spec/examples/` |

The full-size robots use **metal where load passes and plastic where it only has to look right**. Daedalus should do the same:

- **6061-T6, CNC:** hip brackets, motor mounts, thigh and shank spines, knee and ankle forks, shoulder brackets, waist.
- **7075-T6:** ankle and foot parts.
- **Printed PA12 or ABS, sanded and painted silver:** chest, thigh, shin, arm and head covers. They carry no load and come off with screws.
- **Carbon-fibre plate or tube:** optional, for flat or straight parts such as forearm tubes.

To keep prototypes cheap, print the structural parts in PA12-CF first for fit checks, then machine them.

## 3. Options

| Option | Result | Catch |
|---|---|---|
| A. Covers on the current robot | Smoother, still wide and short-legged | Does not match the picture |
| **B. New Daedalus robot on a new branch (recommended)** | The picture's proportions, your own design, existing sizing, simulation and portal reused | New hip, legs, torso and arms; walking must be retrained |
| C. Start from RoboParty RP1 | Closest open hardware: 1.32 m, same hip order, full CAD and BOM | CERN-OHL-W-2.0: changes to their files stay under that licence. Heavier: 41 kg in simulation |
| D. Start from Asimov 1 | Complete open robot: 1.2 m, 35 kg; $20,000 kit | CERN-OHL-S-2.0, stronger sharing terms; different look |
| E. Import the Unitree G1 model | Exact look today, good for a demo | Simulation meshes only, not buildable CAD. BSD-3-Clause; no use of Unitree's name to promote |

**Recommendation: B, with RP1 and G1 as dimensional references.** Importing the G1 model (E) is a useful first step, as a target to compare against. Do not copy the logo or the exact helmet and body surfaces; design our own.

The notes in `handoff/CONTEXT.md` say RoboParty is GPL-3.0 and reference only. That is out of date: `RP1_hardware`, `rpo_hardware` and `rpo_appearance` are now CERN-OHL-W-2.0. `rp1_description` still shows no licence, so keep it local.

## 4. Target design

| Item | Target | Reason |
|---|---|---|
| Height | 1320 mm | Matches the picture |
| Mass | 36-38 kg | The G1 is about 35 kg; our catalog motors are heavier |
| Hip order | pitch, roll, yaw | Yaw motor moves into the thigh; the pelvis can be narrow |
| Pelvis / torso width | 150 mm / 230 mm or less | |
| Arm line | 160 mm or less from centre | |
| Thigh / shank | 330 / 300 mm | |
| Ankle | Existing two-motor parallel ankle, rods inside the shin cover | Reuses `engine/ankle/rsu.py` |
| Waist | Yaw only in v1 | Roll and pitch later |
| Head | Own open-visor design with a light strip, as a new `HEAD_MODULES` entry | Expressive and screen heads stay available |
| Hands | Existing five-finger hands | Already close to the picture |

### First motor choice

Hand estimates from the current sizing report and G1 proportions, at 36-38 kg. The sizing engine must confirm them.

| Joint | Motor | Estimate |
|---|---|---|
| Hip pitch | X10-200 | Expected to pass; confirm with the longer thigh |
| Hip roll | RH-25 | About 2.3x. An X10-200 would be about 1.3x and miss the target |
| Hip yaw | X8-120 | Needs only about 9 N·m today; 96 mm diameter fits a thigh |
| Knee | X10-200 | **1.76x, sized 18 Dec 2026** (hand estimate was 1.35-1.4x). Flat (63.5 mm), so the knee stays slim |
| Ankle | 2 x X8-120 | Re-check with the new shank |
| Shoulder | X6-60 if the shorter arm allows, else X8-120 | Open |

**Knee decision closed.** The sizing engine gives 1.76x at 41.6 kg, so the slim X10-200 meets the 1.5x target.

## 5. Implementation

**Branch:** `wave6/streamlined-humanoid`, from `feat/portal-ui`. Pages deploys only `feat/portal-ui` and `main`, so the live site is safe until you merge.

| Phase | Work | Done when |
|---|---|---|
| 0. Target | Import the G1 model locally as a comparison overlay; run `tools/regression_guard.py` (it is on the wave 5 branch, so bring it over) | Guard passes |
| 1. Skeleton | New `cad/templates/streamlined.py`: joint positions, motor cylinders and simple links only. Do not edit `biped.py` or `humanoid.py` | Widths and heights in section 4 met; no collisions in squat, stride and arm poses |
| 2. Sizing | Run `engine/sizing` with the realistic poses; settle the motors | Every joint at 1.5x, or a written exception |
| 3. Structure | Aluminium spines, brackets and bearings around the motors. Add `aluminium_6061` and `aluminium_7075` to mass and cost | 38 kg or less; strength check on hip, knee and ankle |
| 4. Covers | Chest, thigh, shin, arm, pelvis, foot and head covers; silver and black finish | At least 3 mm clearance over the full joint ranges; motors have airflow |
| 5. Outputs | Spec, GLB, `sim/build.py`, `sim/checks.py`, portal card | Stands in MuJoCo; validator passes |
| 6. Walking | New training TOML and policy | Passes the sim-to-sim check |
| 7. Publish | Merge into `feat/portal-ui` | Visible on GitHub Pages |

**Review after phase 1.** A skeleton already shows whether the silhouette is right, before the expensive CAD.

### Where existing code needs care

- `engine/sizing/sizing.py` (around lines 587-612) balances poses by adjusting hip roll and hip pitch. Test it with the new hip order.
- `sim/capabilities.py` line 249 lists leg joints by name. Keep the current names (`hip_yaw_left` and so on) and only change the order in the tree.
- Covers need their own part layer, so the portal can hide them and the simulation can skip them for collisions.
- The existing walking policy will not transfer.

## 6. Decisions needed

1. Option B, or start from RP1 (C)?
2. Pause wave 5 before its phase 3, or give its dynamic legs the new hip? Recommended: pause, then apply its knee, CAN and motor findings here.
3. ~~Knee motor~~ Closed: the slim X10-200 passes at 1.76x.
4. Machined aluminium raises part cost. Get quotes after phase 3, before ordering anything.

## 7. Not verified

- The motor margins in section 4 are hand estimates.
- G1 and RP1 dimensions come from public simulation models, not physical robots.
- The GitHub Pages site itself was not opened; the branch was confirmed from its deployment history.
- Licence notes are a reading of the repositories, not legal advice.

## Phase 1 result (18 Dec 2026)

Built in `cad/templates/streamlined.py`; the finished look (the same robot coloured by material, for the website's pictures) in `cad/templates/streamlined_concept.py`. The styled covers it drew until 23 Dec 2026 are gone: the robot carries only its shin covers.

| Item | Target | Result |
|---|---|---|
| Height | 1,320 mm | 1,320 mm |
| Pelvis width | 150 mm | 129 mm |
| Chest width | 230 mm or less | 210 mm |
| Arm line from centre | 160 mm or less | 154 mm |
| Thigh / shank | 330 / 300 mm | 330 / 300 mm |
| Part clashes | none | none, built pose and 12 others |
| Motor margin on rated torque | 1.5x | met by all; lowest is the knee at 1.76x (superseded 22 Dec: knee 1.562x on main 6bc34b4) |
| **Mass** | **36-38 kg** | **41.6 kg, missed** (motors alone 25.8 kg) |

**Carbon fibre.** Used for the thigh tubes, front shank plates and forearm tubes: 0.50 kg in all. It did not lower the
total mass; the motors are 62 % of the robot, so mass has to come out of them first.

**Motors.** The five MyActuator models were checked on 18 Dec 2026 against the maker's spec sheets (the images cited in
`actuators/catalog.json`): rated torque, speed, weight, diameter, length and bolt circles all agree. Open points:

- The output turns on one face only. Hip roll, knee, shoulder roll and elbow yokes need an idler bearing on the other side.
- The hip yaw motor must be held by its output-side ring (10 x M3), so its bracket needs a cup round the motor.
- The official 3D files were downloaded on 18 Dec 2026 and are kept out of the repo (redistribution terms not stated).
  Every motor fits inside its catalog cylinder. In the skeleton they clear every bracket at four poses; what is left is flat
  faces touching.
- The RH-25 has its connectors on the rear face, and the rear arm of the hip yoke passes 1 mm behind it. That arm must move
  back or be opened up before phase 3.
- The pelvis barrel needs an opening for the X10-200 side connectors.
- Official peak torques differ from the catalog: RH-25 157 N.m (catalog 142), X8-120 120 (105), X10-200 170 with 200 at
  stall (200). Sizing uses rated torque, so the margins do not change. The shared catalog has not been edited.
- The X4-36-L is rated at 24 V (20-55 V allowed); on a 48 V bus its speed must stay under 83 rpm.

Not checked yet: strength, stiffness, bearings, cooling, walking in simulation.

**Range of movement.** 24,000 random poses plus 625 single-joint sweeps, fingers at rest, checked on the parts' meshes (15
poses cross-checked with the exact CAD check, same verdict on all). Clear of clashes: 92.2 % across the full joint limits,
97.4 % across half of them. No limb hit itself. All the clashes were between limbs, or a limb and the body, which the
controller has to avoid. Hip roll beyond about 26 degrees needs the arm moved out of the way. This shows the parts can
reach the poses, not that the robot can balance in them.

## Waist and wrist joints added (18 Dec 2026)

This replaces the mass, knee margin and movement figures above. 31 body joints (the G1 has 29), plus the hands.

- **Waist roll (+/-25 deg) and pitch (20 back, 35 forward):** two X8-120 side by side in the lower torso, driving one universal
  joint through pushrods, the same linkage and maths as the ankle. Margin 2.08x.
- **Wrist pitch (+/-70) and yaw (+/-60), each arm:** STS3250 servos through toothed belts, 2.5:1 and 2:1. Margin 1.76x on both,
  worked out by hand at 95 % belt efficiency. The sizing engine has no belt support, so its report shows these four joints
  as "fail" (0.74x and 0.93x direct). The wrist roll servo moved inside the forearm tube.

| Item | Before | After |
|---|---|---|
| Mass (target 36-38 kg) | 41.6 kg | **45.7 kg** |
| Knee margin (target 1.5x) | 1.76x | **1.54x**, almost no reserve left |
| Torso width at the bottom | 140 mm | 180 mm |
| Elbow to wrist | 140 mm | 181 mm |
| Random poses clear, full range | 92.2 % | 90.2 % |
| Random poses clear, half range | 97.4 % | 97.0 % |

Clear of clashes at the built pose and 19 others; every remaining clash in the random poses is between limbs, or a limb and
the body. Torques agree with MuJoCo (hips and knees within 0.6 N.m, ankles within 2.4, waist and arms the same). The
leaning and wrist load cases are in `engine/sizing/poses/humanoid_streamlined.realistic.json`.

Open: belts and their tensioners are not modelled; the waist motors need their output-side mounting ring; the waist rods
need a flexible cover; the hands brush the thighs when a leg swings out past about 26 degrees.

## Lighter, stronger, wider range (18 Dec 2026)

Replaces the mass, margin, movement and "Open" entries of every earlier section.

| Item | Before | Now |
|---|---|---|
| Mass (target 36-38 kg) | 45.7 kg | **44.3 kg** |
| Knee margin (target 1.5x) | 1.54x | **1.56x** |
| Other motors, lowest margin | 1.75x | 1.74x (wrist pitch, through its belt), 1.81x (hip roll) |

**Why not 36-38 kg.** Motors are 28.9 kg and electronics 2.0 kg, so about 31 kg is bought parts. No catalogue motor replaces
one of ours without losing margin. An X8-120 at the hip pitch would save 0.5 kg but widen the hips by 25 mm. Reaching the
target needs fewer or lighter motors, not lighter brackets.

**Range against the G1 (degrees)**

| Joint | Was | Now | G1 |
|---|---|---|---|
| Knee | 130 | 150 | 165 |
| Waist yaw | +/-90 | +/-150 | +/-150 |
| Waist roll | +/-25 | +/-30 | +/-30 |
| Waist pitch | -20 to 35 | -30 to 40 | +/-30 |
| Wrist roll | +/-150 | +/-150 | +/-113 |
| Wrist pitch, yaw | +/-70, +/-60 | +/-90 | +/-93 |

The knee stops at 150 because the heel and calf reach the hip: 165 needs a shorter heel or a longer thigh. Leaning back and
sideways together, keep roll/30 + back/30 at or below 1.5 (WAIST_BACK); a pushrod meets its motor beyond that.

**Strength.** Linear stress analysis at twice body weight (882 N up, 176 N sideways at the sole), aluminium 7075-T6
(yield 503 MPa). Target 2x.

| Part | Safety factor |
|---|---|
| Hip roll yoke | 2.2 |
| Pelvis | 2.2 |
| Waist bracket (2 g upper body plus rods) | 2.2 |
| Thigh ends | 2.7 |
| Foot, toe load | 2.9 |
| Shank | 3.5 |
| Hip pitch bracket | 14 or more |

The heavier design of the previous section would have failed this: its hip yoke, held by one arm, reached only 0.5-0.6x in 6061.
Not covered: bolts, bearings, glue joints, fatigue, falls, the arms, the waist frame and cross. The carbon tubes were treated as
aluminium.

**Hands and thighs.** With the elbows bent 30 deg (the `home` pose) the hands clear the thighs through the whole 45 deg leg
swing. With straight arms they touch between 25 and 30 deg.

**Wrist belts.** HTD-3M, 9 mm wide: pitch 14:35 teeth with a 64-tooth belt, yaw 15:30 with 47, tensioned by +/-1 mm slots at the
servo. Working pull about 130 N; confirm the rating and the stock lengths with the supplier. Pitch turns its servo +/-225 deg, so it needs
a second encoder at the joint.

**Cables.** 12 mm behind the hip roll motor for its plugs, and a 52 x 36 mm rear window in the pelvis for the hip pitch
motors. The maker's own motor models fit (largest overlap 0.003 mm deep, touching faces).

**Clashes.** None at the built pose and 25 named ones. Random poses (24,000, final shape): 87 % clear over the full range, 97 % over half of it.


**Walking (simulation, 44.3 kg, `sim/walk_zmp.py`).** Planned gait with balance feedback, no learning.

| Test | Result |
|---|---|
| 14 steps, 2 m at 0.25 m/s | Completed, 2 cm sideways drift, 6 deg largest tilt |
| 0.17 and 0.33 m/s | Completed, also with a 100 N push to the left |
| 0.42 m/s and faster | Falls |
| Pushes of 100-200 N for 0.1 s, at the moment the gains were tuned on | 12 of 12 survived |
| The same pushes at three other moments | 20 of 24 survived (100 N: 11 of 12, 200 N: 9 of 12) |
| 300 N, same moment | Forward and back survived, both sides fall |
| Floor friction at 50 % and 35 % | Completed |
| Motors limited to half their peak torque | Falls |

Hip roll and ankle roll touch their peak torque for moments (RMS 36 and 16 N.m). Recovery steps were tried and did not work yet.
Not covered: real sensors and delays, uneven ground, turning, hardware. A learned policy is the next step for speed and
robustness; the config is `training/locomotion/robots/humanoid_streamlined.toml` (untested), and GPU time needs an explicit go.

![Main views](img/streamlined_main.png)

![More poses](img/streamlined_poses.png)

Computer renders; the covers are a concept.

## Arms, waist, bolts and falls (18 Dec 2026, later the same day)

Replaces the "not covered" list above for these items. Mass is now 44.4 kg.

**Design faults found and fixed**

- The wrist link was three loose pieces: the servo pocket cut right through it. It is now one clamp, closed under the servo.
- The waist frame was not joined to the torso (8 mm gap). It now has bolted flanges on the torso's front and back walls.
- Elbow bracket walls went from 4 to 3 mm.

**Stress, normal use.** "Reach": 1 kg in the hand and the arm's own weight, arm straight out, times 2. "Stall": each motor at its
peak torque against a blocked hand. Aluminium 7075-T6 (503 MPa) unless stated. Lowest safety factor of each part; target 2x.

| Part | Reach | Stall |
|---|---|---|
| Shoulder bracket | over 100 | 42 |
| Upper link | 25 | 8.6 |
| Elbow bracket | 36 | 12 |
| Forearm link and tube | 36 | 10 |
| Wrist bracket | 9.8 | 4.0 |
| Wrist link | 6.3 | 2.4 |
| Hand mount | 10 | 2.3 |
| Waist frame (2 g upper body / both motors stalled) | 11 | 2.7 |
| Waist cross | not run | 2.6 |
| Torso, printed PA12-CF (50 MPa assumed) | 7.2 | 2.4 |

- The wrist and hand-mount rows are for a servo drawn as a 35 mm cylinder. The real STS3250 is a 45.2 x 24.7 x 36.5 mm block, so those
  parts (and the neck) are being redrawn and these rows must be repeated.
- The idler bearings and motor rings that were missing here are now drawn: see "Idler bearings and motor rings" at the end.

**Bolts, by hand** (`tools/streamlined_checks/bolts.py`). Class 12.9, tightened to 75 % of proof load, limited by the motor's aluminium
threads; friction 0.15; peak torque plus bending and side load. "Grip" is friction alone; below 1 the joint would slip.

| Joint | Screws, circle | Grip | Screw shear if it slips |
|---|---|---|---|
| Hip pitch, knee output | 12 x M5, 72 mm | 2.4 | 17 |
| Hip roll output | 16 x M4, 77 mm | 3.3 | 20 |
| Hip yaw output | 12 x M4, 55 mm | 2.4 | 14 |
| Ankle / waist motors, output | 12 x M4, 55 mm | 2.0 / 2.1 | 12 |
| Waist yaw output | 12 x M4, 44 mm | 3.3 | 20 |
| Shoulder pitch, roll output | 12 x M4, 44 mm | 3.8 | 23 |
| **Shoulder yaw, elbow output** | 6 x M3, 26 mm | **1.2** | 7 |
| **Hip yaw housing** | 10 x M3, 88 mm | **1.7** | 10 |
| **Ankle / waist motor housing** | 10 x M3, 88 mm | **1.3** | 8 |
| Other housings | | 2.1 or more | 12 or more |

No screw would break, and no joint opens, but the three bold rows are below 2x on grip at peak torque. Fix: dowel pins, or a
diamond-coated friction washer (about doubles the grip). At rated torque all of them are above 2x.

**Motor mounts, wrist, neck and palm (18 Dec 2026).** All motor bodies are now screwed on, and the Feetech servos are drawn from the
maker's files; this replaces the round stand-ins described above. 45.4 kg. First stress run found three weak mounts, since fixed:
hip yaw cup 1.3x to 4.3x and elbow bracket 1.2x to 3.3x (a hoop behind the 3 mm ring), shoulder bracket 1.0x to 2.2x (a bigger
corner block, and no paper-thin wall beside a screw pocket). Full list and what is open: `handoff/streamlined/HANDOFF.md`.

**Falls** (`sim/fall_test.py`, MuJoCo, 44.3 kg, tipped from standing). "Hold": motors keep the pose. "Limp": motors off. The soft
floor acts like a rubber mat, the hard one like bare parts on concrete; a real floor lies between. Peak force in kN.

| Fall | Soft: total | Parts hit most | Hard: total | Parts hit most |
|---|---|---|---|---|
| forward, hold | 5.9 | head 4.1, torso 2.7, pelvis 0.4 | 16.3 | head 15.0, torso 8.4, wrist link left 0.3 |
| back, hold | 12.1 | torso 5.1, head 3.6, hip roll yoke left 2.5 | 31.0 | torso 15.2, head 13.2, hip roll yoke left 9.1 |
| left, hold | 5.8 | link forearm left 4.8, hip roll yoke right 2.4, torso 1.6 | 19.2 | link forearm left 17.8, hip roll yoke right 8.2, torso 6.9 |
| right, hold | 5.6 | link forearm right 4.8, hip roll yoke left 2.4, torso 1.6 | 19.7 | link forearm right 18.3, hip roll yoke left 8.1, torso 6.5 |
| forward, limp | 5.5 | head 5.0, link thigh left 1.9, link thigh right 1.1 | 17.0 | head 16.4, torso 5.9, link thigh left 5.4 |
| back, limp | 10.7 | pelvis 5.0, hip roll yoke left 3.8, hip roll yoke right 3.8 | 35.3 | pelvis 20.7, hip roll yoke right 10.7, hip roll yoke left 9.9 |
| left, limp | 4.1 | hip pitch bracket left 3.5, wrist link left 1.8, pelvis 1.7 | 27.4 | hip pitch bracket left 26.6, torso 4.1, shoulder bracket left 2.6 |
| right, limp | 3.7 | hip pitch bracket right 3.6, shoulder bracket right 2.2, pelvis 1.7 | 24.9 | hip pitch bracket right 24.5, torso 5.1, shoulder bracket right 3.0 |

What those hits do (linear stress per kN on the spot that lands; "yields at" is where it starts to bend or crack for good):

| Part | Yields at | Worst hit, soft / hard | Verdict |
|---|---|---|---|
| Upper arm link, landing on the elbow in a sideways fall | 1.8 kN | 4.8 / 18 kN | **Bends on any floor** |
| Printed torso, flat on its back | 0.5 kN | 5.1 / 15 kN | **Cracks on any floor** |
| Pelvis barrel, limp fall on its back | dents at 0.24 kN, then rests on the hip motors | 5.0 / 21 kN | **Barrel dents; the motor housings take the blow** |
| Hip roll yoke, rear arm | 5.8 kN | 3.8 / 11 kN | Survives a mat, bends on concrete |
| Waist frame | 26 kN | 5.1 / 15 kN | Survives |
| Hip pitch bracket | about 70 kN | 3.6 / 27 kN | Survives; the hip roll motor it holds is hit directly |
| Head (printed) and neck servo | not analysed | 5.0 / 16 kN | Expect breakage |

**So the robot is not fall-proof: expect damage to the arms, torso, pelvis and head from any uncontrolled fall.** What would protect it,
best value first: (1) a safety tether or gantry for all early tests; (2) 15-20 mm of energy-absorbing foam or TPU under the covers
at the elbows, shoulders, hips, backside, chest, back and head (the soft column shows the effect: 15-40 % of the hard-floor force);
(3) a fall reflex that folds the arms, bends the knees and then lets the motors give way; (4) rubber bump stops at the shoulder
roll limit. Heavier brackets are not the answer, the knee motor has no margin to carry them.

**Still not checked:** the motor mounting rings' strength, the motors' own output bearings under impact, glue
joints, fatigue, carbon tubes as carbon (treated as aluminium), stress concentrations at screw holes, head and neck, hands and fingers.
Nothing has been tested on real parts. Scripts: `tools/streamlined_checks/`.

**Flips and running** (hand estimate, not simulated). The knee's X10-200 turns at 80 rpm (8.4 rad/s) with no load. Straightening the
630 mm leg from a 60-90 deg knee bend then gives at most 1.3-1.9 m/s at take-off, a hop of 10-18 cm. A flip needs about 2.8 m/s (40 cm).
So flips are out of reach with these motors, whatever the controller. Running is doubtful for the same reason. Both need faster knee and
hip motors, which would cost torque margin or mass.

## Idler bearings and motor rings

A motor's output turns on one face only, so the fork arm on its other side now runs on a ball bearing. The bearing sits on a pin, and the
pin stands on a strap from the bracket that holds the motor. Both sides of the robot have them.

| Joint | Bearing (bore x outside x width) | Strap on |
|---|---|---|
| Hip roll | 6902-2RS, 15 x 28 x 7 mm | hip pitch bracket |
| Knee | 6902-2RS, 15 x 28 x 7 mm | thigh |
| Shoulder roll | 6901-2RS, 12 x 24 x 6 mm | shoulder bracket |
| Elbow | 6901-2RS, 12 x 24 x 6 mm | elbow bracket |

To make room, the knee's and elbow's inner fork arms moved 4 mm inward (the forearm tube is 4 mm wider there), and so did the shoulder
roll's rear arm. The rings and cups that bolt every motor's housing, with the makers' screw patterns, came with the merge of
`wave6/streamlined-humanoid`.

**Stress** (`tools/streamlined_checks/bearingparts.py`, aluminium 7075-T6, target 2x). The straps and pins are loaded as if the motor's
own output bearing took no bending at all, which is harder than reality. Arms: motors at peak torque. Legs: twice body weight on the
toes of one foot plus a sideways push.

| Part | Load | Lowest safety factor |
|---|---|---|
| Shoulder pin and strap | 870 N | 3.7 |
| Upper arm fork | motors at peak | 8.8 |
| Elbow pin and strap | 710 N | 3.5 |
| Forearm fork | motors at peak | 2.2 |
| Hip roll pin and strap | 480 N | 15 |
| Hip roll pin and strap | 1,820 N, hip pitch motor stalled at 200 N.m | 4.3 |
| Hip roll yoke | 2 g on the toes | 2.5 |
| Knee pin and strap | 850 N | 2.8 |
| Shank | 2 g on the toes | 3.3 |

## Motor rings finished

**Dowel pins.** MyActuator's X8 and X6 motors have two 5 mm dowel pins on the mounting face, standing 2 to 2.5 mm proud. Our rings were
flat there, so the motors would not have seated. The rings now have two holes reamed 5 H7. Being a close fit, the pins also take motor
torque: they alone hold 2.8x at the ankles and waist lean, where screw friction alone gave 1.3x. Ream them to the pins measured on a real motor.

**Strength of the mounts** that had not been tested (`tools/streamlined_checks/ringparts.py`; the motor is a block touching its ring only,
no help from its cradle). 7075-T6 at yield, the carbon treated as aluminium. Three were far too weak and have been reshaped:

| Mount | Load | Before | Now | Change |
|---|---|---|---|---|
| Knee ring | 2 g on the toes | 0.4 | 2.1 | a band round more of the ring, tapered at its ends |
| Knee ring | motor stalled, 200 N.m | 0.4 | 2.4 | |
| Shin and ankle rings | 2 g on the toes, heel up | 0.7 (estimate) | 2.0 | deeper shin channel, webs under the lower motor, side beam at the knee |
| Shin and ankle rings | 2 g on the foot's edge | not run | 2.2 | |
| Waist frame | both lean motors stalled | 0.4 | 2.0 | full hoop behind each ring, a second row of screws to the torso's front wall, wider lugs |
| Shoulder pitch ring | motor stalled | not run | 5.8 | none |

- **The earlier shank figure (3.3x) was too kind:** its test piece had the ankle motors glued in as solid blocks, which braced the shin.
- Both ankle motors stalled at once would need about 4 times body weight on the toes. The shin then reaches 0.9x, so the controller should
  cap ankle push-off torque at about half of peak. Walking and squatting need under a quarter of it.
- Mounts tested by the other session hold on the merged design: hip yaw 4.2x, hip roll 3.3x, waist yaw 5.3x, shoulder roll 2.5x, shoulder
  yaw 7.2x, elbow 3.3x. Its wrist bracket is at 1.6x at servo stall.
- Hip pitch ring (8 radial M3) 8.6x; shoulder ring's screws in the printed torso 3.4x (pull-out); idler bearings 1.2x to 4.6x of their static
  rating, the lowest only with the hip pitch motor stalled (by hand, `bolts.py`). Bearing seats need about 12 um press to stay tight at +60 C.

- Links and bearing pins run again on these shapes: lowest are the forearm 2.2x, hip yoke 2.4x, upper arm 2.5x; knee pin 3.0x, elbow pin 3.0x.

**Checks repeated:** no two parts overlap (163 parts, 25 poses); MyActuator's own 3D models now fit every ring. Motor sizing: 31 of 31
pass at 46.4 kg; the knee is lowest at 1.503x against the 1.5x target, so there is no room left for more mass.
(Superseded 22 Dec: knee 1.562x on main 6bc34b4, after the covers above the knee came off and the hands, gussets,
converter bracket and relay mount went in.)

**Still to do:**
- The carbon shin channel is held by 8 x M3 and treated as bonded here: the joint itself needs a check, and carbon its own strength values.

## Simulation repeated on the finished design (46.4 kg)

Model rebuilt with the rings, bearings and new mounts (`sim/build_fast.py`; its parts match the ordinary build's to about 1 % in volume). Same
walking gains as before, not retuned for the new weight and shapes.

| Walking | Before (45.4 kg) | Now (46.4 kg) |
|---|---|---|
| Undisturbed | fine to 0.67 m/s, falls at 0.80 | fine to 0.50, **falls at 0.67** |
| Slippery floor (grip 0.35) | fine to 0.50 | fine to 0.50 |
| Motors at 60 % | fine to 0.33 | stays up to 0.33, but covers only half the distance there |
| Pushed 100 / 200 / 300 N at 0.25 m/s, stayed up of 8 | 8, 6, 4 | 8, 8, 5 |
| at 0.33 m/s | 5, 0, 0 | 4, 3, 3 |
| at 0.50 m/s | 5, 2, 1 | **2, 0, 0** |

At 0.50 m/s hip pitch and hip roll still reach their peak torque. **That table is one run per
case, and one run is partly luck:** with the same gains the robot falls at 0.67 m/s at 46.4 kg and walks at 47.0 kg. Use the table below.

**Gains tuned again** (two 25 minute searches, then the full test at several weights). New gains below 0.45 m/s; the old slow set is kept from
0.45 and the old fast set from 0.6, because the new ones were no better there. Old gains in brackets where they changed:

| Same test at six weights, 46.0 to 47.2 kg | 0.25 m/s | 0.33 m/s | 0.50 m/s | 0.67 m/s |
|---|---|---|---|---|
| Undisturbed, stayed up | 6/6 (old 6/6) | 6/6 (6/6) | 6/6 | 4/6 |
| Slippery floor (grip 0.35), stayed up | 6/6 (6/6) | 6/6 (6/6) | 5/6 | 0/6 |
| Slippery floor, share of the distance covered | 89 % (61 %) | 88 % (77 %) | 75 % | falls |
| Motors at 60 %, stayed up | 6/6 (6/6) | 4/6 (2/6) | 0/6 | 0/6 |
| Pushed 100 N, stayed up | 100 % (100 %) | 94 % (58 %) | 46 % | 27 % |
| Pushed 200 N | 85 % (98 %) | 85 % (31 %) | 19 % | 6 % |
| Pushed 300 N | 69 % (60 %) | 29 % (19 %) | 12 % | 2 % |

0.80 and 0.90 m/s always fall. The one loss is 200 N pushes at 0.25 m/s. At 0.50 m/s and above hip pitch and hip roll reach their peak torque, so
faster walking and harder pushes probably need more than gains: a learned policy or stronger, faster hip motors.

**Falls** (peak force in total, kN; before: 44.3 kg):

| Fall | Soft floor, before / now | Hard floor, before / now |
|---|---|---|
| forward, hold | 5.9 / 6.2 | 16.3 / 17.1 |
| back, hold | 12.1 / 12.1 | 31.0 / 36.0 |
| left, hold | 5.8 / 7.1 | 19.2 / 18.3 |
| right, hold | 5.6 / 7.3 | 19.7 / 18.1 |
| forward, limp | 5.5 / 4.8 | 17.0 / 18.0 |
| back, limp | 10.7 / 11.6 | 35.3 / 42.0 |
| left, limp | 4.1 / 3.3 | 27.4 / 23.9 |
| right, limp | 3.7 / 6.7 | 24.9 / 20.6 |

The verdict stands: an uncontrolled fall damages the robot. Falling on its back on a hard floor is worse than before (up to 42 kN, the hip roll
brackets now take 15 kN each against 11). The part-by-part table above was not recalculated. All 17 website clips were recorded again on
this model, with covers on and at full weight; all passed their checks.
