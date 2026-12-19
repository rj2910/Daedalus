# Dynamic legs: plan v2

Planning only, nothing implemented. Replaces `DYNAMIC_LEGS_PLAN.md` (v1, kept as history with both roast reviews).
Companion to `DAEDALUS_DYNAMIC_SKILLS_AND_DIMOS_PLAN.md` (its step 7).
Repo state planned against: `feat/portal-ui` @ 3aee16f and `wave4/capabilities-showcase` @ 2f3ad46 on GitHub (2026-12-18).

**What this is:** a new humanoid, **`humanoid_dynamic`**, in a new picker group **"Athletic humanoid · dynamic legs"**:
the expressive-head, parallel-ankle humanoid with faster, impact-tolerant legs for running, jumping and landing.
It is built on its own branch, and **nothing about the existing robots changes** (section 3).

---

## 1. Decisions log

| # | Decision (2026-12-18) | Where it applies |
|---|---|---|
| 1 | Backflip is a **stretch check only**: reported, never drives a design choice | §2, G4 |
| 2 | Keep the **expressive head** | §9 |
| 3 | Structure stays **3D-printed PA-CF**; bought hardware (bolts, pins, inserts, bearings, rods, ball studs) stays metal | §10 |
| 4 | **CAN, one 1 Mbit/s bus per leg** | §12 |
| 5 | Mass budget **48 kg** for `humanoid_dynamic` (existing robots keep 45 kg) | §2, §9 |
| 6 | Knee: **shorten the shank**; knee exception **≥ 1.36×** rated with the thermal rule | §5, §6 |
| 7 | Hip roll: **X12-320** with exception **≥ 1.4×** rated with the thermal rule | §4, §5 |
| 8 | Separate branch `wave5/dynamic-legs`, new robot id, existing work untouched | §3 |
| 9 | **No hardware purchases until simulation and analysis are done**; the bench test moves to phase 8, before any build | §8 |
| 10 | Shank: **staggered ankle-motor layout at 275 mm** (phase 1 result; knee flexion ~110°, ankle motors ~1.57× at 48 kg); the 230 mm goal is dropped (decided after phase 1) | §6.1, `docs/progress/wave5-dynamic-legs.md` |
| 11 | Ankle-motor layout (275 mm shank kept): **CAD v0.1**, motor b in front of the shank, from `tools/feasibility/layout_search.py`; ankle motors 1.66× / 1.71× in sizing, push-off speed as today (decided after CAD v0, replaces the layout of row 10) | §6.1, `docs/progress/wave5-dynamic-legs.md` |
| 12 | Drop landing (0.3 m) passes when the robot stays up and the ground force averaged over 20 ms is at most **5× body weight** (decided after the phase 4 training; the first limit, 3× on a single 5 ms step, was met by no policy) | `training/locomotion/demand.py` |
| 13 | **Ankle motors stay X8-120** (decided after the phase 4 checks on real motor limits: walk, run and drop work, also at 90 % strength; the squat jump reaches its pass height only when asked for 0.30 m, with no margin) | `training/locomotion/results/2026-12-18-humanoid-dynamic-rtx4090-demand/README.md` |
| 14 | The jump's landing passes at up to **5× body weight averaged over 20 ms**, like the drop (decided after phase 5; the first real-motor jump policy lands at 5.1–5.9×) | `training/locomotion/demand.py` |
| 15 | **Hip yaw stays X10-200.** The heat after the drop comes from twisted feet, so the drop is retrained to stand relaxed. The **jump is retrained** for 40 V, 15 % margin and 46.9 kg | `[skills.drop_relaxed]` and `[skills.jump_low_battery]` in `training/locomotion/robots/humanoid_dynamic.toml` |

**Still open:** D2 battery cell count. Simulation uses a **provisional 12S pack** (lowest-risk choice for an unknown motor
voltage limit); the bench test in phase 8 confirms or changes it.
**Decisions that may come back to you** (only if a check fails): the knee fallback (§6), the jump target if speed at low
battery voltage falls short (§11), and the motor purchase for the bench test (§8, phase 8, only after simulation).

---

## 2. Goal and requirements

All numbers marked *(provisional)* come from rough hand estimates and are replaced by demand capture (§8, phase 4).

