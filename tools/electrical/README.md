# Electrical model of the streamlined humanoid

A time-domain model of the power and motor-bus system: 12S1P battery, 50 A main fuse, motor relay with pre-charge, power board,
16 fused motor feeds, 20 MyActuator motors, the 12 V servo line, the converters, the CAN lines and the stop chain. Its job is
to flag anything that would fail or run out of rating **before** the robot is built, and to give the bench the numbers to expect.

- [results/findings.md](results/findings.md): every finding (item, value, limit, margin, target, pass / marginal / fail / unknown,
  confidence, the kinds of inputs it rests on). The same in [results/findings.json](results/findings.json).
- [results/bringup.md](results/bringup.md): what each bring-up stage should measure.
- [results/details.json](results/details.json): every number behind the findings, per case.

```
uv run tools/electrical/capture_zmp.py          # Daedalus's own walker: torque and speed of every motor (needs mujoco, as sim/ does)
uv run tools/electrical/run_all.py --check      # validation cases, then every check (numpy only); exit 1 if a validation is off
python3 tools/electrical/snapshot_s3a.py <knossos checkout>   # refresh the S3a figures (demand_s3a_summary.json)
uv run tools/electrical/run_all.py --s3a <dir>  # recompute the S3a rows from demand.py's traces (below); else the committed ones are used
```

CI (`.github/workflows/electrical.yml`) runs the first two on every PR that touches the model or its inputs. CI has no S3a
weights, so it merges the committed S3a rows (`results/findings_s3a.json`). A run with and without `--s3a` gives the same table.

## Simulator

Plain Python and numpy, the option the coordinating session recommended (no ngspice). The circuits are lumped: resistor networks
with constant-power motor loads, RC charging, energy into a capacitor. These are solved exactly at each 2 ms step (the network
by bisection on the board voltage). A SPICE netlist would add cable inductance, capacitor ESR, the surge clamp's curve and the
converters' input stages. None of those parameters is known, so the extra detail would be guessed. ngspice stays an option for
the inrush and clamp transients once the parts are chosen.

## What goes in

| Input | From |
|---|---|
| Motor constants (Kt, line resistance, rated, peak and stall points, no-load current, efficiency, 55 V limit) | Vendored MyActuator RMD-X V4.1 parameter sheets and the RH-25 drawing, p.1, read 23 Dec (`params.py` cites each) |
| Servo currents, protections | Feetech STS3250 specification A/0, section 5 |
| Feeds: wire size, fuse, route, slack, branch | `portal/src/data/humanoidCables.json` (16 feeds) |
| Cell resistance and charge current; main fuse opening times and interrupting rating; coil supply switch-off, hold-up and start-up | Maker sheets downloaded 23 Dec with the owner's yes, git-ignored in `vendor/datasheets/` (URL, size and sha256 in `params.py`): Molicel P50B v1.1, OptiFuse MIDA Rev N, Mean Well DDR-15 (2026-03-31) |
| Battery, fuses, relay, coil supply, computer (the rest) | `portal/src/data/humanoidParts.ts`, `humanoidWiring.ts`. The Littelfuse 997 and TE LEV100 sheets were refused by the makers' sites (HTTP 403) and are not read |
| Stop chain timings | `humanoidWiring.ts` STOP (theseus a839184, kokalos 24f9b75) |
| CAN lines, chains, lengths | `humanoidCables.json` lines and bus segments; `humanoidWiring.ts` BUS |
| Demand | see below |

### Demand: what the motors are asked for

1. **S3a, the chosen policy** (knossos 77a3404, snapshot in `demand_s3a_summary.json`): peak and p99 torque, peak speed for the
   12 leg motors on the 21 s course, RMS for the four ankle cranks, and peak knee and crank speeds walking 1.0-1.5 m/s at 48 V
   and 40 V. These are **summaries only**: no time series, no waist or arm motors. Used for the per-motor S3a checks.
