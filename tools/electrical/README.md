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
| Battery, fuses, relay, coil supply, computer (the rest) | `portal/src/data/humanoidParts.ts`, `humanoidWiring.ts`. The TE LEV100 figures come from TE's own sheet (Farnell's copy). The Littelfuse 997 MINI 58V sheet (11/18/2025) and the Sxx20x/Sxx25x SCR sheet are read (24 Dec) |
| Stop chain timings | `humanoidWiring.ts` STOP (theseus a839184, kokalos 24f9b75) |
| CAN lines, chains, lengths | `humanoidCables.json` lines and bus segments; `humanoidWiring.ts` BUS |
| Brake resistor, pre-charge, 12 V and 6 V converters, charge limit, walking floor | Build round 2, Daedalus PR #51 (472990a): `handoff/streamlined/POWER_BOARD.md`, `HANDOFF.md` (cited "R2") |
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
   - **A fall is never read as walking** (`fall_guard.py`). Each trace records the pelvis height and tilt. The fall onset is
     the first step where the tilt passes 0.30 rad, or the height leaves 0.88-1.12 x standing. On main the walker peaks at
     0.154 rad and 0.965-1.054 x. A walking trace (0.50, 0.67 m/s) that falls is cut 0.5 s before the onset. It must still
     hold at least 4 s, else run_all stops with a message. The cut goes into `details.json` ("walker_fall_guard"). The 0.90 m/s
     fall case is used whole, on purpose. Tests: `test_fall_guard.py` (synthetic falls).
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
- `full_fresh_cool`: 48.0 V, build round 2's charge limit, fresh cells, copper at 20 C. The regen worst case. (It was 50.4 V
  before round 2.)
- `low_fresh_hot`: 40 V, fresh, wires and windings at 100 C. Copper resistance +31 % by IEC 60028's 0.00393/K. The "+40 %"
  in the brief corresponds to about 120 C.
- `low_aged_hot`: 40 V, aged cells at 1.5x resistance, copper at 100 C.
- `low_cold`: 40 V, cold cells at 2.5x resistance, copper at 20 C.
- `floor_aged_hot`, `floor_cold`: 42 V, round 2's walking floor for cold or aged cells, with the same cells and copper as above.
  The S3a 40 V traces stand in for 42 V. They were made at 40 V, which is slightly harder.
- `misset_50v4`: 50.4 V with the charger misset to the cells' full charge. It is used only for the fall.

## Build round 2 (Daedalus PR #51, 472990a): what changed

Round 2's values are read from `handoff/streamlined/POWER_BOARD.md` and `HANDOFF.md` on `claude/build-round-2`, cited "R2" in
`params.py`. They are:
- **Brake resistor:** 1.2 Ohm with a 3 mOhm switch, on the motor side of the relay. It switches on at 52 V and off at 51 V.
  Its limits are 500 J per event, 15 W continuous and a 100 C housing.
- **Pre-charge:** 47 Ohm with a 5 A relay. The main relay closes at 95 % and after at least 150 ms; the 2 s timeout opens
  everything. A 10 kOhm bleed.
- **12 V converter:** Bel SQE48T20120. It stops below about 33 V and starts at about 35 V; 80 V maximum; 94.2 %.
- **Fingers:** Pololu 6 V module.
- **Limits:** charge to 48.0 V; no walking below 42 V with cold or aged cells.
- **Main fuse:** still the MIDA 50 A.

The model now has:
- the brake as a clamp in the network solve;
- a time-stepped bus (5 us steps during regen) for the case where the pack takes no charge;
- a first-order heat model for the resistor housing;
- the Bel's 33 V stop on every sag case.

`EXTRA_FEEDS` in `params.py` is where round 2's pelvis leg board goes when it comes: two 12 AWG pairs over a cable drum.

Totals: before round 2, fail 25, marginal 22, unknown 48, pass 156. Now fail 48, marginal 33, unknown 45, pass 184, with the TE
relay sheet folded in (see Datasheets). Most of
the new fails come from two new things: the 42 V floor cases and the Bel's 33 V stop. Neither was checked before.