| Requirement | Target |
|---|---|
| Running | **1.5 m/s** (design target); 2 m/s stretch |
| Squat jump | **0.25 m** |
| Drop landing | **0.3 m** |
| Backflip | stretch check only (G4) |
| Mass | ≤ **48 kg** budget, aim ≤ 46.5 kg |
| Static sizing | ≥ 1.5× rated on every leg joint, **except** knee ≥ 1.36× and hip roll ≥ 1.4× under the thermal rule (§5) |
| Dynamic sizing | every motor's peak (torque, speed) inside its torque–speed curve **at the battery's cut-off voltage**, with 15 % margin; RMS torque ≤ **derated** continuous torque (§5); landing torque spikes ≤ the gearbox's momentary limit |
| Landing structure | 5× body weight on one foot (≈ 2.4 kN at 48 kg), safety factor ≥ 2, printed PA-CF properties (§10) |
| Legs | no harmonic drives (slow at 100:1, poor with impacts and back-driving) |
| Joint ranges | as today; **no flip-only ranges** (e.g. no extra hip flexion for a tuck) unless they come free |
| Knee load *(provisional)* | ~95–130 N·m at 3–8 rad/s for the 0.25 m jump at 48 kg; ≥ 9 rad/s under load is the open question (§11) |

---

## 3. Branch, robot and guard rails (keeps earlier work intact)

- **Before branching:** check the local repo for newer, unpushed work on `feat/portal-ui` and `wave4/capabilities-showcase`; plan
  against what is actually there.
- **Branch:** `wave5/dynamic-legs` from `feat/portal-ui`, plus commit 2f3ad46 (the parallel-ankle training TOML). GitHub
  Pages deploys only `feat/portal-ui`, so the live site does not change until you merge.
- **New robot:** id `humanoid_dynamic`, `morphology: "humanoid"` (a new morphology would ripple through the schema, sizing,
  sim and portal). Its own `@model`, its own `HUMANOID_ACTUATORS_DYNAMIC` map, spec, GLB, `sim/humanoid_dynamic/`,
  `training/locomotion/robots/humanoid_dynamic.toml`, `portal/public/capabilities/humanoid_dynamic/`.
- **Picker group:** "Athletic humanoid · dynamic legs" in `portal/src/data/robots.ts` (an optional group field).
- **Shared code** (catalog, spec schema, sizing, `sim/`, `training/locomotion/env.py`, portal types): additive only.
  Every new field optional; every new behaviour opt-in (flag or spec field, default off).
- **Existing robots keep their current behaviour, including the optimistic sim** (no torque–speed clamp). Turning the new
  realism on for them is a separate, later decision.
- **Regression guard (cheap and deterministic):**
  1. `git diff feat/portal-ui -- <existing robots' spec, sim/<id>/, GLB, capability folders>` is empty.
  2. Re-run **sizing** for every existing spec (seconds) and compare the JSON with the committed reports, ignoring
     run metadata (timestamps, commit ids).
  3. Every existing spec still validates against the updated schema.
  Sim rebuilds (~40 min each, collision decomposition) run only for `humanoid_dynamic`.

---

## 4. Leg set v0 (the starting point; demand capture may change it)

| Joint | Today | v0 | Why | Mass Δ / leg |
|---|---|---|---|---|
| Knee | RH-25 (100:1 harmonic) | **X12-320** (20:1 planetary; 320 peak / 85 rated N·m; 100 rpm rated, 125 no-load at 48 V; data unverified) | ~4× the speed, 2.3× the peak | −0.05 kg |
| Hip pitch | X10-200 | **X12-320** | push-off and swing; static need 34.8 N·m → ~2.4× | +0.73 kg |
| Hip roll | RH-25 | **X12-320** (exception ≥ 1.4×) | back-drivable, impact tolerant; ~1.41× at 48 kg | −0.05 kg |
| Hip yaw | X10-200 | **keep X10-200** | its bearing carries the leg's bending moment; no bearing data yet to justify a smaller motor | 0 |
| Ankle a / b | 2× X8-120 (RSU) | **keep 2× X8-120** | 13 rad/s, 105 N·m peak each; margins re-checked with the new layout (§6) | 0 |