2. **Daedalus's own ZMP walker** (`sim/walk_zmp.py`, captured by `capture_zmp.py`, unchanged): full 2 ms traces of all 31 motors
   at 0.50 and 0.67 m/s, plus a run at 0.90 m/s that falls at 3.15 s (used as the fall case). Ankle and waist pitch/roll are
   turned into their crank motors with `engine/ankle/rsu.py`, as `demand.py` does. The walker crouches and works the hips much
   harder than S3a (hip pitch RMS 72 N m against S3a's peak of 49 N m). Its position actuators know no back-EMF, so each torque is
   clipped at the motor's peak and, when pushing, at its torque-speed line at the voltage it sees, as the driver would. **Read
   every walker-based result as a stress case, not as S3a.**
3. **S3a's full traces** (`s3a.py`): knossos's `demand_s3a.py` wrapper around `demand.py`, at knossos 77a3404, run on the Mac's
   CPU (2 threads, `nice`), with the owner's approval of its inline dependencies (23 Dec). Four runs: walking 1.0 and 1.5 m/s with
   the motor lines at 48 V and at 40 V, 17 s each on the full collision model. The weights were read in place, from the owner's
   results folder, through links in a scratch folder; nothing was copied.
   - The runs reproduce knossos's published results: 1.05 and 1.48 m/s, no falls (`deploy/demand_40v.json`).
   - demand.py logs the leg motors and the waist cranks. The waist turn, arm motors and servos come from the walker's 0.67 m/s
     trace, repeated to S3a's length. They draw little.
   - The 48 V runs go through the full-pack case, the 40 V runs through the three low cases.
   - Committed: the S3a findings and details, and `results/s3a_pack_10ms.csv` (pack current and board voltage in 10 ms bins).
     The traces themselves stay out of git.

   To redo them (from a knossos checkout, `training/locomotion`, with a folder holding links to the run's `run.json` and
   `policy_latest.params`):

   ```
   OMP_NUM_THREADS=2 XLA_FLAGS="--xla_cpu_multi_thread_eigen=false intra_op_parallelism_threads=2" JAX_PLATFORMS=cpu \
     nice -n 10 uv run --script results/2026-12-22-humanoid-streamlined-rtx4090-s3a/demand_s3a.py . <dir> --bus-voltage 40 --top 1.5 --tag 40v_1.5
   ```

## Model

- **Motor current**: phase current from output torque through the sheet's printed (torque, current) points (rated, peak, stall,
  stall table), extended at the sheet's Kt beyond them.
- **Motor input power**: `T w / eta_g` (motoring) or `T w` (braking; gear loss ignored, which over-states regen),
  plus copper loss `1.5 I^2 R_line` (star winding), at 25 C or a hot winding,
  plus no-load loss `48 V x I_no_load x |w| / w_no_load`,
  plus a standby draw per driver (assumed 3 W).
  `eta_g` is fitted so each motor matches its sheet's rated-point efficiency.
- **Torque-speed line**: the same straight lines training used (`training/locomotion/motors.py`): peak at 0, the rated point,
  0 at no-load. Speeds scale with the voltage at the motor.
- **Battery**: open-circuit voltage behind a resistance (12 cells plus the path: BMS, fuse, relay, plug, lead). No RC
  dynamics: a 10 s-class DC resistance is the conservative choice for 2 ms peaks.
- **Network**: board voltage solved at each step. Each feed has a trunk (route plus slack, out and back) shared by its motors,
  then a branch per motor and the motor's own lead where the repo gives one. Copper resistance follows temperature. Steps where
  no stable solution exists are flagged as **collapse**: the demand is above what the pack and wires can deliver.

## Validation (`validate.py`, must pass before any result is used)

| Case | Model | Reference |
|---|---|---|
| X10-200 rated-point efficiency, copper and no-load loss only | 0.828 | 0.80 (sheet) |
| X8-120, same | 0.797 | 0.79 |
| X6-60, same | 0.775 | 0.727 |
| X4-36-L, same | 0.703 | 0.647 |
| No-load speed at 48 / 40 V, X10-200 and X8-120 | 8.38 / 6.98, 16.55 / 13.79 rad/s | knossos S3a `demand_40v.json`: the same |
| CAN command and reply at 1 Mbit/s | 222-270 us | kokalos: 222-270 us |
| RC pre-charge at 3 tau, stepwise | 0.9502 | 1 - e^-3 |
| Feed solver, 50 mOhm, 1500 W at 40 V | 39.4449 A | closed form |
| S3a demand runs: speed reached at 1.0 / 1.5 m/s, falls | 1.05 / 1.48 m/s, none | knossos `demand_40v.json`: 1.05 / 1.48, none |

The unfitted loss model reads 1-6 efficiency points high: the gap is gear and drive loss. The fitted `eta_g` (0.89-0.99) closes
it. The RH-25 prints no efficiency, so its 0.70 is an assumption.

## Margin rule and cases

Pass needs a margin of at least **1.5** (current, heat, voltage room). Where any input is an assumption or approximate, it
needs **2.0**. Margin of 1 or more but under the target is **marginal**. Under 1 is **fail**. A missing limit or input is
**unknown**.