| Check | Before round 2 | Now |
|---|---|---|
| Walker fall, pack taking charge | 56.4 V, **fail** | 52.0 V (brake clamps). **Marginal** at 1.75 on the rise rule: 52 V is 4 V over the 48 V charge and 3 V under 55 V |
| Fall, charger misset to 50.4 V | (was the full case) | 52.0 V, **marginal** (1.06 on voltage) |
| Fall, pack refusing charge | 171 V, **fail** | **56.0 V, fail** (0.87). The 1.2 Ohm takes 2.25 kW at 52 V against a 2.63 kW peak. At 1.0 Ohm the bus stays at 52.2 V |
| Regen current into the pack in the fall | 36 A against 25 A, **fail** | 24.2 A, **marginal** (1.03): the clamp allows at most (52 - 48) / 0.166 Ohm |
| Stop with the relay open, damping 436-475 W | 55 V in 0.6 ms, **fail** | Brake takes 9 A of its 43 A, bus held at 51-52 V: **pass** (4.7x walker, 5.2x S3a) |
| S3a walking, pack refusing charge | 53.2 V, **marginal** | 49.4-51.0 V, **pass** |
| Knee over rated speed above 48 V | **fail** | **pass**: the pack is never above 48 V (but this depends on the charger's setting) |
| Inrush when the relay closes | up to 290 A, unknown | 14.5 A at most against the LEV100's 50 A make/break, **pass** (3.4x). Without pre-charge, 290 A would be against a 600 A make-only rating good for 25 cycles |
| Relay breaking at the worst moment | unknown | Walker peak 114 A against 200 A make/break (500 cycles at 400 V): **marginal** (1.75). S3a's peak is 78 A |
| Relay carrying a short until the main fuse opens | unknown | 304 A for up to 1 s: the sheet covers 1,250 A for 8.3 ms and 200 A for 3 minutes, nothing in between: **unknown**. Test or replace the relay after any short |
| Relay coil from the 12 V supply | unknown | Pick-up 9.6 V max at 85 C: 1.25x, **marginal**; 16 V maximum: 1.33x, **marginal**. Drop-out 1.2 V: a sag of the 12 V does not open it |
| Stop order | unknown | Damping at 2-4 ms, contacts open about 10 ms after the button (sheet release time): **pass**. A plain coil diode lengthens it (bench B7) |
| Pre-charge sequencing | nothing delays the close, unknown | R2's sequencer, both coils in the stop loop: **pass** (design; firmware and bench open) |
| Pre-charge relay | - | 1.02 A against 5 A, **pass** |
| Brake energy, walker fall (pack refusing) | - | 43 J against 500 J, **pass**. The housing rises about 1.7 C |
| Brake energy after a stop | - | 475 J (bound: 475 W for 1 s) against 500 J, **marginal** |
| Brake housing after five stops 30 s apart | - | 96.7 C against 100 C, **marginal** |
| Bel (12 V) input, worst braking | - | 56.1 V against 80 V, **marginal** (1.43) |
| Bel rides through the sag | - | **fail** at 40 V even with fresh cells (S3a 6-10 ms under 33 V; walker 78 ms), and at the 42 V floor (S3a aged 8-12 ms, cold 28-38 ms). **Marginal** at 48 V fresh (lowest 40.5 V) |
| S3a at the 42 V floor | - | Aged: collapse 0.02 % (1.0 m/s), none at 1.5 m/s. Cold: 0.4-0.7 %. **Fail** |
| Lowest pack voltage with no collapse and no Bel cut-out (S3a) | - | **48 V for aged cells; not reached at 50 V for cold cells**, against the 42 V floor: **fail** |
| Relay coil supply (DDR-15) at the 42 V floor | - | Aged: dips of 4 ms or none, **pass**. Cold: 8-10 ms against the 16 ms hold-up, **marginal** |
| 6 V fingers, all 12 blocked | unknown | 14.4 A against the Pololu's 11 A, **fail** (worst case) |
| Bel, everything blocked at once | - | 41.6 A against 20 A, **fail** (worst case). Walking: 6.5 A, **pass** |

## Build round 2 as merged (Daedalus #51, main 1ba3c66): what changed

Read from `handoff/streamlined/POWER_BOARD.md` and `portal/src/data/humanoidCables.json` on main, cited "R2 final" in `params.py`:
- **Brake resistor:** 1.0 Ohm Arcol HS100 1R J on a 170 x 120 x 3 mm aluminium plate, plus the 2 x 14 AWG pair (58 mm). Heat:
  the build's estimate, 2.27 K/W housing to air (15 W gives 34 K), and 264 J/K (the build's 250 J/K with the housing at the
  sheet's 115 g). The Ohmite/Arcol sheet's 100 W is on a 995 cm2 heatsink; our plate is about 204 cm2, so it is not used. The
  sheet gives no 1 s pulse rating.
- **12 V:** Bel UIQ48T20120, read from the vendored sheet: 18-75 V, turn-off at most 16.1 V, turn-on at most 17.8 V, 80 V
  continuous, 20 A, current limit 22-28 A then hiccup every 500 ms, turn-on 100-130 ms, 92.5 %. **Every page of the sheet is
  stamped "END OF LIFE".** Hold-up is not on the sheet (taken as 0).
- **6 V:** Pololu D24V150F6, 15 A typical, with the owner's servo stall rule (fingers to 30 % after 0.3 s over 0.8 A; wrist and
  neck to 40 % after 0.3 s over 3.0 A).