Net ≈ +0.6 kg per leg, **+1.3 kg robot** → ~46.2 kg before structure changes.
Research entries (unverified, not in v0): **X15-450** (knee fallback), **RobStride 04** (only for a hip-mounted knee drive, §6 option K).

---

## 5. Exception and thermal rule (knee and hip roll)

A joint below 1.5× rated passes only if **all** hold:
1. Static margin at the **real CAD mass** ≥ its exception (knee 1.36×, hip roll 1.4×).
2. RMS torque ≤ **derated continuous torque** over each G3 skill's 60 s cycle and a 5-minute stand-and-walk cycle.
   Derating starts at **75 % of rated** (motors sit in insulating printed mounts) until the bench test gives a measured value.
3. **Temperature caps** on the bench, over the 5-minute cycle: motor winding under the vendor limit with margin, **and**
   the motor case under a cap set by the print material (from PA-CF heat-deflection/creep data, so flanges don't creep).

If any fails, the joint comes back to you as a decision; it is never waved through.
In the spec: an optional per-joint `margin_target` (`knee: 1.36`, `hip_roll: 1.4`) in `humanoid_dynamic`'s spec only;
sizing reports `pass (exception)` with the reason.

---

## 6. Geometry

### 6.1 Shank shortening (decision 6)
- **Why:** the two X8-120 ankle motors are stacked under the knee: ~320 mm stacked, ~293 mm staggered; today 331 mm.
- **Target** *(provisional, from a 2-point line between two different robots)*: **must-reach ≤ 275 mm** (knee ~1.36× at 48 kg),
  **goal ≤ 230 mm**. Re-derived from the real CAD as soon as layout candidates exist.
- **Layouts:**
  1. **Fore–aft pair** at one height under the knee (front and back of the shank beam). Most promising.
  2. **Up beside the knee, longer rods.** Mass moves up (easier to swing, good for running); check rod buckling and crank angles.
  3. **Side-by-side (axes along Y).** Likely fails: the inboard motor sits ~85 mm in from the leg centre, leaving ~50 mm
     between the legs' motors (legs 220 mm apart). Checked only to confirm.
  4. **Motors turned (axes along X).** Biggest change to the RSU geometry; only if 1–3 fail.
- **Score:** shank length; knee and hip-roll margins at the real CAD mass; ankle range ±40° pitch / ±25° roll with the
  loop closed everywhere (`engine/ankle/rsu.py`) and the pair holding ≥ 65 N·m in each axis; ankle-motor margins at 48 kg;
  interference (stance, squat, swing, splay, the four ankle corners, **leg-to-leg**); leg swing inertia about the hip;
  rod buckling at 5× body weight.
- **Knock-on:** a 60–100 mm shorter shank lowers the hips (robot ~1.22–1.25 m instead of 1.31 m) unless the thigh grows;
  a longer thigh gives some knee lever back, so the study also sweeps thigh length.
- **Knee fallback** (only if no layout reaches ≤ 275 mm; comes back to you as a decision): (a) accept ≥ 1.25× with the
  thermal rule, or (b) X15-450 (heavier, unverified), or (c) option K below.
- **Option K (only if v0 fails a G3 skill):** knee motor moved up beside the hip, driving the knee through a linkage or
  belt with ~1.5–2:1 extra reduction. Lower swing inertia, more knee torque; a bigger CAD change.

### 6.2 Hip width
The X12-320 is 21.5 mm longer than the X10-200 at hip pitch. In `cad/templates/biped.py` that length sets the hip-roll
sweep radius and pushes the hip-roll motor back; `HIP_Y` is fixed at 110 mm. Check interference first; if the hips must widen,
re-size hip roll (its 1.41× has no room) and record the new stance width for training.

---

## 7. Software changes (all additive / opt-in)

| Area | Change |
|---|---|
| `actuators/catalog.json` | New optional fields: `no_load_speed_rpm`, `max_input_voltage_v`, `torque_speed` (points or 2-line model, with the voltage it was measured at), `rotor_inertia_kgm2`, `peak_duration_s`, `gearbox_momentary_nm`, `bearing` ratings, `case_temp_limit_c`, `price_usd`, CAN order code and control modes. Verify X12-320; add X15-450 and RobStride 04 as unverified research entries. |
| `spec/robot-spec.schema.json` + portal types | Optional per-joint `margin_target`; optional picker `group`; `mass_budget_kg: 48` in the new spec; CAN bus/ID per actuator (for wiring and DimOS). |
| `engine/sizing` | `--dynamic` mode: inputs are **captured demand trajectories** (§8, phase 4); scripted motions only as sanity checks. Checks per motor (through `J⁻ᵀ` for the RSU ankle): torque–speed at **cut-off voltage**, RMS vs derated, gearbox momentary limit, power, **bus current at cut-off voltage**, regenerated energy. New `dynamic` block in the report schema; per-skill verdicts. |
| `cad/templates/biped.py`, `humanoid.py` | `HUMANOID_ACTUATORS_DYNAMIC`; leg geometry parameters (thigh, shank, ankle-motor layout); `@model humanoid_dynamic` via `build(head="expressive", ankle="parallel", legs="dynamic")`; print orientation per part (for FEA). |
| `sim/build.py` | Add `humanoid_dynamic` to `ROBOTS`; armature from rotor inertia × ratio²; joint velocity limits; torque–speed clamp in the capability control callbacks, **on only for `humanoid_dynamic`**. |
| `training/locomotion` | `humanoid_dynamic.toml`; torque–speed clamp and CAN latency/jitter randomisation in `env.py`, **enabled by the TOML** (off for existing robots); landing-force penalty and soft-landing reward terms; a "relaxed limits" switch for demand capture. |
| Portal | New picker group and entry; design page shows static and dynamic margins with exceptions marked. |
| Docs | `docs/progress/wave5-dynamic-legs.md`. |

---

## 8. Work order (with the CAD ↔ sizing loop made explicit)

| Phase | What | Output | Effort |
|---|---|---|---|
| 0 | Check local repo; create branch; regression guard (§3) | branch + guard passing on untouched code | 1 day |
| 1 | **Feasibility first:** 1-day CAD check of shank layouts 1 and 2 (6.1) and the hip width (6.2); catalog verification of X12-320 from official docs (speed, max voltage, torque–speed, CAN modes, bearings, price) | go/no-go on ≤ 275 mm; verified or "unpublished" list | 3–4 days |
| 2 | *(moved to phase 8 by decision 9)* | | |
| 3 | CAD v0 + spec + GLB + sim build of `humanoid_dynamic`; stand test; 13 capabilities re-run (re-tune keyframes for the new legs if needed) | a simulated robot | 1 week |
| 4 | **Demand capture:** train walk 1 m/s, run 1.5 m/s, squat jump 0.25 m, drop landing 0.3 m with **relaxed, not removed** motor limits (2× peak torque, 1.5× speed) plus a torque/energy penalty, so the policy finds efficient motions instead of using limitless torque; record joint torque and speed. **Fallback** where RL doesn't learn a skill: trajectory optimisation (centroidal plan + whole-body IK) | demand trajectories per skill | 1.5–2 weeks (+ GPU cost, your go per run) |
| 5 | Dynamic sizing on the demand; change motors or geometry if a check fails → **CAD v1** → repeat 3–5 once | sized leg set v1 | 1–1.5 weeks |
| 6 | Mass (real CAD), FEA on printed PA-CF + coupon tests, electrical sizing | G5, G7, G8 | 1–1.5 weeks |
| 7 | Retrain with real limits; portal entry; progress notes | G3 on real limits, site entry | 1 week |

**Total ≈ 7–9 weeks** if the second loop is light (sizing and CAD tweaks only); **up to ~11 weeks** if it needs a fresh
demand capture. Motor shipping lead time comes on top. After that, dynamic-skill training moves on to the main plan's running and jumping steps.
| 8 | **Bench test before building** (your go to buy; done only after phases 0–7): see "Simulation-first assumptions" below | measured values replace the assumptions; re-run sizing; closes D2 | 1 week + shipping |

### Simulation-first assumptions (decision 9)
Until the bench test, simulation and sizing use **published data plus conservative assumptions**, so the bench test is
more likely to confirm than to overturn the design:
- **Speed:** datasheet torque–speed (linear model if no curve is published) at a **12S** pack's cut-off minus sag (~40 V).
- **Heat:** continuous torque derated to 75 % of rated.
- **Control:** in-motor PD as with an MIT-style frame; latency and jitter randomised generously (up to 5 ms).
- **Bearings, gearbox momentary torque:** published values; where none exist, a conservative estimate from similar motors
  and a request to MyActuator for the data.
- **Ask MyActuator first** (free): torque–speed curves at 48 V and ~40 V, max input voltage, bearing ratings, CAN motion-mode
  frame. Their answers may shrink the bench test.

**What the bench test then checks** (phase 8): CAN mode and gains, bus timing, the real torque–speed curve at your pack voltage,
heat in a printed mount, case temperature vs the PA-CF cap. **Why two motors:** a motor can't measure its own torque–speed
curve; a second motor bolted shaft-to-shaft acts as a controllable brake (a simple dynamometer). One motor alone with a
lever and weights still covers holding torque, heat and CAN, so a one-motor test is the fallback if you'd rather buy one.
Both motors go into the robot afterwards (it needs six X12-320s).
**Risk of simulating first:** if the real motor is weaker than the assumptions, phases 4–7 partly repeat. The
conservative assumptions above are what keep that risk small.

Hardware build and hardware tests come after phase 8, behind G10.

---

## 9. Mass (budget 48 kg, aim ≤ 46.5 kg)

- v0 estimate ≈ 46.2 kg (44.9 + 1.3 from the legs), **before** structure changes. Printed legs need thicker walls for
  landings, so structure may add mass; a shorter shank removes a little.
- **First action:** replace the spec's 1.58× printed-parts scale-up with real CAD masses (phase 3).
- **Levers if over 46.5 kg:** lighter arm links (printed, topology-trimmed), drop wrist roll if unused, savings inside
  the expressive head (lighter mask/shell, smaller servos where they have margin, shorter wiring; ~0.2–0.5 kg), battery
  sized for short dynamic sessions.
- Every kg over 46.5 is reported with its effect on knee and hip-roll margins (~1.4 N·m per kg at the knee).
- The head's mass sits high: it is in the jump references and in an FEA neck case (head deceleration on landing).

---

## 10. Structure (3D-printed PA-CF)

- **Load cases:** landing 5× BW on one foot, jump push-off 3× BW, running 2.5× BW at mid-stance, fall onto the knee,
  neck under landing deceleration.
- **Material model:** anisotropic (across-layer strength ~50–60 % of in-plane), fatigue knock-down for repeated landings,
  print orientation per part from the CAD.
- **Printed-part design:** load paths along the layers; ribs and thicker walls where FEA says; metal heat-set or
  through-bolted inserts at every actuator flange; large fillets at yoke roots; two-sided yokes everywhere.
- **Ankle:** metal ball-stud inserts in a large printed boss on the foot; FEA for stud pull-out; rod buckling at 5× BW.
- **Actuator bearings:** yoke bending moments vs bearing ratings (published, estimated, then measured in phase 8); outboard support
  bearing at hip pitch and knee if needed.
- **Coupons:** print and test the weakest details (yoke root, flange bolt pattern, ball-stud boss) in tension and drop
  tests before trusting the FEA.
- **Software softens the loads:** landing-force penalty and soft-landing reward; a foot-force limit in G3.
- **Feet:** rubber sole, toe/heel bumpers; contact sensing (force sensors or motor current).
- **If a part still fails:** thicker print → a stronger printable material (stronger fibre-filled nylon or continuous-fibre
  printing) → only last, lower the jump/landing targets (comes back to you).

---

### 10.1 Materials compared (for reference; the decision stays 3D-printed)

| | Printed PA-CF (chosen) | Aluminium 6061 plates | Carbon-fibre tubes |
|---|---|---|---|
| Made how | your own FDM printer | laser/waterjet-cut flat plates from an online service; machined parts from a CNC service. **Can't be FDM-printed**; metal 3D printing exists but costs far more than machining | bought as tubes, cut to length, joined with printed or aluminium end fittings |
| Strength / stiffness | lowest; weaker across layers; flexes more | high, same in every direction, predictable in FEA | very stiff and light along the tube |
| Heat | insulates the motors (hence the 75 % derating); softens and creeps when hot | conducts heat away: motors bolted to it may run near full rated torque, which **helps the knee and hip-roll margins** | neutral; joints and adhesives limit temperature |
| Impacts, fatigue | fatigue with repeated landings; can crack at layer lines | tough, well-known fatigue data | strong but brittle under a direct hit or crushing; joints are the weak point |
| Weight | light per part, but needs thick walls for landings | denser, but parts can be thin and pocketed | lightest for beams |
| Iteration speed | hours, at home | days to weeks per order; design must follow the service's rules | fast for beams, slow for joints |
| Cost (rough) | lowest: filament for the legs and pelvis is likely under ~$200 | cut plates typically tens of dollars each, machined parts typically hundreds each; likely several hundred to ~$2k for legs and pelvis | tubes typically tens of dollars each; fittings printed |
| Fits Daedalus's "anyone can build it" goal | best | needs an online order, still maker-friendly for flat plates | fine for beams |

**Perspective:** the six X12-320s will very likely cost more than any structure choice, so materials are not the main cost.
**How this gets decided:** by the numbers, not now. If FEA on printed PA-CF (phase 6) passes with SF ≥ 2 at an acceptable
mass, stay printed. If a part fails, the order in §10 applies; a **hybrid** (printed parts + cut aluminium plates at the
motor flanges, which also cools the motors, or carbon tubes for the thigh/shank beams) is the option that comes back to you.

## 11. Electrical

- **Battery (D2, open):** the cell count follows the X-series **max input voltage** (unknown; provisional 12S until phase 8), with headroom
  for regen spikes. Everything is sized at the pack's **cut-off voltage minus the sag at peak current** (pack internal
  resistance × ~70 A), not at its nominal voltage.