Battery and temperature cases:
- `full_fresh_cool`: 50.4 V, fresh cells, copper at 20 C. The regen worst case.
- `low_fresh_hot`: 40 V, fresh, wires and windings at 100 C. Copper resistance +31 % by IEC 60028's 0.00393/K. The "+40 %"
  in the brief corresponds to about 120 C.
- `low_aged_hot`: 40 V, aged cells at 1.5x resistance, copper at 100 C.
- `low_cold`: 40 V, cold cells at 2.5x resistance, copper at 20 C.

## Results in short

Totals: see the top of [results/findings.md](results/findings.md). The ones that matter:

Demand: **S3a** is the policy that will walk, so its rows decide. The walker's rows are a stress case.

**S3a (traces): what passes**
- Every leg motor's RMS phase current: 2.3x or more under rated. The tightest is hip pitch at 5.5 A against 12.7 A.
- Pack RMS 9-15 A; worst 1 s RMS 11.7-20.6 A against the 60 A continuous cell rating, 2.9x or more. Pack RMS against the
  50 A main fuse: 3.3x or more.
- The main fuse rides through every S3a and walker peak: by the MIDA sheet's minimum opening times (90 s at 150 %, 1 s at
  200 %), the millisecond peaks are hundreds of times too short to open it.
- Regen current into a full pack while walking: 1 A at most, against the P50B's 25 A maximum charge.
- Relay coil supply with fresh cells: the bus never goes under its 17 V switch-off.
- Every feed's heating and drop, with large margins. The highest feed RMS is 2.7 A, on the ankle.
- Bus rise while walking on a full pack that takes the charge: under 0.2 V.

**Fail: design changes or decisions needed**
1. **Braking power has nowhere safe to go.**
   - In the walker's fall at full charge, the motors push about 2 kW back. Even with the pack taking it, the bus reaches
     **56.4 V**, over the motors' 55 V, and 36 A goes into the cells: over the P50B's 25 A maximum charge (sheet).
   - If the pack cannot take it (BMS stops charging, or the relay is open), the fall's 12.7 J into 1000 uF would mean about
     **171 V**.
   - Even S3a's normal walking would take a 1000 uF bus with no pack to 53.2 V (marginal).
   - A brake resistor is required. At 52 V it must be at most about 1.4 Ohm and switched; it is not chosen.
   - S3a has no fall trace: the fall is the walker's.
