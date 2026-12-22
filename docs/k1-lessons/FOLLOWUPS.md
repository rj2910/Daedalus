# K1 lessons: follow-ups (2026-12-21/22)

Branch `claude/k1-followups`, cut from `claude/k1-lessons-b42b10` at 57953c1 (which stays as it was). Not pushed.
The user's decisions on the items `RESULTS.md` left open, and what was done for each.

| # | Item | Decision | Done |
|---|---|---|---|
| 1 | 24 V X4-36-L shoulder motor on a 48 V bus | Keep the X4-36-L (no catalog motor of similar size is 48 V-rated) | Catalog records its published 20-55 V range; consistency check accepts it |
| 2 | Ankle speed limits: TOML 12.2 / 12.7 vs URDF 4.85 / 6.21 rad/s | One definition, the worst case; then make it better than one number | TOML matches the URDF; speed-aware ankle guard in the runtime |
| 3 | Gains vs the K1 armature rule | No change; then: "provide more details or assume so we can make progress" | Working assumption (armature 0.07-0.5; keep gains); policy checked across the range; see §3 |
| 4 | `sim2sim.py` orientation one physics step behind | Take it from qpos, as `env.py` does | Done; before/after below |
| 5 | Retrain walk with 5-frame history and K1's command ranges | Approved: one RTX 4090, ~30 min, ~$0.50; later `walk_k1_arm` and a `walk_k1` retrain | §5, §6 |

## 1. X4-36-L on the 48 V bus