- **Speed at low voltage is the key risk.** Motor speed scales with voltage; the X12-320 has little speed headroom.
  Linear model: torque available at 9 rad/s ≈ 100 N·m at 48 V, ≈ 76 N·m at 43.2 V, ≈ 69 N·m at 42 V.
  If demand capture shows the jump needs more than the motor gives at cut-off, the options (back to you) are: a higher
  cell count if the voltage limit allows, a smaller jump target, or option K.
- **Current:** design case is the 0.25 m jump, ≈ 2–3 kW electrical across both legs → **~50–70 A** at ~43 V
  *(provisional; recomputed in phase 5)*. High-discharge pack and BMS rated for it; per-leg fuse; AS150/XT90-class
  connectors; pre-charge/anti-spark circuit.
- **Regen on landing:** braking resistor/chopper, or a battery/BMS that accepts the charge current; bus over-voltage limit
  below the motors' max input voltage.
- Absolute (dual) encoders on every leg motor (confirm in phase 1).

---

## 12. Comms (CAN, decided)

- One 1 Mbit/s bus per leg (6 motors: hip yaw, roll, pitch, knee, ankle a, ankle b); arms, waist and neck on their own buses.
- Control: if the MyActuator V4 CAN protocol has a one-frame position + velocity + gains + torque mode (ask MyActuator in phase 1; bench-confirmed in phase 8), the
  PD loop runs in the motor; otherwise the plan comes back to you (host-side PD needs a higher rate).