2. **Stop with the relay open.**
   - kokalos damps every motor (kd 3) 2-4 ms after the button. Once the relay has opened, the legs' damping sends about
     **436 W** (S3a's fastest leg moment; walker 475 W) into a bus with no battery.
   - 1000 uF reaches 55 V in **0.56 ms**. The brake resistor must sit after the relay and run from the bus itself.
   - Alternatively, the stop order must make sure damping and an open relay never overlap without it.
3. **Knee above its rated speed when the pack is over 48 V.** S3a's knees peak at 8.3-8.6 rad/s. Sheet note 2 says that above
   the rated 48 V the speed must stay under the rated 74 rpm (7.75 rad/s). A pack charged to 49.2 or 50.4 V breaks that rule.
   Options for the owner:
   - charge to 4.0 V a cell (48.0 V) at most;
   - cap knee speed while the bus is over 48 V;
   - ask MyActuator what the note protects.
4. **Low, aged or cold pack (S3a at 40 V).**
   - Fresh cells use the P50B sheet's typical DC resistance, 12.8 mOhm. Aged and cold are still our 1.5x and 2.5x of it,
     since the sheet gives no figure for either.
   - With fresh cells the bus holds: 30-31 V lowest, never under the coil supply's 17 V switch-off.
   - Aged cells: the bus has no stable voltage on 0.04-0.05 % of 2 ms steps. The dips last 4-6 ms, inside the coil supply's
     16 ms hold-up, so the relay holds.
   - Cold cells: 0.6-1.3 % of steps. The longest dip is 24 ms at 1.5 m/s, past the hold-up. The 12 V stops, the relay drops
     mid-step, and restarting takes 120 + 85 ms (DDR-15L sheet): **fail**. At 1.0 m/s the dip is 10 ms: marginal.
   - The 40 V walking limit build round 2 is taking (no walking below about 42 V cold or aged) covers this. Bench B3
     measures the real aged and cold resistance.
   - The converters, when chosen, must ride through a dip to 20 V.
5. **Walker only (stress case, not S3a):**
   - pack peaks 69-98 A and wide collapse at 40 V;
   - hip pitch RMS 1.5x rated.
   S3a's own traces above clear both.

**Marginal**
- Leg CAN lines: 67-81 % load at 500 Hz, known from kokalos. A margin of 1.5 would need under 67 %.
- Knee and waist-turn RMS under the walker: 1.1-1.35x. Under S3a the knee is 2.7x. The waist turn has no S3a trace: its figure
  is the walker's.
- S3a crank speeds at 40 V and 1.5 m/s: no-load speed is only 1.17-1.33x their peak.
- STS3250 peak current against its 3.8 A cut.
- Coil supply 75 V maximum against braking.
- Coil supply at 40 V with fresh cells: lowest bus 30-31 V against the 17 V switch-off, 1.7-1.8x.

**Pass with margin**
- Every feed's wire heating: current margin 2.5x or more, even at 100 C in 40 C air with a 105 C cable.
- Every feed's drop: 1.1 V or less at peak.
- Relay continuous current: 2.7x.
- Fault current against the branch fuses' 1 kA breaking capacity: 3.9x.
- A short right after the main fuse: 304 A against the MIDA's 1 kA at 58 V DC, 3.3x. The MIDA sheet gives 1 kA at 58 V
  (2 kA only at 32 V): `humanoidParts.ts` says 2 kA and should be corrected.
- CAN line lengths against the 1 Mbit/s timing limit: 11x or more.
- Coil supply load: 2.7x.

**Unknown, and why**
- Branch fuse trips and coordination: the Littelfuse 997 sheet was refused by its site (403).
  - The weakest fault (cold pack, ankle feed) is 96 A: 3.8x its 25 A fuse and 1.9x the 50 A main.
  - The MIDA sheet says the main needs at least 1.9 s to open at that current. The branch fuse must clear well inside that,
    but whether it does needs the 997 curve.
- Pre-charge sequencing: the stop button drives the coil directly. Nothing delays the close until the bus is charged.
- The relay's make, break and drop-out figures (TE sheet refused, 403).
- The motors' input capacitance.
- P50B pulse rating and resistance when aged or cold: the sheet gives neither.
- The 12 V, 6 V and 19 V converters (not chosen).
- The 5264 servo plug's current: the whole 12 V chain, up to 33.6 A stalled, passes the first plug.
- CAN termination as built.
- The 12 V servo bus: 6.4 m of single-ended 1 Mbit/s.

## What simulation cannot prove

- How the motor drivers behave at their limits. Their current limit, how they handle regen and overvoltage, and what they do
  under 20 V are not published.
- The real S3a demand on the real robot, and falls, impacts and pushes beyond the runs simulated.
- Battery behaviour beyond a resistance: the curve, temperature rise, ageing and the BMS's own limits.
- Fuse curves, relay arcing on DC break, contact welding on inrush.
- Cable inductance, ringing, surge-clamp behaviour, EMC on the CAN and servo lines.
- Heat in the closed torso: wire temperatures use an assumed 8 W/m2K and 40 C air.
- Anything about parts not yet chosen: the power board, converters, brake resistor and its switch, pre-charge, cable.

## Assumptions (each is flagged in every finding that uses it)

| Assumption | Value | Replaced by |
|---|---|---|
| P50B DC resistance per cell, aged / cold (fresh is the sheet's typical 12.8 mOhm) | 19.2 / 32.0 mOhm (1.5x / 2.5x the sheet) | bench B3 (`calibration.json`) |
| Path resistance, cells to board | 12 mOhm | B3 |
| Driver standby draw | 3 W each | B1 |
| RH-25 gear efficiency | 0.70 | B2 (`gear_eff`) |
| Converter efficiency | 0.90 | converter sheets |
| USB load | 10 W | bench |
| Wire outside diameter, still-air convection, torso air, cable rating | silicone ODs, 8 W/m2K, 40 C, 105 C | cable sheet; B6 thermocouple |
| Hot winding | 100 C | B2 |
| CAN transceiver loop delay, sample point | 255 ns, 75 % | transceiver sheets, gs_usb settings |

## Calibration: which bench measurement corrects which parameter

Put the measured value in `calibration.json` (unit and test named there) and rerun. `params.v()` and `model.py` use it in
place of the cited or assumed value.

| Test | Measure | Fills |
|---|---|---|
| B1 | One motor on a bench supply, enabled, no torque: input current | `driver_standby_w` |
| B2 | One motor of each model, output locked on a torque arm and scale: phase current (motor's own reading, 0x9C) and supply current at 25/50/100 % rated torque; line resistance (4-wire, cold); input power spinning at rated speed unloaded | `motors.<id>.current_scale`, `r_line_ohm`, `no_load_w`; RH-25 `gear_eff` |
| B3 | Pack, step load 0 -> 30 A (electronic load) for 10 s: voltage at the cells and at the board input, fresh, aged and cold-soaked | `cell_r_mohm_*`, `path_r_mohm` |
| B4 | Each feed, 4-wire, board terminal to motor plug and back | `feeds.loop_r_ohm.<feed>` |
| B5 | Capacitance seen from the relay's load side with all motors plugged in, unpowered (LCR meter, or the pre-charge curve's time constant) | `motor_input_cap_uf_total` |
| B7 | Stop contact to relay contacts open: scope on coil and contacts, coil circuit as built | `relay_dropout_ms` |

## Bench-test checklist (before the full build)

1. **B1, B2, one motor of each model on a current-limited supply.**
   - Standstill, no-load and locked-torque currents against `results/bringup.md` stage 1, within 20 %.
   - Read the firmware's current limit and its regen and overvoltage behaviour (0x9C phase current, 0x9A errors).
2. **B3 pack.**
   - Step-load resistance fresh, after cycling, and cold.
   - Confirm the BMS never blocks charge current: drive 5 A back into a full pack.
3. **B4** loop resistance of every feed.
4. **B5** total bus capacitance.
   - Then choose the pre-charge resistor so 3RC is at most 200 ms, rated for C V^2/2 per charge.
   - Design the delay that keeps the relay open until the bus is within 2 V of the pack.
5. **Brake resistor** on the bench.
   - Back-drive one X10 with another (or drop a weighted leg) with the pack disconnected and 1000 uF on the bus.
   - Scope the bus: it must stay under 55 V. Then repeat at 50.4 V with the pack connected.
6. **B6 heat**: thermocouple on the hip pitch and knee feeds and the board while walking on the gantry for 10 minutes.
7. **B7 stop chain**: button, then coil, then contacts, timed with a scope.
   - Repeat while kokalos damps a leg that is swinging, the pack disconnected after the relay. Watch the bus voltage.
8. **B8 CAN**:
   - 60 Ohm across CAN_H to CAN_L on each line, power off.
   - At 500 Hz, measure the real time per motor on can0 and can1 (kokalos timer). Over 75 %: move hip yaw to can5.
9. **Fuses**: read the Littelfuse 997 curve (the MIDA's is in).
   - Check each feed's peak profile (`details.json`, `feeds_*`: peak, longest time over rating, worst 100 ms I2t) against
     it.
   - Check that a 25 A branch fuse clears 96 A well inside the MIDA-50A's 1.9 s minimum.
10. **12 V servo chain**:
    - The 5264 plug's rating.
    - 1 Mbit/s errors over the full 6.4 m chain while the motors run.

## Staged bring-up

[results/bringup.md](results/bringup.md) gives the predicted values for each stage:
1. one motor on a current-limited supply;
2. one leg on the gantry;
3. the whole robot standing on the gantry;
4. walking at 0.5 m/s on the gantry, at full, low and cold.

A reading outside its band stops the bring-up until it is explained.

## Datasheets

Downloaded 23 Dec with the owner's yes, from the makers' own sites, into the git-ignored `vendor/datasheets/` (nothing
committed). URL, size and sha256 for each are in `params.py`:
- Molicel P50B v1.1 (393,656 bytes): DC resistance 12.8 mOhm typical, charge 25 A maximum and 5 A standard.
- OptiFuse MIDA Rev N (897,886 bytes): opening times and interrupting rating.
- Mean Well DDR-15 (690,943 bytes): 17 V switch-off, 16 ms hold-up, 120 + 85 ms start.

Refused by the maker's site (HTTP 403), not read:
- Littelfuse 997 MINI 58V: curves, I2t.
- TE LEV100: make/break, drop-out.

Either the owner saves them from a browser into `vendor/datasheets/` (`littelfuse-997.pdf`, `te-lev100.pdf`), or the named
distributor copies are used.

The jax/brax packages for S3a's traces were approved and used (23 Dec).

## Files

| File | What |
|---|---|
| `params.py` | every parameter, cited, with its kind (sheet, repo, physics, assumption, unknown) |
| `model.py` | motor current and power, torque-speed line, wires, the network solver |
| `validate.py` | the known cases |
| `run_all.py` | the eight checks, the margin rule, findings and bring-up |
| `capture_zmp.py` | walker traces |
| `snapshot_s3a.py`, `demand_s3a_summary.json` | S3a figures from knossos |
| `calibration.json` | bench values (all null until measured) |
