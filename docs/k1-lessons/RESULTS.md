# K1 lessons: what was done, and the results

Branch `claude/k1-lessons-b42b10` (from `wave5/dynamic-legs` @ 39aee08), 2026-12-21. The plan is in
[ANALYSIS.md](ANALYSIS.md); this covers its P1 items 1–6. Everything is new files or opt-in code: no existing robot's
files or trained behaviour changed, and nothing used a GPU, Runpod, a push or a pull request.

> **Follow-ups (2026-12-22, branch `claude/k1-followups`):** the user's decisions on the items left open below, the
> retrained walk with 5-frame history and K1's command ranges, and its results: [FOLLOWUPS.md](FOLLOWUPS.md).

## 1. Cross-file consistency check (`tools/consistency.py`, K1 lesson 10)

Compares each robot's spec, catalog entries, MJCF, URDF, build report and training TOML: joint names, ranges, torque
limits, speeds, armature, PD rule coverage, default pose, joint regexes, unverified or placeholder actuators, bus voltages.

| Robot | Errors | Warnings | Notes |
|---|---|---|---|
| arm, bimanual, biped, expressive_head | 0 | 0 | 0 |
| biped_arms, humanoid, humanoid_expressive | 0 | 1 | 0 |
| humanoid_expressive_parallel_ankle | 0 | 1 | 2 |
| humanoid_dynamic | 0 | 6 | 0 |

What it found (none is a bug that breaks something today; all go to the user, nothing was changed):

- **A 24 V motor on the 48 V line.** Every humanoid and `biped_arms` uses the `myactuator-x4-36-l` (24 V) next to 48 V
  MyActuator motors. The K1 runs everything on one 48 V pack. Either a 24 V rail is needed or that joint should move
  to a 48 V motor.
- **The parallel ankles' speed limit differs by 2.5x between training and the URDF.** `humanoid_dynamic.toml` gives
  ankle pitch / roll 12.2 / 12.7 rad/s ("near neutral at rated motor speed"); the URDF has 4.85 / 6.21 rad/s ("where the
  busier motor reaches rated speed, worst case", `sim/build.py transmission_drives`). Runs with `--real-motors` /
  `motor_limits = true` limit the two crank motors directly (`motors.py`), so this matters only for the relaxed
  demand-capture runs, but the two files should say which definition they use.
- `humanoid_expressive_parallel_ankle.toml` gives the elbow (X6-60, 60 N m) 34 N m because one `[[pd]]` rule covers
  shoulder yaw and elbow. Harmless (the arms are held), noted.
- `myactuator-x12-320` is still `verified: false` (open decision 3 in the wave 5 hand-off).

Tests: `tools/tests/test_consistency.py`, 10 pass (every robot has 0 errors; a broken TOML is caught).

## 2. Policy export and contract (`training/locomotion/export_policy.py`, `deploy/contract.py`, K1 lesson 2)

A run folder becomes `export/policy.onnx` (normaliser folded in; one float32 input, one output) and
`export/policy_contract.json`: the policy's joints by name in policy order with default angle, kp, kd, torque limit,
speed limit, **position limits** and armature; the joints it does not drive; rates; action mapping; the observation term
by term with scales and history; training's fall limits; the sensors it assumes (the drop skill's `sees_height` is
listed as a sensor requirement); the ONNX file's sha256. Values are float64 as trained, not rounded as in K1's yaml.

- Export check on a `humanoid_dynamic` smoke run: ONNX vs Brax inference, max difference **8.9e-7** over 256
  observations (the export refuses to write above 1e-5).
- `deploy/contract.py` rejects: wrong history/size, default pose outside a limit, duplicate names, a different ONNX file
  (hash), unknown observation terms, non-finite numbers, an unsupported version, an ONNX graph whose shapes disagree
  (tests).

## 3. Opt-in observation history (`obs_history` in `[task]`, K1 lesson 1)

`training/locomotion/env.py`: the actor sees the last `obs_history` frames, oldest first; at reset every slot holds the
first frame; after a fall Brax's auto-reset puts the reset observation back, so a new episode starts clean. The critic
keeps one frame. Default 1.

- **Default unchanged:** a smoke run of `humanoid_dynamic` after the change gives a byte-identical policy to one before it
  (`policy_latest.params` sha1 e2394db2… both times).
- **History 5:** a smoke run with `obs_history = 5` trains, exports (ONNX vs Brax 9.4e-7; contract: history 5, input 235)
  and runs through the deploy runtime in MuJoCo (DAMPING → READY → POLICY, 140 inferences in 2.8 s, no faults).
- `sim2sim.py` builds a single-frame observation, so it now stops with a clear message for `obs_history > 1` and points to
  `deploy_parity.py` / `deploy/run_mujoco.py`, which follow the contract.

## 4. Gains report (`training/locomotion/gains.py`, K1 lesson 3)

Today's gains against the K1 rule kp = I·ω², kd = 2ζ·I·ω (10 Hz, ζ = 2), with I the joint's armature in the model:

| humanoid_dynamic | armature kg m² | kp / kd now | f / ζ now (armature only) | K1 rule kp / kd |
|---|---|---|---|---|
| hip yaw (X10-200) | 0.045 | 500 / 8 | 16.7 Hz / 0.84 | 179 / 11 |
| hip roll (X12-320) | 0.516 | 600 / 10 | 5.4 Hz / **0.28** | 2037 / 130 |
| hip pitch, knee (X12-320) | 0.516 | 800 / 12 | 6.3 Hz / **0.30** | 2037 / 130 |
| ankle pitch / roll (2× X8-120, linkage) | 0.044 / 0.043 | 600 / 10, 450 / 8 | 18.7 / 16.4 Hz, ζ 0.98 / 0.91 | 172 / 11, 168 / 11 |
| wrist, neck | 0.026 | 8 / 0.2 | 2.8 Hz / 0.22 | 101 / 6.5 |