- Budget: ~0.26 ms per motor command + reply → ~300–500 Hz per motor at ≤ 70 % bus load; the policy runs at 50 Hz.
- Wiring: twisted pair, 120 Ω at both ends, ground carried with the cable; bus and ID per motor in the spec (wiring
  diagram and the DimOS connection are generated from it).
- Host: one USB-CAN adapter (gs_usb class; DimOS supports it) or a native CAN port per bus; one thread/process per bus;
  timestamps on every reply.
- Training randomises the measured CAN latency (1–3 ms state age) and timing jitter.
- The connection layer stays bus-agnostic; EtherCAT later only if tests show ~500 Hz limits landing.

---

## 13. Hardware test safety (before any jump or drop on the real robot)

- Gantry or overhead harness that catches a fall but doesn't carry the robot; slack set per test.
- Hardware e-stop that cuts motor power, plus a software stop; tested before every session.
- Current and torque limits ramped up in steps (stand → walk → hop → jump), each step logged.
- Soft-start on power-up; motors enabled one bus at a time.
- Temperature telemetry with automatic stop at the caps of §5.
- Two people for any dynamic test; padded floor.

---

## 14. Gates (go / no-go)

| # | Gate | Pass when |
|---|---|---|
| G0 | Guard | §3 regression guard passes on every commit |
| G1 | Catalog | every leg motor has torque–speed (with its voltage), max input voltage, rotor inertia, gearbox momentary limit and bearing ratings, **published or conservatively estimated** for simulation; **measured** in phase 8 before any build |
| G2 | Static sizing | ≥ 1.5× rated, except knee ≥ 1.36× and hip roll ≥ 1.4× under the §5 rule |
| G3 | Dynamic sizing | walk 1 m/s, run 1.5 m/s, squat jump 0.25 m, drop landing 0.3 m pass at cut-off voltage minus sag, with foot-force limit |
| G4 | Backflip | reported only |
| G5 | Mass | ≤ 48 kg; effect of every kg over 46.5 reported |
| G6 | Sim | `sim/checks.py` PASS for `humanoid_dynamic`; stand test; the 13 capabilities pass |
| G7 | FEA | §10 cases on printed PA-CF, SF ≥ 2; bearing loads in rating; coupons agree with FEA |
| G8 | Electrical | current at cut-off voltage, regen and over-voltage plan signed off |
| G9 | Cost | BOM delta vs today |
| G10 | Hardware safety | §13 in place before any hardware jump or drop |

