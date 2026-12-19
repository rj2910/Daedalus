# Wave 5: dynamic legs (`humanoid_dynamic`)

Plan: [docs/plans/DYNAMIC_LEGS_PLAN_v2.md](../plans/DYNAMIC_LEGS_PLAN_v2.md). Branch `wave5/dynamic-legs`. Simulation first; no
hardware is bought before phase 8.

## Phase 0: repo check, branch, regression guard (2026-12-18)

- Local clone `~/Daedalus-expressive`: `feat/portal-ui`, `wave4/capabilities-showcase`, `wave4/parallel-ankle` match
  origin; no unpushed commits. `feat/portal-ui` has moved on from the plan's 3aee16f to **c51874e** (merge of the
  walking policy, 14th capability) and **already contains 2f3ad46** (the parallel-ankle training TOML), so nothing was
  cherry-picked. Only local leftovers: untracked `__pycache__`, `sim/MUJOCO_LOG.TXT`, `.claude/`, and an old stash on
  `wave3/humanoid-expressive` ("robots.ts picker fix", same as origin 3edd2bb).
- `wave5/dynamic-legs` was created from `feat/portal-ui` @ c51874e as a separate worktree
  (`~/Daedalus-wave5-dynamic-legs`), so the main checkout stays on its branch.
- Guard: `uv run tools/regression_guard.py` (about 5 min; `--base <ref>`, default `feat/portal-ui`).
  1. No file of an existing robot differs from the base (spec, `sim/<id>/`, GLB, capability folder, training TOML and
     runs, committed sizing reports and the inputs they name), including untracked files.
  2. Every committed `engine/sizing/out/<id>.sizing.json` is re-run with the inputs and settings it records; report and
     sized spec must match, ignoring run metadata. If a re-run differs from the committed file, the base ref's code is
     re-run too: identical to that means the committed report was already stale at the base (listed, not failed).
  3. `spec/validate.py` passes.

**G0: PASS** on the untouched branch, and again after the phase 1 catalog and schema additions:
10 sizing outputs identical; `humanoid.sizing.json` / `humanoid.sized.robot.json` were already stale at
`feat/portal-ui` (the spec gained five-finger hands after the report; our re-run equals the base's re-run);
`biped_arms` cannot be re-run because its recorded overrides file `engine/sizing/examples/biped-rev.overrides.json` is
not in the repo (the file check still covers it). Pre-existing, not touched here.

## Phase 1: feasibility

### Shank (plan 6.1)
`python3 tools/feasibility/shank_and_hip.py` (pure geometry, uses `engine/ankle/rsu.py`; templates not changed or
imported; designs found by `uv run tools/feasibility/optimise.py`). Knee X12-320, two X8-120 ankle motors.
Criterion for the ankle motors: worst motor torque for the 48 kg ankle demand (pitch 53.9, roll 24.9 N·m, scaled from
the committed sizing report) no more than 4 % above today's ankle, which keeps them ≥ 1.5× in sizing.

| Shank (knee → U0) | Layout | Ankle-motor load vs today | ≈ margin at 48 kg | Knee flexion limit | Rods (Euler SF) |
|---|---|---|---|---|---|
| 338 mm | today's stack, X12 knee | 1.00 | 1.56× | — | 2.6 |
| 275 | 1 (one height, fore–aft) | 1.24 | 1.26× ✗ | 113° | 2.6 |
| 230 | 1 | 1.30 | 1.20× ✗ | 119° | 3.6 |
| **275** | **1s (staggered: one motor low near the centre, one high behind)** | **0.99** | **1.57× ✓** | **110°** | **2.7** |
| 250 | 1s | 1.06 | 1.47× (just short) | 116° | 3.6 |
| 230 | 1s | 1.09 | 1.44× ✗ | 115° | 4.4 |
| 275 | 2 (beside the knee) | 1.31 | 1.19× ✗ | 76° | 0.8 ✗ |
| 230 | 2 | 1.45 | 1.08× ✗ | 38° | 1.0 ✗ |

- **Decision (user, 2026-12-18): staggered layout at 275 mm.** CAD v0 (phase 3) builds it and checks knee flexion,
  crank and rod sweep, and the heel stud in the real model.
- **≤ 275 mm is reachable** only with the staggered variant of layout 1 (both ball studs behind the ankle: heel at
  x −128 and x −30). Layout 1 at one height loses pitch capacity (the front motor cannot reach a stud far enough
  forward); layout 2 fails on motor load, rod buckling and knee flexion.
- **Goal ≤ 230 mm is not reached** with ankle margins kept: 230 mm costs ~1.44× on the ankle motors.
- Trade-off of the 275 mm design: the rear motor limits knee flexion to ~110° in this check (LIMITS 0..135; today's
  sim already blocks at 116.4° by self-collision; the pose set needs 90°). The check is a 2D thigh-beam test and may be
  pessimistic if the beam and motor don't share a Y slice; confirm in CAD.
- Not modelled: crank and rod sweep against the shank structure and the other leg, the heel stud near the sole edge,
  ankle-motor inertia about the hip (motors sit 110–166 mm below the knee vs 119–223 today).

### Hip width (plan 6.2)
X12-320 at hip pitch (85 mm vs 63.5 mm long): thigh-yoke inner faces move from 69.3 to 58.5 mm off the centre
plane, so the gap between the legs at the hip goes from 138.5 to 117 mm (87 → 67.5 mm with both hips rolled 25° in).
Hip-roll sweep radius 76.9 → 81.9 mm, so the yaw arm and pelvis rise ~5 mm; the X12-320 hip roll (85 mm vs RH-25
89.5 mm) moves ~2 mm forward. No interference found at `HIP_Y` = 110 mm, so the hips need not widen and hip roll keeps
its ~1.41×. Confirm in CAD.

### Catalog (gate G1, simulation stage)
Official sheet: <https://www.myactuator.com/x12-320details> (Technical Parameters image, read 2026-12-18; the page
exists but is not linked from the RMD-X list). New optional fields in `spec/actuator.schema.json` and on
`myactuator-x12-320` in `actuators/catalog.json`; existing values unchanged (they match the sheet).