- **Computer:** Mean Well RSDW40G-12, 18-75 V in, 40 W. Sheet not read: its 18 V minimum stands in for its UVLO; hold-up 0.
- **Leg board:** eleven leg and waist-turn feeds start on a pelvis board. It is fed by two 2 x 12 AWG pairs (A: left leg and
  waist turn; B: right leg), 1.92 m each with the drum loop, fused 30 A on the central board. The network solve now puts each
  pair in front of its feeds (`model.Supply`): every leg motor's voltage includes the pair's drop.

How the brake rows changed:
- The pulse-energy rows stay **unknown**: the Ohmite/Arcol sheet gives no 1 s pulse rating. The owner's requirement is 1,170 J.
- The housing row's margin is now on the rise over the 40 C air (limit 60 K to the 100 C housing), as the owner's option A was
  decided. Five stops give 8.2 K: pass.
- New: average power for a stop every 30 s without end (15.8 W against the plate's 26.5 W, marginal), and the plate's 26.5 W at
  a 100 C housing against the owner's 40 W requirement (fail, as POWER_BOARD.md says; which rule governs is the owner's call).

Totals: before #51, fail 48, marginal 33, unknown 45, pass 184 (310 rows). #59 reran the old code on #51's sim: 44, 38, 45, 182
(309 rows). Now fail 58, marginal 43, unknown 52, pass 191 (344 rows: new leg-supply, computer-converter, stall-rule and brake
rows). Status changes on rows that kept their name, against before #51 (against #59 only the brake power, relay break and
walker coil-supply rows differ):