---

## 15. Knee history (why this robot exists)

The current robot's knee went X10-200 (1.24×, then 1.09× once the parallel ankle forced a 331 mm shank) → X12-320
(1.52× at 41.1 kg, then 1.36× after the arm upgrades; rejected, data unverified) → **RH-25** (1.73×, chosen).
The only rule was "≥ 1.5× rated torque while holding still", which rewards slow, high-ratio motors. The RH-25 (100:1
harmonic, ~3 rad/s, not back-drivable, ~25× the reflected rotor inertia of a 20:1 motor) is right for holding poses and
wrong for running, jumping and landing. The mass budget (45 kg, at 44.9) was the constraint that tipped it:
every kg adds ~1.4 N·m to the knee requirement.

---

## 16. CAN vs EtherCAT (summary of the decision)

CAN: ~300–500 Hz per motor, cheap adapters, simple debugging, already in DimOS, maker-friendly; enough for a 50 Hz policy
with in-motor PD. EtherCAT: 1–4 kHz, synchronised motors, one cable chain; needs a real-time Linux host, an EtherCAT master
and new DimOS code. Chosen: CAN, with a bus-agnostic connection layer.

---

## Roast of v2 (2026-12-18)

All 15 issues from roast 1, all 9 from roast 2 and every contradiction are resolved in the sections above (checked
section by section; old wording such as 42 kg, aluminium, 2 m/s as a design target, 14S, the X8-120 hip yaw and the
long robot id no longer appears). The v2 roast found 7 smaller gaps, **all fixed in place**:

| # | Gap | Fix applied |
|---|---|---|
| V1 | Knee load estimate was for 42 kg | Scaled to 48 kg (~95–130 N·m), still marked provisional |
| V2 | Sizing JSON comparison would trip on timestamps | Guard ignores run metadata |
| V3 | One motor can't measure its own torque–speed curve, and a "stand-and-walk" cycle can't run on a bench | Two motors back to back for torque–speed; lever-and-weights rig replaying the knee profile for heat |
| V4 | "Relaxed limits" with no limit would let the policy demand impossible torque | 2× peak, 1.5× speed, plus a torque/energy penalty |
| V5 | Second loop and shipping time not in the estimate | 7–9 weeks if light, up to ~11 if it needs a new demand capture; shipping on top |
| V6 | Battery voltage sags under a 70 A jump below its resting cut-off | Size at cut-off minus sag; G3 updated |
| V7 | The companion plan (`DAEDALUS_DYNAMIC_SKILLS_AND_DIMOS_PLAN.md`) still has old targets | Pointer added at its top: this v2 wins wherever they differ |

**Verdict: ready to implement**, with one open decision (D2 battery: provisional 12S in simulation, confirmed in phase 8) and three that come back
to you only if a check fails (knee fallback, jump target vs low-voltage speed, structure material if a printed part fails).