| Field | Value |
|---|---|
| Rated / no-load speed | 100 / 125 rpm at 48 V |
| Voltage | 48 V rated, **20–70 V range, 70 V max**; sheet note: above rated voltage, speed must not exceed rated speed (100 rpm = 10.5 rad/s) |
| Torque | 85 N·m rated, **320 N·m peak** (V4 product manual) |
| Stall | 150 N·m 10 s, 200 N·m 8 s, 250 N·m 7 s, 300 N·m 3 s (75.3 A) |
| Torque–speed | **curve not published**; linear model (0, 320) → (100, 85) → (125, 0) at 48 V |
| Speed at 12S cut-off (~40 V) | no-load 10.9 rad/s; ~74 N·m at 9 rad/s (118 at 48 V, 89 at 42 V) |
| Rotor inertia | 12.9 kg·cm² (taken as rotor side → 0.52 kg·m² reflected; side not stated) |
| Electrical | Ke 17.9 V/krpm, 30 A rated / 100 A peak phase, 0.12 Ω, 0.05 mH, 20 pole pairs, 75 %, 900 W, class F |
| Gearbox | backlash ≤ 15 arcmin, back-drive 3.8 N·m; **momentary limit not published** |
| Bearing | crossed roller, axial 4.5 kN (tension and compression), radial 5 kN; **moment rating not published** |
| Encoder | dual absolute, 17 bit motor side and 17 bit output side |
| Order code | RMD-X12-P20-320-E, N = no brake; -E carries EtherCAT and CAN |
| CAN | 1 Mbit/s, standard 8-byte frames. **One-frame motion mode (MIT-style)**: command 0x400+ID, reply 0x500+ID; p_des 16 bit ±12.566 rad, v_des 12 bit ±45 rad/s, kp 12 bit 0–500, kd 12 bit 0–5, t_ff 12 bit ±max torque; PD runs in the motor. Other commands 0x140+ID, reply 0x240+ID (protocol V4.4, series-wide, also recorded on the X8-120 and X10-200) |
| Price | **not published** |

`verified` stays `false` for now: flipping it could change other robots' sizing recommendations (sizing prefers verified
entries), which needs a decision and a guard run.

**G1 (simulation stage): partial.** Published: speed, voltage, rated and peak torque, stall times, inertia, bearing
load ratings, encoders, CAN motion-mode frame. Conservative estimates needed for simulation: torque–speed curve, gearbox
momentary limit, bearing moment, temperature limits. The in-motor PD the plan assumes (section 12) exists, so the
host-side fallback is not needed.

Sources: the official sheet above, plus two PDFs from the official zips on <https://www.myactuator.com/downloads-xseries>:
"X Series-V4 product manual- 261029" (in "(X-V4) Protocol and manual of V4 261029.zip") and "CAN BUS Motor Motion
Protocol V4.4 260425" (in both the X-V4 and X-V4.1 zips; the English text says kp 0..1000, the Chinese text and the
worked example 0..500).