| Row | Main before | Now |
|---|---|---|
| Fall with the pack refusing charge | 56.0 V, **fail** | 52.1 V, **marginal** (rise rule 1.70): the 1.0 Ohm holds the on-point |
| Brake power at 52 V against the peak regen | 2.25 kW against 2.63 kW, **fail** | 2.69 kW against 1.24 kW (the rebuilt walker's fall is gentler), **pass** |
| Relay breaking at the walker's peak | 114 A, **marginal** | 99 A against 200 A, **pass** |
| Relay coil supply, walker 0.67 m/s at 40 V fresh | **marginal** | 42 ms under 17 V against 16 ms hold-up, **fail** (walker collapse steps; S3a stays clear) |
| Relay coil supply, S3a 1.5 m/s at 40 V cold | **fail** | **marginal** |
| Hip roll RMS, walker | **pass** | 5.6-5.7 A against 10.6 A, **marginal** (rebuilt walker) |

Rows replaced by new ones (old part, new part):
- **12 V brick ride-through:** the SQE's 33 V stop failed every 40 V and 42 V case. The UIQ's 16.1 V turn-off is never
  crossed by a solved bus (S3a's lowest is 21.1 V cold at 40 V). What still fails is the model's **collapse steps** (S3a aged
  and cold, 2-12 ms; the walker at 40 V, 42-86 ms): there the pack cannot deliver what the motors ask, so the bus would fall
  through any converter's threshold. Fresh cells at 40 V: lowest 29.8 V, **marginal** (1.85x of 16.1 V); 48 V: **pass**.
- **Computer converter:** the same picture against its 18 V minimum.
- **Fingers:** all 12 blocked, 14.4 A against 15 A, **marginal** (for 0.3 s at most); eased 4.3 A, **pass** (3.5x).
- **12 V line, everything blocked:** 41.6 A before easing, **fail** (the owner's fault case: the brick limits at 22-28 A,
  hiccups and recovers; theseus re-homes); after easing 16.0 A against 20 A, **marginal**.
- **Computer converter load:** 25 W kit + 10 W USB (ours) against 40 W, **marginal**.
- **S3a floor sweep:** aged cells now need 44 V (was 48 V with the SQE); cold cells still not reached at 50 V. Both set by
  collapse steps.

New rows on the leg board:
- Supply pairs, walker at 40 V hot: RMS 15.5-16.1 A against the 30 A fuse (unknown: the 997 curve), peak 65-69 A, over 30 A for
  60-72 ms at a time. Heating marginal (current margin 1.9x) and peak drop 1.7-1.8 V against our 2 V: **marginal**.
- S3a: RMS 3.4-6.6 A, worst 1 s 4.7-9.9 A, peaks to 48 A: heating **pass**; fuse **unknown**.
- A fault on a leg feed must clear on its 15-25 A fuse before the 30 A supply fuse: the same fuse family at a 1.2 rating
  ratio, **unknown** without the 997 I2t.
- The Power in 3D export now carries the pairs: `index.json` `supplies` (name, feeds, fuse, wire, length) and each feed's
  `supply`; every scenario's `supplies.<name>` has the pair's mean and peak current and the lowest leg-board voltage per 20 ms bin.
- The knee speed rows now take 2.3 V of drop instead of 0.9 V (the supply pair is in front of the knee feeds). They were
  already fails.

## Build round 3 (Daedalus #64, main 9506555) and the RECOM 12 V brick: what changed

- **The rebuilt sim (round 3's torso, 45.4 kg).** Rerun as it was, main's model gives fail 57, marginal 43, unknown 52, pass 192.
  Those are the counts #64's Power in 3D export already shows; the committed `results/` still had #60's 58/43/52/191. Hip roll RMS
  (walker) goes to pass. The relay break at the walker's peak goes to 102.9 A, marginal. The walker coil supply at 40 V fresh goes
  to marginal. The S3a speed rows now allow 2.4 V of feed drop instead of 2.3 V. The 0.90 m/s walker falls at 2.75 s.
- **12 V: RECOM RPMGQ12-20, chosen 24 Dec** (owner; sheet REV 0/2022 in `vendor/datasheets/`), in place of the end-of-life Bel UIQ48T20120.
  Non-isolated, 18-75 V in (80 V absolute), 20 A. Turns on at 16.5 V and off at 14.0 V (typical only). Hiccup at 20.6 A with auto
  recovery; 95-97 % efficient; 10 W internal dissipation at most; 20 ms start-up plus 16 ms rise; 29 g. No hold-up figure (taken
  as 0) and **no output over-voltage protection** on the sheet. **Every 12 V row now assumes the RECOM; the board, parts list and
  CAD still draw the Bel until the RECOM follow-up PR.**
- **The servo cap in theseus** (ac7ec25 `servo_power`): the total 12 V servo current up to 16 A for 2 s at most, then 12 A or less.
  Checked against the sheet's derating at 48 V in, still air (p.5, read by eye: 100 % to 20 C, about 50 % at 85 C), at our 40 C
  in-torso air: 85 %, 16.9 A.

| Row | Value | Status |
|---|---|---|
| 12 A continuous cap against 16.9 A derated | 1.41x (target 2: the curve is read by eye, 40 C is ours) | marginal |
| 16 A burst against 16.9 A, taken as steady | 1.06x | marginal |
| 16 A burst: heating | loss about 8 W against 6 W at 12 A; the extra 2 W for 2 s warms the 29 g module (26 J/K, ours) by about 0.15 K, 0.6 K even with no cooling | in the note: not meaningful |
| 16 A burst against the 20.6 A hiccup | 1.29x | marginal |
| Walking peak (walker 0.67 m/s; 8 STS3250) against 12 A | 6.43 A peak, 2.53 A mean, 1.87x | pass |
| The same against 8 A | 1.24x | marginal |
| Output crowbar (Littelfuse S6025LTP SCR, build round 4 follow-up) at 13.5 V against the STS3250s' 14 V protection point | 0.5 V of room, 1.04x | unknown (trigger tolerance not known) |
| The same crowbar against the highest normal output (12 V +1 % + 95 mV step = 12.22 V) | 1.28 V of room, 1.10x | unknown (trigger tolerance not known) |
| 20 A output fuse against the 12 A cap (and the 16 A burst, 20.6 A hiccup pulses) | 1.67x | unknown (fuse type and curve not named) |
| The SCR's surge until the fuse clears, with the switch shorted | - | unknown (S6025LTP and fuse sheets not read) |

- **Fan reserve:** with 1 m/s of air the sheet gives full load to about 50 C, so 20 A at 40 C: the cap becomes 1.67x and the burst
  1.25x. No fan is fitted (owner, 24 Dec: mounting holes only).
- **Ride-through:** the 14.0 V turn-off moves both S3a fresh-cell rows at 40 V from marginal to pass (29.8-30.7 V, 2.1-2.2x). The
  aged and cold fails are still the model's collapse steps; no solved bus goes under 21 V.
- **Brake plate against 40 W continuous:** **superseded** (owner, 23 Dec: the five-stop rule governs; the 40 W requirement is
  retired). The row stays in `findings.json` and `findings.md`, counted apart. Power in 3D lists it in `index.json` `superseded`,
  not among the findings.

Totals: fail 56, marginal 45, unknown 56, pass 195, and 1 superseded (353 rows). Against round 3's baseline (57/43/52/192, #66),
the differences are:
- fail -1: the brake plate;
- marginal +2: four new cap rows, less the two S3a fresh rows;
- unknown +4: the crowbar (two rows), the output fuse and the SCR's surge;
- pass +3: the 12 A walking row and the two S3a fresh rows.

## Fuses from the Littelfuse 997 sheet, and the 12 V crowbar as merged (#68, main 9314438)

The 997 MINI 58V sheet (revised 11/18/2025) and Littelfuse's Sxx20x/Sxx25x SCR sheet (BO.12/10/20; the S6025LTP is its 600 V,
25 A, TO-220 isolated part) are read. Every fuse row that waited on the 997 curve now has a status.

How the fuse rows are judged:
- **Carrying a walk** (every feed, both supply pairs, walker and S3a):
  - The RMS goes against the sheet's maximum allowed load at our 40 C torso air. That table already includes a 20 % margin.
  - The peaks go against its minimum opening times. Each peak is taken as a multiple of the rating, scaled hot with the
    derating table. The longest stretch over the nominal rating stands for the stretch at the peak, which is conservative.
  - Whichever check is tighter sets the row.
  - Walker at 40 V hot: hip pitch left on RMS (8.5 A against 16 A, 1.88x), and hip pitch right and both supply pairs on their
    peaks (64-72 ms over the rating against 0.08 s, 1.14-1.25x) are **marginal**. Every other walker row, and every S3a row,
    **passes**.
- **Branch fuse before the 50 A main:** the weakest fault (96 A, cold pack) is 3.2x a 25 A fuse. The 997 opens within 0.72 s at
  most (log-log between its 200 % and 350 % points); the MIDA needs 1.8 s at least. 2.57x, **pass**.
- **Leg feed fuse before its 30 A supply fuse:** the melting I2t of 30 A against 25 A is 1100 / 625 = 1.76x. Our rule asks for
  2x, which is also the usual rule within one family, because the clearing I2t is not on the sheet. **Marginal**: a fault on an
  ankle feed may also open its leg's supply fuse (the robot stops anyway).
- **Breaking capacity:** 1000 A at 58 V DC against the largest fault, **pass**.

The 12 V output protection drawn in #68 (Littelfuse 0997020.WXN; S6025LTP crowbar fired by a TL431B at 13.34-13.67 V; 110 Ohm
1 % to the TL431's cathode, 1 kOhm gate to cathode):

| Row | Value | Status |
|---|---|---|
| Highest trip against the STS3250s' 14 V | 13.67 V, 1.02x | marginal |
| Lowest trip against the highest normal output (12.22 V) | 13.34 V, 1.09x | marginal |
| 12 A cap against the fuse's 16 A allowed at 40 C | 1.33x (17 A at 20 C, 14 A at 80 C, 12 A at 100 C; the 20 % margin is inside) | marginal |
| 16 A for 2 s against its no-open line (110 % of the hot rating, 20.7 A at 40 C) | 1.29x; under 135 % (0.75 s minimum) up to 100 C | marginal |
| 52.1 V bus it may have to break against its 58 V rating | 1.11x (no MINI fuse is rated higher) | marginal |
| 304 A prospective short against 1000 A interrupting | 3.29x | pass |
| SCR I2t until the fuse clears | 510 A2s at 8.3 ms is 1.34x the fuse's 380 A2s melting, but scaled to the fuse's 4 ms by sqrt(t) it is about 360 A2s, and the clearing I2t is not given | **unknown, leaning fail**: a larger TO-220 SCR is to follow (owner, 24 Dec) |
| Gate drive at -40 C (lowest trip, 2x the 35 mA IGT, VGT 1.4x) | 76.6 mA against 70 mA, 1.09x | marginal |
| TL431 cathode current hot (highest trip) | 96 mA against 100 mA, 1.04x, for the microseconds until the SCR latches | marginal |

A 40 mA-IGT SCR (the S6040RTP proposed for the follow-up) needs 80 mA cold: 105 Ohm or less with the 1 kOhm and 1 % tolerance,
where the TL431 would see about 100 mA hot (its maximum) for the microseconds until the SCR latches. The window closes; its sheet decides.

The 997 fixes one thing in #68's wording: at the brick's 20.6 A hiccup the fuse does **not** open (that's about 103 % of its
rating, under 110 %). It opens only when the brick's switch fails short.

Totals: fail 56, marginal 56, unknown 14, pass 231, and 1 superseded (358 rows). Before (main 9314438): fail 56, marginal 43,
unknown 56, pass 197 (353 rows).
- Unknown -42: 36 feed and supply rows, branch before main, the two leg selectivity rows, the two crowbar trip rows and the 12 V
  fuse row are settled.
- Marginal +13, pass +34. Five rows are new: the 12 V fuse burst, its breaking voltage, its interrupting rating, and the two
  gate-drive rows.

## Results in short

Totals: see the top of [results/findings.md](results/findings.md). The ones that matter:

Demand: **S3a** is the policy that will walk, so its rows decide. The walker's rows are a stress case.

**S3a (traces): what passes**
- Every leg motor's RMS phase current: 2.3x or more under rated. The tightest is hip pitch at 5.5 A against 12.7 A.
- Pack RMS 9-15 A; worst 1 s RMS 11.7-20.6 A against the 60 A continuous cell rating, 2.9x or more. Pack RMS against the
  50 A main fuse: 3.3x or more.
- The main fuse rides through every S3a and walker peak. By the MIDA sheet's minimum opening times (90 s at 150 %, 1 s at
  200 %), the millisecond peaks are hundreds of times too short to open it.