**Finding:** the X12-320 joints are lightly damped against their own rotor inertia (ζ ≈ 0.3; the K1 rule would use about
10x the kd). The links add inertia, which lowers the frequency further. This rests on the open question to MyActuator
whether 12.9 kg cm² is rotor or output side (hand-off decision 4): if output side, the armature is 400x smaller and the
same gains are heavily overdamped. The walk, run, jump and drop policies trained fine with today's gains, so this is a
question for the bench test, not a reason to retrain now. The parallel-ankle robot's RH-25 knee and hip roll are lower
still (ζ ≈ 0.18).

## 5. Reference runtime and safety layer (`deploy/`, K1 lessons 4, 5, 6)

See [`deploy/README.md`](../../deploy/README.md). Fixed tick order (sense → decide → act → command); policy timed from
the clock with the remainder kept and a backlog dropped; first-frame history fill and rollback of a rejected step;
latching mode machine (DAMPING → READY 3 s → POLICY; any fault latches DAMPING with kp 0, kd 3 until cleared in
DAMPING); sensor validation (finite, quaternion norm 0.9–1.1, all joints, 50 ms staleness); heartbeat lease (0.2 s);
fall angle 45°; motion entry check; a torque guard that caps a parallel ankle at its two crank motors through
`engine/ankle/rsu.py`; MIT-style per-joint commands; and a MuJoCo backend whose motors drop to damping if a command is
older than 50 ms.

- **Parity:** `deploy_parity.py` runs the same robot from the same state through env.py's observation + Brax and through
  the runtime + ONNX + backend: max joint difference **3.1e-8 rad**, max action difference 1.8e-7, over 150 policy steps
  (3 s) of the smoke policy. The history-5 smoke policy: 3.0e-8 rad, so env.py's history and the runtime's `ObsHistory` lay
  frames out the same way.
- **End to end:** `deploy/run_mujoco.py` on the smoke export: DAMPING → READY at 0.2 s → POLICY at 3.2 s, 240 inferences
  in 4.8 s (50 Hz), no faults, no watchdog trips (the smoke policy only stands).
- Tests: `deploy/tests/test_deploy.py`, **23 pass**.
- **Side finding:** `sim2sim.py` takes the body orientation from `d.xmat`, which MuJoCo computes before integrating, so its
  gravity observation is one physics step (2–5 ms) older than the one training (`env.py`, from `qpos`) uses. The parity
  check matched only after using `qpos`. Small, but a real training/test mismatch; `sim2sim.py` was not changed.

## 6. Gantry scene (`sim/gantry.py`, K1 lesson 6)

Built in memory from each robot's own `scene.xml` (no new file in any robot folder, so the G0 file check holds): a mocap
hook at 0.9 m welded to the root body; release and lower in code. Check on every built floating-base robot (hang 2 s,
release, land):

| Robot | Root drift hanging | Lowest point clear of the floor | Floor contacts after release |
|---|---|---|---|
| humanoid_dynamic | 0.3 mm | 0.11 m | 8 (pelvis 0.90 → 0.66 m, standing) |
| humanoid_expressive_parallel_ankle | 0.3 mm | 0.06 m | 8 |
| humanoid, humanoid_expressive | 0.3 mm | 0.07 m | 2 |
| biped | 0.5 mm | 0.10 m | 8 |

Test: `sim/tests/test_gantry.py`, 5 pass under both the documented sim test command (Python 3.8, MuJoCo 3.2.3) and
Python 3.12 / MuJoCo 4.2.

## Regression

All run after the last code commit:

| Check | Result |
|---|---|
| G0 guard, `uv run tools/regression_guard.py --base 39aee08` | **PASS**: no existing robot's files changed; sizing re-runs identical (the two `humanoid` reports were already stale at the base, `biped_arms` skipped for a missing overrides file, as before); specs and catalog validate |
| `spec/validate.py` | OK |
| `sim/tests` (documented command) | 43 pass (38 existing + 5 gantry) |
| `engine` tests (Python 3.12) | 56 pass |
| `corrections/tests` (Python 3.12) | 9 pass |
| `tools/tests` | 10 pass |
| `deploy/tests` | 23 pass |
| Default `obs_history` | smoke policy byte-identical before and after |

The engine and corrections suites fail to collect on the default Python 3.8 (`list[...]` annotations), before and
after this branch; run them with `--python 3.12`.

## Deferred (needs the user)

- **Retrain with `obs_history = 5` and K1's omnidirectional ranges** (vx −0.8…1.5, vy ±0.5, wz ±1.8), export, and run
  through `deploy_parity.py` and `deploy/run_mujoco.py`. One 200M-step walk run: about 30 min, about $0.50 on an RTX 4090
  at $0.89/h.
- **Gains:** keep today's or move toward the armature rule (needs retraining); first get MyActuator's answer on the
  rotor inertia.
- **24 V shoulder motor** on the 48 V humanoids: add a 24 V rail or change the motor.
- **Ankle speed definition** in `humanoid_dynamic.toml` vs the URDF.
- **`sim2sim.py` orientation lag:** switch it to `qpos` (changes its outputs slightly for every robot, so it was left alone).
- Terrain curriculum, get-up skill, motion imitation, the hardware runtime (CAN, real-time thread, stop process), the
  motor-side watchdog setting, metal brackets (streamlined plan), and an `electronics` block in the spec schema.