**Questions for MyActuator:** torque–speed curves at 48 V and ~40 V; how long peak torque may be held at speed (the
stall table's temperature-rise column, 13/5/7/43 °C, looks garbled); gearbox momentary/impact limit; output bearing
moment rating; whether 12.9 kg·cm² is rotor or output side; winding and case temperature limits; whether note 2
(speed ≤ rated above 48 V) also applies when the bus rises to 50.4 V on a full 12S pack and during regen; whether the
motion-mode kp range is 0..500 or 0..1000 and the default max torque t_ff maps to; which flange pattern is the
output; price and lead time.

## Phase 3: CAD v0, spec, GLB, sim build (2026-12-18)

G0 at the start of the session: **PASS** (10 identical, 2 stale at base, 1 skipped). In a fresh clone the default base
`feat/portal-ui` does not resolve (there is no local branch of that name), so pass the branch point:
`uv run tools/regression_guard.py --base c51874e`.

### What was added (all opt-in)
- `cad/templates/biped.py`: `LEG_GEOMETRY_DYNAMIC` (thigh 200, shank 275, staggered ankle motors = `BEST` 275 "1s", rod
  planes 58.75, knee 0..110), `HUMANOID_ACTUATORS_DYNAMIC` (X12-320 at knee, hip pitch, hip roll), a `leg_geom` argument
  (default `None`) on `geometry()`, `biped_parts()`, `biped_assembly()`; `_lower_leg_staggered()`; check model
  `biped_dynamic` (`cad run cad/templates/biped.py --dynamic`).
- `cad/templates/humanoid.py`: `build(head, ankle, legs="standard")`, `@model humanoid_dynamic`, CLI `--legs dynamic`
  (with `--head expressive --ankle parallel`; add `--spec` to write the spec).
- `sim/build.py`: `humanoid_dynamic` in `ROBOTS`; `--jobs N` (collision decomposition on N processes, default 1); joint
  armature from the published rotor inertia for `humanoid_dynamic` only. `sim/checks.py`: `humanoid_dynamic` in `ROBOTS`.
- New files: `spec/examples/humanoid_dynamic.robot.json`, `portal/public/models/humanoid_dynamic.glb`,
  `sim/humanoid_dynamic/`.
- Unchanged: the seven existing leg and humanoid models have identical part volumes, areas, centres, bounds, face and edge
  counts, joints and (humanoids) specs before and after, compared at full precision.

### CAD checks (exact solids, `cad model interference`)

| Check | Result |
|---|---|
| Knee flexion against the thigh | **111 deg** clear, thigh meets ankle motor b at 112 (2D study: 110). Limit set to 0..110 |
| Knee flexion with the hip extended | **Less:** motor b meets the hip-roll bracket first (table below) |
| Crank and rod sweep | clear over the whole ankle range (pitch +-40, roll +-25), and at knee 0..110 with the hip at -60 |
| Heel stud a | stud centre 6.7 mm from the sole's rear edge and 6.0 mm from its outboard edge. It only fits with heel corners of radius 6 mm (20 mm on the other robots). Too little printed material for landings: needs a bigger boss or a metal insert (phase 6) |
| Leg to leg | as good as today's robot or slightly better: feet touch at 5 deg with both hips rolled in (today 5), 11 deg one hip (10), 15 deg both hips in a stride (13), 20 deg both hips yawed in (18) |
| Whole robot | no interference in the built pose, squat, arms_raised, t_pose, reach, hands_open, fist, pinch |

First contact of the knee by hip pitch (deg; + = leg swung back; 2 deg steps):

| Hip pitch | +30 | +20 | +15 | +10 | +5 | 0 | -5 | -10 | -20 and beyond |
|---|---|---|---|---|---|---|---|---|---|
| `humanoid_dynamic` | 56 | 66 | 74 | 80 | 86 | 92 | 96 | 100 | 112 (thigh) |
| today's parallel ankle | 94 | 110 | 112 | 112 | 112 | 116 | 120 | 124 | clear |

The shorter shank carries motor b higher behind the thigh. It matters for the early swing of a run (hip still back, knee
folding). Phase 4's captured motions show whether it binds; a longer thigh or a lower motor b would relax it.

The swing of the rods is modelled in their crank's plane only, so rod clearances under ankle roll are approximate, as in
Wave 4.

### Mass
**46.9 kg** from CAD volumes (actuators 32.6, printed 7.8, electronics 2.2, +10 %): under the 48 kg budget, 0.4 kg over the
46.5 kg aim. Height 1.365 m. Shank 477 g printed (today 288 g), not yet lightened. The spec still uses the +10 % allowance,
and sizing scales the non-actuator parts x1.55 to reach the estimate, so this is not yet a full real-CAD mass.

### Static sizing (preview for G2; written to a scratch folder, not committed)
Same pose set, overrides and settings as today's parallel-ankle robot, at 46.9 kg:

| Joint | Need (N m) | Margin | Target | |
|---|---|---|---|---|
| Hip yaw X10-200 | 10.1 | 5.96x | 1.5 | pass |
| Hip roll X12-320 | 59.2 | 1.436x | 1.4 (exception) | pass on the static part; thermal rule not checked |
| Hip pitch X12-320 | 32.7 | 2.60x | 1.5 | pass |
| Knee X12-320 | 62.3 | **1.363x** | 1.36 (exception) | just passes; no room for more mass. Thermal rule not checked |
| Ankle motor a X8-120 | 31.4 | **1.37x** | 1.5 | **fails; no exception agreed** |
| Ankle motor b X8-120 | 20.2 | 2.13x | 1.5 | pass |

Sizing prints "fail" for the knee and hip roll because `margin_target` is not implemented yet.

**Why ankle motor a is below the 1.57x of phase 1:** the study scored layouts on combined roll and pitch, scaled from
today's ankle. The real worst case is almost pure pitch (one bent leg, weight on the heel: -51 N m), which this layout
sends mostly through motor a. At rated torque the pair holds at least 54.9 N m in roll and 60.2 in pitch anywhere in the
range; plan 6.1 asked for 65.

**Better staggered layouts exist at 275 mm** (scratch search scored on the real sizing loads; it reproduces sizing's 31.4
and 20.2 N m for the decided layout; same 2D clearance checks; not built in CAD):

| Layout | Motor a (x, z, crank, angle, stud x) | Motor b | Margins a / b | Knee (2D) | Holds roll / pitch |
|---|---|---|---|---|---|
| decided | 10.4, 109.2, 81.2, 19.6, -128.3 | -79.0, 164.9, 46.6, 13.6, -30.5 | 1.37 / 2.13 | 110 | 55 / 60 |
| alternative | 11.1, 85.4, 64.3, 30.9, -127.4 | -94.5, 139.4, 60.8, 11.4, -54.0 | **1.73 / 1.75** | 118 | 48 / 74 |

**Ankle speed is the price.** Pitch speed with the motors at rated speed (127 rpm), roll 0, by ankle pitch (+ = toe down):

| rad/s | -40 | -20 | 0 | +20 | +40 |
|---|---|---|---|---|---|
| today's parallel ankle | 11.7 | 12.7 | 13.3 | 13.9 | 15.1 |
| decided | 10.8 | 10.2 | 9.4 | 8.2 | 6.2 |
| alternative | 10.2 | 9.3 | 8.4 | 7.2 | 5.2 |

Both staggered layouts slow down toe down, where push-off for running and jumping happens; phase 1 did not score speed. The
next layout search should score real loads, toe-down speed and the hip-extended knee limit together.

Weakest point of the alternative: less roll capacity in the corners of the range. Motor b also sits 25 mm lower and 15 mm
further back, so the hip-extended knee limit has to be measured again.

### Sim build and tests
`uv run sim/build.py humanoid_dynamic --jobs 7`: 16 min (about 38 min on one process for today's robot). `--jobs` gives
the same geometry as one process: checked on `arm` and `biped`, all mesh vertices bit-identical, XML, URDF and report
identical. With the default one process the script's output is byte-identical to before this change.

- `sim/checks.py`: **PASS**. Stand test: pelvis 0.6626 to 0.6623 m, tilt 0.98 deg. 77 links, 76 joints, 26 actuators, 42.6 kg (like the other
  robots, without the spec's +10 % for fasteners and wiring).
- Knee in the sim stops at 95 deg with the hip straight (motor b on the hip-roll bracket), full range once the hip is
  at -20. Hip roll stops at 15 deg inward (other foot), as expected from the CAD.
- Capabilities (`sim/capabilities.py humanoid_dynamic --no-video`, output not kept): **13 of 13 pass**. `reach_low` fell
  with the shared 26 cm crouch, which these legs cannot reach; `MAX_DROP` limits it to 20 cm for this robot only.
- Armature: X12-320 joints use the published rotor inertia as rotor side, 0.516 kg m2 at the joint (the mass-based estimate
  would give about 0.06). The side is not stated in the datasheet (open question to MyActuator).
- No torque-speed clamp yet, so torque at speed is optimistic. The foot-shank contact pair is excluded, as on today's robot.
- Tests: ankle 17, sizing 25, sim 38 pass.
- G0 at the end of the session: **PASS**.

## Layout search (2026-12-18, after CAD v0; user: continue wave 5, search first)

`uv run tools/feasibility/layout_search.py` (new; changes nothing). It maximises the slowest pitch speed toe down (0..30 deg)
under hard limits: motor margin on the sizing pose set's own loads, knee flexion against the thigh and with the hip
straight, roll and pitch torque held at rated anywhere in the range, rod buckling, and cranks clear of the thigh, knee
struts and sole. All four combinations of crank direction. `--check`: its side-view model gives v0's knee contact with the
hip bracket within 1 deg of CAD at eight hip angles, and its Jacobian matches `engine/ankle/rsu.py`.

**Result: the best family is close to a mirror image of v0.** Motor b sits in front of the shank with its crank pointing
back, motor a low behind the ankle line with its crank pointing forward, and both ball studs are ahead of the ankle. v0's
crank directions find no layout that passes 1.55x with 100 deg of knee at a straight hip.

| | today's robot | v0 | **candidate** |
|---|---|---|---|
| Motor a (x, z, crank, dir, angle, stud x) | | 10.4, 109.2, 81.2, -1, 19.6, -128.3 | -22.3, 102.2, 63.0, +1, 15.1, 73.7 |
| Motor b | | -79.0, 164.9, 46.6, +1, 13.6, -30.5 | 79.8, 146.9, 56.8, -1, 3.6, 51.0 |
| Ankle motor margins a / b (sizing engine, full robot) | 1.67x worst (44.9 kg) | 1.37 / 2.13 | **1.66 / 1.71** |
| Knee margin (exception 1.36) | | 1.363 | 1.375 |
| Hip roll margin (exception 1.4) | | 1.436 | 1.439 |
| Pitch speed at 0 / +20 / +40 deg, rad/s | 13.3 / 13.9 / 15.1 | 9.4 / 8.2 / 6.2 | **12.2 / 13.9 / 16.7** |
| Pitch speed at -40 / -20 deg | 11.7 / 12.7 | 10.8 / 10.2 | 8.8 / 10.8 |
| Pitch torque at peak motor torque, +20 / +40 deg, N m | | 216 / 295 | 169 / 139 |
| Holds roll / pitch at rated anywhere, N m | 65 / 66 | 55 / 60 | 61 / 56 |
| Knee first contact, hip +20 / 0 / -10 deg (CAD) | 110 / 116 / 124 | 66 / 92 / 100 | **94 / 112 / 120** |
| Knee with the hip well forward (CAD) | clear | 112 | 132 (foot on the hip bracket) |
| Ball stud to the nearest sole end | | 6.7 mm | **11.3 mm** |
| Rod buckling SF a / b (8 mm steel, peak torque) | | 5.4 / 2.7 | 5.7 / 3.4 |
| Mass | 44.9 kg | 46.9 kg | 46.9 kg |

Checked in a scratch copy of the CAD with a matching shank: 120 poses clear (the ankle range standing, and at knee 40 to 110 with
the hip at -60), the whole robot clear in the built pose. Leg to leg: as v0, except a stride with both hips rolled in, where motor a
meets the other leg's motor b at 12 deg (v0 15, today 13).

![Candidate legs](img/wave5-layout-v0.1.png)

**Downsides:** motor b's front face is 128 mm ahead of the ankle, 43 mm past the toe, about 150 to 250 mm above the floor, so
steps, shelves or a fall forward hit it first; toe up (-40 deg) is slower than v0; pitch torque held at rated is 56, not 60 N m,
below the plan's 65; crank-rod angle comes within 0.1 deg of its 155 deg limit. Not checked: shank strength, the simulation, dynamic loads.

**Adopted by the user on 2026-12-18 as CAD v0.1** (next section).
A faster variant at 1.56 / 1.56x: a -17.3, 94.2, 64.8, +1, 11.4, 66.0; b 77.7, 139.7, 57.7, -1, 1.5, 52.4 (15.2 rad/s at +20; 2D only).

## CAD v0.1: the new ankle layout (2026-12-18)

The candidate above is now `LEG_GEOMETRY_DYNAMIC`. `_lower_leg_staggered` has a new shank web (it holds motor a by its front
half, motor b by its rear half), 20 mm heel corners and 12 mm toe corners. The phase 3 section describes v0; these replace its numbers:

- CAD: 120 ankle and knee poses clear; legs clear in standing, squat, swing, splay; whole robot clear in standing, squat,
  arms_raised, t_pose, reach, hands_open, fist, pinch. Every leg part is one valid solid. Shank 458 g (v0 477).
- Knee first contact by hip pitch +30 / +20 / +10 / 0 / -10 / -20 / -30 deg: 96 / 94 / 100 / 112 / 120 / 126 / 132. Limit still 0..110.
- Leg to leg: 5 deg both hips in, 11 one hip, 12 stride with both hips in, 20 both hips yawed in.
- 46.9 kg. Static sizing: hip yaw 5.90x, hip roll 1.439x, hip pitch 2.65x, knee 1.375x, ankle a 1.66x, ankle b 1.71x. No
  invalid poses. Hip roll and knee rest on their agreed exceptions (1.4, 1.36).
- The seven existing leg and humanoid models are still identical.
- Sim: stand test passes; **all 13 capabilities pass**, after one change to `look_around`: with the arms 4 deg out the fingers touched the
  thighs during the waist twist (exact shapes: no gap) and the wrist motor reached its limit. The user chose 8 deg (27 mm gap), for this
  robot only (`ARMS_OUT` in `sim/capabilities.py`). 38 sim tests pass; arm and biped builds are identical to before.
- **Flat contact soles** (`FLAT_SOLES` in `sim/build.py`, this robot only). In the first build with the new toe corners
  the robot rocked 22 mm from side to side while standing. Cause: MuJoCo keeps the
  deepest vertex of a mesh sole and its neighbours as contact points, and on a rounded corner those can all lie on one
  small arc (under 100 cm2 of the 285 cm2 sole in 19 % of steps). It was not the legs: v0 with the new masses stood
  still. The sole plate's collision hull is now its bounding box, as in the training model: four contact points at all
  times, and slip in `expressions` fell from 14 mm to 0.04 mm. Today's parallel-ankle robot has the same weakness (40 % of
  steps) without failing anything; it was not changed.
- G0: **PASS**.

## Phase 5: dynamic sizing (2026-12-19)

Results, tables and the list of estimates: [training/locomotion/results/2026-12-19-humanoid-dynamic-phase5-sizing/README.md](../../training/locomotion/results/2026-12-19-humanoid-dynamic-phase5-sizing/README.md).

- **Added (opt-in):** `engine/sizing/size.py --dynamic` (`engine/sizing/dynamic.py`, 13 tests); `bus_voltage` and `torque_margin` in `motors.py` and `env.py`;
  `demand.py --bus-voltage --margin --jump-m --drop-s --mass-kg --bearings --tag`.
- **Corrected:** no-load speeds of the X8-120 (158 rpm) and X10-200 (80 rpm) now come from the catalog. The X10-200 had been assumed at 92.
- **Decided afterwards:** plan decisions 14 (jump landing limit 5x) and 15 (hip yaw motor stays; jump and drop retrained).
- **G3 at 40 V, 15 % margin, 46.9 kg: not passed yet.** Walk and run pass on every motor. The drop works, but its stance overheats the hip yaw in
  the training model (84 % of rated, limit 75 %). The jump fails: 0.18 m of the 0.225 m needed, and it falls in the full model. At 48 V without margin it passes
  (0.244 / 0.251 m, asked for 0.35).
- **Knee and hip roll** pass the thermal part of their exception (plan section 5) in all four skills and the stand-and-walk cycle, on the 75 % assumption.
- **Knee flexion** with the hip extended never comes closer than 37 deg to contact while the robot stays up.
- **For phase 6:** 183 A peak in the jump (plan: 50-70 A), up to 2.4 kW fed back, ankle motors spun to twice their no-load speed at landing,
  tilting moments up to 305 N m on the X12-320 and 436 on the X10-200 bearings (no published limit).
- **More questions for MyActuator:** momentary gearbox torque of the X12-320 (we see about 430 N m at landing) and X8-120 (about 150); bearing tilting moment of both
  big motors; what the X8-120's driver does when the output is spun faster than its no-load speed; torque-speed curves at 40 V.