MyActuator's spec sheet for the RMD-X4-P36-36-E-L (Product Parameters table, read 2026-12-21) gives *Input Voltage 24 V,
Voltage Range 20-55 V*, and its note 2 says that above the rated voltage the operating speed must not exceed the rated
speed. The catalog and every sim already use the rated 83 rpm, so the motor runs within its rating on the 48 V bus with no
model change. The nearest 48 V-rated catalog motor, the X6-60, weighs 0.82 kg against 0.36 kg (about +1.8 kg on each
humanoid's arms); the other small MyActuator models publish no specs that could be read, so no new entry was made.

- `actuators/catalog.json`: `voltage_range_v: [20, 55]`, `max_input_voltage_v: 55` (existing schema fields), the sheet as a
  source, and a note on the speed cap and the sheet's advice to add a capacitor at the supply.
- `tools/consistency.py`: the bus is the voltage most bus motors are rated at; a motor rated otherwise whose
  `voltage_range_v` covers the bus is reported as an info (`catalog/voltage-range`), not a mixed-voltage warning. Test added.
- Consistency check now: 0 errors on every robot; the voltage warning is gone on humanoid, humanoid_expressive,
  humanoid_expressive_parallel_ankle, humanoid_dynamic and biped_arms. The one warning left is humanoid_dynamic's
  unverified X12-320.
- Fixed later (user's request): `engine/sizing/dynamic.py` scaled a motor's speeds by bus / `voltage_v`, so at 48 V it
  credited the X4-36-L with twice its 24 V speed, which the sheet forbids. Now `Motor.speed_scale` scales speeds down below
  the rated voltage and never up above it (test added). The dynamic check covers the legs only, all 48 V-rated: rerunning
  humanoid_dynamic's phase-5 sizing at 40 V with the old and new code gives the same numbers; only the basis note's wording
  changes. `training/locomotion/motors.py` scales by bus / 48 V for every leg motor, which is right while all legs are 48 V.

## 2. Ankle speed

**Definition.** `humanoid_dynamic.toml` now gives the ankle the URDF's speed, 4.85 rad/s pitch and 6.21 rad/s roll: the
worst case over the joint range, the joint speed at which the busier crank motor reaches its rated speed
(`sim/build.py transmission_drives`). A comment in the file says so. `humanoid_expressive_parallel_ankle.toml` sets no
ankle speed, so nothing changed there.

**Where the worst case sits.** It is one corner of the range, toes up 40° and rolled 25° at once (X8-120 cranks, rated
127 rpm = 13.3 rad/s):

| Range | Worst pitch speed | Worst roll speed | Worst peak torque pitch / roll |
|---|---|---|---|
| Full: roll ±25°, pitch ±40° | 4.85 rad/s | 6.21 rad/s | 136 / 149 N·m |
| Roll ±20°, pitch ±35° | 7.05 | 8.55 | 145 / 151 |
| Roll ±15°, pitch ±30° | 8.56 | 9.11 | 153 / 154 |
| Walking: roll ±10°, pitch ±20° | 10.2 | 10.0 | 168 / 158 |
| Neutral | 12.2 | 12.7 | 193 / 186 |

The single number matters less than it looks. A `--real-motors` run (phase 5's walk, the retrain below) already limits each
ankle at its two crank motors along their torque-speed lines (`motors.py`), at every step and angle. The TOML number is
used by runs without real motor limits and goes into the policy contract's `velocity_limit`.

**Better than one number (the recommendation taken).** `deploy/safety.py AnkleTorqueGuard` is now speed-aware: given each
crank motor's torque-speed line (`motor_line`: the catalog curve, or peak / rated / no-load as `motors.py` draws it) and
the joint speeds, a motor driving in the direction it turns gets what its line gives at its own speed, and a braking one
keeps its peak. The ankle is held where its angle requires (about 12 rad/s near neutral) instead of 4.85 rad/s everywhere.
In the MuJoCo stand-in the speed-aware guard replaces the flat joint clip on the ankle joints. `run_mujoco` reports how many
cuts the speed set and the fastest crank speed as a fraction of its no-load speed (`ankle_max_overspeed`, > 1 means
back-driven past what the motor could drive itself, e.g. an impact). Not done (options, with their costs): limiting the
combined corner of the range (less range for rough ground and getting up) and shorter cranks (needs the CAD and the
linkage re-solved).

**Deploy and parity with real motor limits.** For a policy trained with `--real-motors`, `run_mujoco.py` and
`deploy_parity.py` now use training's own motor law (`motors.limited_torque`) through an opt-in `torque_limit` hook on
`MujocoBackend`, so both sides of the parity check use the same law. Phase 5's walk: parity 1.9e-7 rad over 3 s at 1 m/s.

## 3. Gains: the X12-320's inertia, and the working assumption

**The question.** MyActuator's sheet gives the X12-320 an inertia of 12.9 kg cm² (1.29e-3 kg m²) without saying where it
is measured. humanoid_dynamic's model reads it as the rotor's, so the hip roll, hip pitch and knee joints carry
1.29e-3 x 20² = **0.516 kg m²** of armature (`sim/build.py`, `PUBLISHED_ROTOR_INERTIA`). Against that, today's gains
(kp 600-800, kd 10-12) are lightly damped (ζ ≈ 0.3), and the K1 rule (10 Hz, ζ = 2) would ask for kp ≈ 2,000 and kd ≈ 130.

**Neither reading fits well.**

| Reading of 12.9 kg cm² | Armature at the joint | Today's knee gains (kp 800, kd 12) | K1 rule kp / kd |
|---|---|---|---|
| Rotor side (what the model uses) | 0.516 | 6.3 Hz, ζ 0.30 (underdamped) | 2,037 / 130 |
| Halfway | 0.2 | 10.1 Hz, ζ 0.47 | 790 / 50 |
| **Mass-based estimate** (`sim/build.py` for motors with no published value: rotor 10 % of the mass at 30 % of the diameter) | **0.066** | 17.5 Hz, ζ 0.83 (well damped) | 261 / 17 |
| Output side | 0.0013 | 125 Hz, ζ 5.9 (overdamped) | 5 / 0.3 |

- **Output side is not physically possible.** The rotor alone, reflected through 20:1, comes to about 0.07 for a
  124 mm, 2.4 kg motor, about 50x more than 0.0013. The joint's armature cannot be smaller than its rotor's share.
- **Rotor side is high.** It needs a rotor of about 1.3e-3 kg m², 8x the mass-based estimate for the same motor. It is
  also 5-10x what other robots' models use for 20:1 motors of this class: the MuJoCo Menagerie G1 knee is about 0.025,
  quoted from memory and not re-checked. It is not impossible: a heavy rotor near the outer diameter gets close.
- So the true value is most likely **between 0.07 and 0.5**. That is what MyActuator's answer would settle.

**Does it matter for the policies we have? Checked: no, at walking speeds.** I ran phase 5's walk, which was trained with
0.516, through the deploy runtime with the X12-320 joints' armature set to 0.516, 0.2, 0.066 and 0.02. All four walk
for 12 s with no fall and no fault, and track 0.5 and 1.0 m/s the same way (0.47-0.48 and 0.91-0.92 m/s). The lowest
the base dips goes from 0.598 m to 0.578 m. Script and numbers: `followups/arm_sweep.py`, `followups/arm_sweep.json`.

**Working assumption, so the work can go on:**
1. Assume the X12-320's real joint armature is in **0.07-0.5**, most likely near the low end.
2. **Keep today's gains.** At the likely value they are already well damped (ζ ≈ 0.8, like the ankles at 0.9-1.0).
   The K1 rule's kp of about 260 would be softer than today's, so it would gain nothing.
3. **Make the next retrain cover the range** rather than guess one value. Ready, not yet trained: `TaskConfig` gained
   `armature_joints` (a regex, empty = off) and `armature_range` (kg m²). Each simulated robot draws one value in the
   range, shared by the matched joints, since they use the same motor and its inertia is the unknown. It replaces
   the model's value x `armature_scale` on those joints. `[skills.walk_k1_arm]` is `walk_k1` plus
   `armature_joints = "hip_(roll|pitch)|knee"` and `armature_range = [0.066, 0.52]`. Checked:
   - 64 sampled robots get one value each on the six X12-320 joints, 0.076-0.516; every other joint stays at 1.00-1.05x.
   - `walk_k1` matches no joint, so it is unchanged.
   - A CPU smoke run trains, exports (ONNX vs Brax 9.1e-7) and passes deploy parity (3.0e-8 rad).
   - The GPU run (`--preset gpu --skill walk_k1_arm --real-motors`, about 30 min, about $0.50 on one RTX 4090) waits
     for a go.
4. **Settle it on the bench in phase 8.** A step response or free swing of one X12-320 with a known load measures the
   inertia directly, whatever MyActuator says.

## 4. `sim2sim.py` orientation

`d.xmat` comes from the kinematics pass at the start of `mj_step`, so after a step it is one physics step behind `qpos`;
`env.py` and `deploy_parity.py` read the orientation from `qpos`. `sim2sim.py` now does too (gravity observation, logged
body-frame velocity, fall check). Rerun on the phase-5 humanoid_dynamic walk and run policies, the only runs whose weights
are on this machine (the parallel-ankle and RP1 weights are not). Raw results: `followups/sim2sim_{walk,run}_{before,after}.json`.

Mean tracking error vx / vy / wz (m/s, m/s, rad/s); every variant passes unless marked:

| Variant | walk before | walk after | run before | run after |
|---|---|---|---|---|
| training | 0.056 / 0.040 / 0.088 | same | 0.098 / 0.062 / 0.141 | 0.103 / 0.062 / 0.130 |
| full | 0.056 / 0.039 / 0.098 | 0.056 / 0.039 / 0.099 | 0.093 / 0.055 / 0.131 | 0.101 / 0.051 / 0.121 |
| full-default-contacts | 0.057 / 0.039 / 0.086 | same | 0.116 / 0.076 / 0.170 | **fell at 20.2 s of 21** |
| full-weak-motors-85pct | 0.067 / 0.039 / 0.099 | 0.068 / 0.039 / 0.099 | 0.088 / 0.054 / 0.162 | 0.083 / 0.052 / 0.142 |
| full-low-friction-0.5 | 0.056 / 0.039 / 0.098 | 0.056 / 0.039 / 0.099 | 0.093 / 0.055 / 0.131 | 0.101 / 0.051 / 0.121 |
| full-shove-0.5mps-at-8s | 0.061 / 0.046 / 0.100 | 0.061 / 0.047 / 0.100 | 0.092 / 0.060 / 0.133 | 0.101 / 0.058 / 0.127 |
| full-no-self-collision | 0.056 / 0.039 / 0.098 | 0.056 / 0.039 / 0.099 | 0.093 / 0.055 / 0.131 | 0.101 / 0.051 / 0.121 |
| full-feet-only-contacts | 0.056 / 0.039 / 0.098 | 0.056 / 0.039 / 0.099 | 0.093 / 0.055 / 0.131 | 0.101 / 0.051 / 0.121 |
| full-delay-20ms | 0.082 / 0.035 / 0.108 | same | 0.141 / 0.072 / 0.227 | 0.099 / 0.058 / 0.172 |

The walk does not notice. The run moves both ways; its one marginal case, the scene's default soft contacts, now falls a
second before the end. That variant was already the hardest one; the run policy was trained on the lagging-free
observation, so the new numbers are the faithful ones.

## 5. Retrain

`[skills.walk_k1]` on humanoid_dynamic: 5-frame observation history, K1's command ranges (vx -0.8 to 1.5 m/s, vy ±0.5 m/s,
wz ±1.8 rad/s), `--real-motors` (legs on their motors' torque-speed lines at 48 V, ankles at their crank motors), the new
ankle limits, PPO `gpu` preset (200M steps). All numbers: `followups/walk_k1_results.json`.

**Training.** 203M steps in 29 min (136k steps/s). Episodes stayed short (230-360 of 1,000 steps) during the 50M-step
easy-command curriculum, then jumped to 933 at 61M and settled at 984-994; phase 5's walk (vx up to 1.2 m/s, no history)
did the same, a little ahead at 50M (about 360). The run's own scripted 21 s check: no fall, mean error vx 0.056 m/s,
vy 0.035 m/s, wz 0.098 rad/s (phase 5's walk: 0.056 / 0.040 / 0.088 on the same script).

**Export and deploy.**

| Check | Result |
|---|---|
| ONNX vs Brax (256 observations) | 1.97e-6 max difference; 235 inputs (47 x 5), 12 outputs, 1,128 KiB |
| Deploy parity, 3 s at 0.5 / 1.0 / 1.5 m/s | 1.4e-7 / 2.3e-7 / 4.7e-7 rad max joint difference; nothing latched (fails above 1e-4) |
| `run_mujoco`, 10 s at 1.0 m/s | DAMPING to READY at 0.2 s, POLICY at 3.2 s; 340 inferences, 0 rejected, 0 watchdog trips, nothing latched; 5.1 m walked |

**Top speed** (deploy runtime in MuJoCo, steady speed from the extra distance between a 10 s and a 14 s run):

| Commanded vx | 0.5 | 1.0 | 1.2 | 1.5 | 1.8 | 2.0 | -0.5 | -0.8 |
|---|---|---|---|---|---|---|---|---|
| Reached, m/s | 0.48 | 0.94 | 1.14 | **1.32** | 0.97 | 0.35 | -0.50 | -0.73 |

Top speed 1.32 m/s at its trained maximum command of 1.5 m/s (88 %), and 0.73 m/s backward of the -0.8 asked. Above the
trained range (1.8, 2.0) it slows down rather than speeding up, but stays up with no fault. The runtime now clips commands to
the contract's ranges (`velocity_command.ranges`; commit 6f3147f), counted as `commands_clipped`.

**Cost and what happened to these weights.** Pod `c533xm4f7jeh30` (1x RTX 4090, Secure, EU-RO-1, $0.89/h, live price
read before creating it) ran 00:37-01:38 UTC: about $0.90. It was stopped, not deleted, so its disk kept the weights. When
asked to copy them off, it could not be restarted: its host had no free GPU (five tries over about an hour). At the user's
request it was deleted, with its weights, and `walk_k1` was retrained (§6). These numbers stay as that first run's record.

**What went wrong on the pod (fixed there, worth knowing for next time).** The `/workspace` disk filled up: uv's package cache
(the CUDA wheels, about 19 GB with their unpacked copies) was on it, and the first export/parity runs died writing to it with
empty logs. The weights had all been written before. The checks were rerun with the package cache and logs on the
container disk (`/tmp`). `runpod/run_on_pod.sh` puts `UV_CACHE_DIR` on `/workspace` too: fine on a network volume, too big
for a 20 GB pod disk.

## 6. `walk_k1_arm` and the `walk_k1` retrain

Both trained one after the other on one pod, `c81otgn40tnorq` (1x RTX 4090, Secure, EUR-IS-2, **$0.89/h**, live price
read before creating it; 60 GB container disk, no pod disk), 02:24-03:34 UTC: 70 min, **about $1.04**. Code: 39aee08
plus this branch's `env.py`, `train.py` and `humanoid_dynamic.toml` (patch sha1 506aeb28). Both runs were packed, served on
the pod's port 8000 under a random path, downloaded, and checked against their sha256 before the pod was **deleted**. The
account has no pods or volumes left from this work. GPU total for §5-§6: about $1.95; with §7, about $2.70.

The runs are kept outside git, in `training/locomotion/runs/k1-followups/{walk_k1_arm,walk_k1}/` in the main checkout
(about 78 MB each: `policy_latest.params`, 21 checkpoints, `ckpt/`, metrics, eval, `export/`; `run.pod.json` is the run
record as written on the pod, `run.json` points `robot_config` at this checkout's file). Backed up outside the repo, on the same Mac, in
`~/Backups/daedalus/k1-walks-2026-12-22/` (both folders, the pod archives, a README and `SHA256SUMS` for all 580 files,
checked against the originals). The numbers are in
`followups/walk_k1_arm/` and `followups/walk_k1_retrain/`. Export, parity and the deploy checks ran on this Mac.

| | `walk_k1_arm` (armature 0.066-0.52 on the X12-320 joints) | `walk_k1` retrain | `walk_k1` first run (§5) |
|---|---|---|---|
| Training | 203M steps, 31 min; final vel_err 0.164 m/s | 203M, 31 min; 0.161 | 203M, 29 min; 0.162 |
| Scripted 21 s check | no fall; error vx 0.061, vy 0.036, wz 0.118 | no fall; 0.056 / 0.040 / 0.083 | no fall; 0.056 / 0.035 / 0.098 |
| ONNX vs Brax | 2.9e-6 | 1.3e-6 | 2.0e-6 |
| Deploy parity 0.5 / 1.0 / 1.5 m/s, rad | 1.8e-7 / 3.8e-7 / 1.2e-6 | 1.2e-7 / 3.1e-7 / 2.6e-7 | 1.4e-7 / 2.3e-7 / 4.7e-7 |
| `run_mujoco` 10 s at 1.0 m/s | POLICY, no faults, 5.5 m | POLICY, no faults, 5.4 m | POLICY, no faults, 5.1 m |

**Top speed** (same method as §5; the runtime now clips commands above 1.5 m/s):

| Commanded vx | 0.5 | 1.0 | 1.2 | 1.5 | 1.8 | 2.0 | -0.5 | -0.8 |
|---|---|---|---|---|---|---|---|---|
| `walk_k1_arm` | 0.52 | 1.01 | 1.19 | **1.44** | 1.44 | 1.44 | -0.48 | -0.74 |
| `walk_k1` retrain | 0.50 | 0.99 | 1.17 | **1.43** | 1.43 | 1.43 | -0.45 | -0.70 |
| `walk_k1` first run (no clipping) | 0.48 | 0.94 | 1.14 | 1.32 | 0.97 | 0.35 | -0.50 | -0.73 |

With clipping, 1.8 and 2.0 m/s commands reach the policy as 1.5 (489 clipped commands per run) and the speed holds at its
top, where the unclipped first run slowed to 0.35 m/s. The retrain (same settings) is faster than the first run: 1.43 against
1.32 m/s. The training's random stream changed when `armature_range` added a key split, so this is a different draw, and the
gap is run-to-run spread, not a code effect. One run per setting is not enough to rank the two by top speed.

**X12-320 armature sweep** (`followups/arm_sweep.py`, the same policy with the six X12-320 joints' armature changed;
steady speed at 0.5 / 1.0 m/s; no fall or fault anywhere):

| Armature, kg m² | 0.516 (model) | 0.2 | 0.066 (mass estimate) | 0.02 |
|---|---|---|---|---|
| `walk_k1_arm` | 0.52 / 1.01 | 0.52 / 1.00 | 0.51 / 1.00 | 0.52 / 1.00 |
| `walk_k1` retrain | 0.50 / 0.99 | 0.47 / 0.95 | 0.46 / 0.93 | 0.47 / 0.93 |

This is what the randomization is for. `walk_k1`, trained at 0.516 only, loses 6-8 % of its speed when the joints are
lighter. `walk_k1_arm` tracks the command within 1 % across the whole range and below it (0.02). Whatever MyActuator
answers, **`walk_k1_arm` is the walk to deploy**.

## 7. The run, retrained with the new ankle limit

Before merging, the user asked whether the stricter ankle speed limit (§2) hurts humanoid_dynamic's other skills. The
skill that pushes the ankles hardest is the run, so it was retrained exactly as in phase 5:
- `--skill run --real-motors`, 300M steps, vx 0-1.8 m/s;
- code 39aee08 plus this branch's training files;
- the only intended difference is the TOML's ankle limit (4.85 / 6.21 rad/s, was 12.2 / 12.7).

Where it ran: pod `9c5qjnb2dntl64` (1x RTX 4090, Secure, EUR-IS-2, **$0.89/h**, live price read first), 04:02-04:53 UTC,
51 min, **about $0.76**. The run was downloaded and its sha256 checked before the pod was deleted. The run folder is
`training/locomotion/runs/k1-followups/run_ankle/`, outside git, and is also in the backup folder (`~/Backups/daedalus/k1-walks-2026-12-22/`, checksums verified). The numbers are in `followups/run_ankle/`.

**First, the phase-5 run under the new limit, with no retraining.** Exported once with the old TOML and once with the new
one, then put through the same deploy checks. The two results are identical to every printed decimal:
- parity 1.5e-7 / 3.0e-7 / 1.8e-7 rad at 1.0 / 1.5 / 1.8 m/s;
- 7.4 m in the 10 s `run_mujoco`;
- steady speed 0.52 / 1.04 / 1.52 / 1.51 m/s at 0.5 / 1.0 / 1.5 / 1.8;
- no ankle guard cuts.

Why: with `--real-motors` each ankle is limited at its two crank motors' torque-speed lines, which bite before the joint
speed number does. So the TOML's ankle velocity never decides anything for these policies.

**The retrain.**

| | Run retrained (new limit) | Phase-5 run (old limit) |
|---|---|---|
| Training | 301M steps, 43 min; episodes 996 of 1,000 at the end, vel_err 0.114 m/s | 300M steps |
| Scripted 21 s check | no fall; error vx 0.116, vy 0.057, wz 0.144 | (not kept) |
| Demand capture, 1.5 m/s run | worked: 1.50 m/s reached, 4.8 % flight, peak ground force 4.95 body weights | 1.51-1.52 m/s (phase-5 sizing) |
| ONNX vs Brax | 2.7e-6 | |
| Deploy parity 1.0 / 1.5 / 1.8 m/s, rad | 1.1e-7 / 5.0e-7 / 2.7e-7, nothing latched | 1.5e-7 / 3.0e-7 / 1.8e-7 |
| `run_mujoco`, 10 s at 1.5 m/s | POLICY, no faults, 0 ankle cuts, 8.0 m | POLICY, no faults, 7.4 m |

| Commanded vx, m/s | 0.5 | 1.0 | 1.5 | 1.8 |
|---|---|---|---|---|
| Run retrained (new limit) | 0.51 | 1.02 | 1.48 | **1.76** |
| Phase-5 run | 0.52 | 1.04 | **1.52** | 1.51 |

**The new limit costs the run nothing.** The retrain reaches 1.48 m/s at the 1.5 command (the phase-5 run 1.52) and runs
faster at the top of its range: 1.76 m/s at 1.8, where the phase-5 run topped out at 1.51. The ankle crank motor reaches
its peak torque in the 1.5 m/s run here too, as it did in phase 5 ("touches its limit"). As with the walks, one run each
is not enough to call the 1.8 m/s gain a real improvement; it is at least no loss.

## Tests (after the last change)

| Suite | Result |
|---|---|
| G0 guard (`tools/regression_guard.py --base 39aee08`) | **FAIL, expected** (see below) |
| `spec/validate.py` | OK |
| `sim/tests` | 43 pass |
| `engine` (Python 3.12, with jsonschema and mujoco) | 57 pass (1 added with the 48 V speed fix) |
| `corrections` (Python 3.12, with jsonschema and mujoco) | 9 pass |
| `tools/tests` | 11 pass (1 new) |
| `deploy/tests` | 26 pass (3 new; the command-clipping test came after this table was first written) |

**G0.** Check 1 (existing robots' files unchanged) fails on one file, `training/locomotion/robots/humanoid_dynamic.toml`:
the ankle speed limits the user asked to fix, and the additive `[skills.walk_k1]` table. The user accepted this as expected
(2026-12-22). Check 2 (sizing re-runs) passes: 10 identical, the 2 humanoid reports stale at the base as before, biped_arms
skipped (its recorded input file is missing from the repo, as before). Check 3 (specs and catalog validate) passes.
The catalog change alters no sizing output.

## Commits

| Commit | What |
|---|---|
| 9bf18ac | humanoid_dynamic ankle speed limits use the worst-case definition (item 2) |
| ee0b013 | `sim2sim.py` reads root orientation from qpos; before/after JSON (item 4) |
| f4b1f0d | deploy stand-in and parity check model the real motor lines for `--real-motors` runs |
| 417fc68 | `[skills.walk_k1]`; `train.py` skips the single-frame demand capture for history runs (item 5) |
| 476ac98 | X4-36-L stays on the 48 V bus; catalog voltage range; consistency check (item 1) |
| 1ea6fa9 | speed-aware ankle guard at the crank motors (item 2, better than one number) |
| 1b77d57 | `FOLLOWUPS.md`, `followups/walk_k1_results.json` |
| 6f3147f | runtime clips the operator's command to the policy's trained ranges (test added) |
| e2f43d2, c2662f0 | gains working assumption and armature sweep (§3); test count |
| 05891b5 | opt-in armature range in training, `[skills.walk_k1_arm]` (§3) |
| 28bc039 | `walk_k1_arm` and `walk_k1` retrain results (§6) |
| 4ff79d6 | dynamic sizing no longer credits a motor with extra speed above its rated voltage (§1) |
| 8f6d412 | backup location of the trained walks |
| (this) | run retrained with the new ankle limit (§7) |

## Left for the user

- **Nothing left on Runpod.** Both pods are deleted; the two new runs' weights are on this Mac (§6), outside git, with a
  backup in `~/Backups/daedalus/k1-walks-2026-12-22/`. It is on the same disk, so copy it to another drive or cloud storage
  to protect against a disk failure.
- **Gains:** working assumption in §3 (keep today's gains). `walk_k1_arm` is trained and holds its speed across the X12-320
  armature range (§6); bench-measure the inertia in phase 8 anyway.
- **Ankle range or crank geometry** (the two options not taken in item 2), if more ankle speed is wanted near the corner.
- **Not pushed, no PR:** both `claude/k1-lessons-b42b10` and `claude/k1-followups` are local.