- Regen while walking at 48.0 V: about 1 A into the pack. With the pack refusing charge the bus reaches 51 V at most: pass.
- After a stop, with the relay open: the brake resistor holds the bus at 51-52 V against S3a's 436 W of damping, 5.2x.
- The relay coil supply with fresh cells: the bus never goes under its 17 V switch-off.
- Every feed's heating and drop, with large margins. The highest feed RMS is 2.7 A, on the ankle.

**Fail: design changes or decisions needed**
1. **12 V converter (RECOM RPMGQ12-20, owner 24 Dec, replacing the end-of-life Bel):** its 14.0 V turn-off is never crossed by
   a solved bus. Its remaining fails, and the computer converter's, are the model's collapse steps (item 3). Its output needs a
   fuse and a crowbar (no output over-voltage protection on the sheet): the round 4 follow-up draws a 20 A fuse and a Littelfuse
   S6025LTP crowbar at 13.5 V, both unknown here until their sheets are read.
2. **Fall with the pack refusing charge (fixed in #51):** 1.0 Ohm holds the bus at 52.1 V, marginal on the rise rule.
3. **The 42 V floor with cold or aged cells (S3a).** The bus still collapses on 0.01-0.02 % of steps with aged cells and
   0.4-0.8 % with cold cells (1.0-1.5 m/s). These collapse steps are also what fails the 12 V and computer converter rows. S3a
   needs 44 V with aged cells; cold is not reached at 50 V. Bench B3 decides (our 1.5x and 2.5x resistance figures).
4. **Everything blocked at once on the 12 V line:** 41.6 A for up to 0.3 s before the stall rule eases it. The owner calls it a
   fault (option 1): the brick hiccups at 20.6 A and recovers. Eased, 16.0 A against 20 A (marginal). Fingers blocked 14.4 A
   against the D24V150F6's 15 A (marginal), eased 4.3 A (pass).
5. **Brake plate against 40 W continuous: superseded** (owner, 23 Dec: the five-stop rule governs; it passes at 8.2 K rise).
6. **Walker only (stress case, not S3a):** pack peaks 69-98 A and wide collapse at 40 V; hip pitch RMS 1.5x rated. S3a's own
   traces clear both.

**Marginal**
- The fall with the pack taking charge: 52.0 V. On the rise rule that is 1.75, against a target of 2. The 52 V on-point sits
  4 V above the 48 V charge and 3 V under the motors' 55 V, so the 2x rule cannot be met with these set points.
- Regen into the pack in the fall: 24.2 A against 25 A. The clamp itself sets that: (52 - 48) V across 166 mOhm.
- Brake energy after a stop (475 J bound against 500 J), and the housing after five stops 30 s apart (96.7 C against 100 C).
  Both rest on round 2's own "475 W for under 1 s". There is no stop trace.
- The Bel at 48 V with fresh cells: lowest 40.5 V against its 33 V stop.
- The Bel's input against its 80 V maximum, worst braking: 56.1 V.
- Leg CAN lines: 67-81 % load at 500 Hz.
- Knee and waist-turn RMS under the walker; S3a crank speeds at 40 V and 1.5 m/s; STS3250 peak current against its 3.8 A cut.
- The relay coil supply (DDR-15) at 40 V with fresh cells, and at the 42 V floor with cold cells.

**Pass with margin**
- Every feed's wire heating: current margin 2.5x or more, even at 100 C in 40 C air with a 105 C cable.
- Every feed's drop: 1.1 V or less at peak.
- Relay continuous current: 3.1x against the sheet's 100 A.
- Inrush when the relay closes after pre-charge: 14.5 A at most against the 50 A make/break rating, 3.4x. Pre-charge relay: 4.9x.
- Stop order: kokalos damps at 2-4 ms, the relay opens about 10 ms after the button (TE sheet).
- Fault current against the branch fuses' 1 kA breaking capacity: 3.9x or more.
- A short right after the main fuse: 304 A at 50.4 V against the MIDA's 1 kA at 58 V DC, 3.3x. Round 2 corrected
  `humanoidParts.ts` to 1 kA.
- CAN line lengths against the 1 Mbit/s timing limit: 11x or more.
- Brake energy in the walker's fall: 43 J against 500 J.

**Unknown, and why**
- The relay carrying a 304 A short for up to 1 s until the main fuse opens: no point on the TE sheet covers it. The sheet
  gives no contact resistance and no 48 V switching figures (only 400 V).
- The pre-charge resistor's pulse rating (the part is not named):
  - 1.15 J per charge.
  - **98 J** if the motor side is shorted and the 2 s timeout runs out. If that is too much for the part, the sequencer can
    give up sooner when the motor side is not rising.
- The motors' input capacitance. The 2 s timeout allows up to 14.2 mF in all.
- The RECOM's hold-up and UVLO spread (typical figures only on its sheet), and the RSDW40G-12's sheet (not read).
- The crowbar SCR's I2t against the 20 A fuse's clearing I2t: the S6025LTP's 510 A2s at 8.3 ms is only 1.34x the fuse's melting
  I2t, less at the fuse's 4 ms clearing time; a larger SCR is to follow.
- The HS100's 1 s pulse rating: not on the Ohmite/Arcol sheet (ask the maker, or test it on the bench).
- P50B pulse rating and resistance when aged or cold: the sheet gives neither.
- The 5264 servo plug's current.
- CAN termination as built.
- The 12 V servo bus: 6.4 m of single-ended 1 Mbit/s.
- The bleed alone takes the motor side under 5 V in about 23 s per 1000 uF.

## What simulation cannot prove

- How the motor drivers behave at their limits. Their current limit, how they handle regen and overvoltage, and what they do
  under 20 V are not published.
- The real S3a demand on the real robot, and falls, impacts and pushes beyond the runs simulated.
- Battery behaviour beyond a resistance: the curve, temperature rise, ageing and the BMS's own limits.
- Fuse curves, relay arcing on DC break, contact welding on inrush.
- Cable inductance, ringing, surge-clamp behaviour, EMC on the CAN and servo lines.
- Heat in the closed torso: wire temperatures use an assumed 8 W/m2K and 40 C air.
- Anything about parts not yet chosen or only chosen as a class: the brake resistor's real pulse rating, the pre-charge
  resistor, the computer converter, the cable. Round 2's values are a proposal, not a laid-out board.
- The brake comparator's real speed. The model switches it instantly at 52/51 V. A slow comparator lets the bus overshoot.

## Assumptions (each is flagged in every finding that uses it)

| Assumption | Value | Replaced by |
|---|---|---|
| P50B DC resistance per cell, aged / cold (fresh is the sheet's typical 12.8 mOhm) | 19.2 / 32.0 mOhm (1.5x / 2.5x the sheet) | bench B3 (`calibration.json`) |
| Path resistance, cells to board | 12 mOhm | B3 |
| Driver standby draw | 3 W each | B1 |
| RH-25 gear efficiency | 0.70 | B2 (`gear_eff`) |
| Converter efficiency (computer converter, coil supply) | 0.90 | converter sheets (the RECOM's 95 % is from its sheet) |
| Brake resistor and plate heat capacity, housing to air | 264 J/K, 2.27 K/W (build's estimate for the 170 x 120 mm plate; housing 115 g from the sheet) | bench housing temperature (B5) |
| Torso air for the brake resistor housing | 40 C | bench |
| RECOM hold-up, RSDW40G-12 hold-up and UVLO | 0 ms; 18 V | bench (not on the RECOM sheet; Mean Well sheet not read) |
| RECOM heat capacity; in-torso air for its derating | 26 J/K (29 g x 0.9 J/(g K)); 40 C | bench: case temperature at 12 A steady in the closed torso |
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
   - It must be under 14.2 mF in all, or round 2's 2 s pre-charge timeout trips on a healthy start.
   - Check the 47 Ohm part's pulse rating against 1.15 J per charge and 98 J for 2 s into a short.
5. **Brake resistor** on the bench.
   - Back-drive one X10 with another (or drop a weighted leg) with the pack disconnected and 1000 uF on the bus.
   - Scope the bus: it must stay under 55 V, and the switch must turn on at 52 V and off at 51 V. Then repeat at 48.0 V with the
     pack connected.
   - Measure the housing temperature after five stops in a row from a fast walk (the model says 96.7 C with its assumed
     heat capacity).
   - Check the maker's pulse rating against 500 J in 1 s.
   - **12 V brick (RECOM):** sag its input slowly to 14 V and in 10-80 ms steps. Note when the 12 V drops out and how long it
     takes to come back.
   - **12 V brick heat:** the module's case temperature at 12 A steady inside the closed torso (theseus's cap; still-air
     derating at 40 C gives 16.9 A). Then a 16 A burst for 2 s on top.
6. **B6 heat**: thermocouple on the hip pitch and knee feeds and the board while walking on the gantry for 10 minutes.
7. **B7 stop chain**: button, then coil, then contacts, timed with a scope.
   - Repeat while kokalos damps a leg that is swinging, the pack disconnected after the relay. Watch the bus voltage.
   - The sheet's release time is 10 ms. Measure it with the coil suppression as built: a plain diode makes it longer.
   - Check the coil voltage at the relay (after the wire from the power board) against the 9.6 V hot pick-up.
8. **B8 CAN**:
   - 60 Ohm across CAN_H to CAN_L on each line, power off.
   - At 500 Hz, measure the real time per motor on can0 and can1 (kokalos timer). Over 75 %: move hip yaw to can5.
9. **Fuses** (997 and MIDA curves both read):
   - The leg supply pairs' peaks sit 1.2x inside the 997's minimum opening time (walker at 40 V hot): log the pair current
     while walking on the gantry.
   - The crowbar: fire it on a current-limited 12 V supply (not into the 48 V bus) to check the trip voltage and gate drive cold.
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

Both makers' own sites refused the other two (HTTP 403). With the owner's yes, the distributor copies were tried (23 Dec):
- **TE LEV100**, from Farnell (162,501 bytes; `vendor/datasheets/te-lev100.pdf`): Tyco Electronics (TE) KILOVAC LEV100 Series,
  document 6-1773450-9, TE's own sheet. Read: coil pick-up 8 V (9.6 V max at 85 C), drop-out 1.2 V, 16 V maximum; operate
  25 ms; release 10 ms; 100 A continuous and 200 A for 3 minutes; make/break ratings at 400 V; 1,250 A short circuit for half a cycle.
- **Littelfuse 997 MINI 58V** (the owner's copy from Littelfuse, 24 Dec, 620,797 bytes; `vendor/datasheets/littelfuse-997.pdf`),
  revised 11/18/2025: 58 V DC, 1000 A interrupting; per rating, typical voltage drop, cold resistance and melting I2t (20 A:
  96 mV, 3.21 mOhm, 380 A2s); opening times 110 % 360,000 s min to 600 % 0.03-0.1 s; derating table with a 20 % margin inside.
  (Arrow's copy did not answer on 23 Dec.)
- **Littelfuse Sxx20x/Sxx25x SCRs** (the owner's copy, 915,291 bytes; `vendor/datasheets/littelfuse-s6025ltp.pdf`), BO.12/10/20:
  25 A device ITSM 350 A (60 Hz), I2t 510 A2s at 8.3 ms, IGT 35 mA and VGT 1.5 V max at 25 C, holding current 50 mA max.
- **Bel UIQ48T20120** (the owner's copy, 2,098,470 bytes; `vendor/datasheets/bel-uiq48t20120.pdf`): BCD.00351_AC. Every page
  is stamped "END OF LIFE".
- **RECOM RPMGQ-20 series** (the owner's copy, 316,933 bytes; `vendor/datasheets/recom-rpmgq-20-simpex.pdf`), REV 0/2022:
  RPMGQ12-20, 18-75 V in, 12 V 20 A. No hold-up figure and no output over-voltage protection listed.
- **Ohmite/Arcol HS(M) series**, RS-hosted copy (221,207 bytes; `vendor/datasheets/arcol-hs-series-rs-A700000015436906.pdf`),
  rev 4/24-1. HS100: 100 W on a 995 cm2 standard heatsink, 30 W with none, about 115 g, 1.0 C/W surface rise on the standard
  heatsink, derating to zero at 200 C. **No 1 s pulse or overload rating** ("wound to maximise high pulse capability" only): a
  question for Ohmite/Arcol or a bench pulse test.

The jax/brax packages for S3a's traces were approved and used (23 Dec).

## Files

| File | What |
|---|---|
| `params.py` | every parameter, cited, with its kind (sheet, repo, physics, assumption, unknown) |
| `model.py` | motor current and power, torque-speed line, wires, the network solver |
| `validate.py` | the known cases |
| `run_all.py` | the eight checks, the margin rule, findings and bring-up |
| `capture_zmp.py` | walker traces |
| `fall_guard.py`, `test_fall_guard.py` | cut a fall out of a walking trace, or refuse it; synthetic-fall tests |
| `snapshot_s3a.py`, `demand_s3a_summary.json` | S3a figures from knossos |
| `calibration.json` | bench values (all null until measured) |
