# Demand capture: humanoid_dynamic, four skills, RTX 4090, 2026-12-18

What each skill asks of the leg motors, trained with relaxed motors (2x peak torque, 1.5x speed) and an energy penalty. These policies
show demand; they don't prove that the real motors can do the skills. Commit ec4c323, 137,000 steps/s, Runpod at $0.89/h.

| Skill | Steps | Result (training model / full robot model) |
|---|---|---|
| walk, 1 m/s | 200M | worked / worked: 0.96 m/s in both |
| run, 1.5 m/s | 300M | worked / worked: 1.53 m/s, airborne 5 % / 4 % of the time |
| squat jump, 0.25 m | 250M | **just short** / just short: 4 of 4 jumps, lowest rise 0.210 / 0.202 m (needs 0.225); lands at 7.3 / 5.8x body weight. Corrected, see "The jump on the real motors" |
| drop, 0.3 m | 50.8M of 100M | **did not work**: stays up, lands at 23x body weight |
| drop, 0.3 m, second run | 96.5M of 101.6M | worked / worked: 3.7x / 3.5x body weight averaged over 20 ms (limit 5x) |

One scripted flat-floor rollout per skill and model, no pushes.

## Motor demand (worst side, worst of the two models)
Peak torque / RMS torque / top speed, as % of the real motor's peak torque / rated torque / rated speed.

| Skill | Hip yaw | Hip roll | Hip pitch | Knee | Ankle a | Ankle b |
|---|---|---|---|---|---|---|
| walk | 19 / 11 / 49 | 17 / 26 / 14 | 18 / 29 / 32 | 38 / 37 / 56 | 71 / 52 / 59 | 39 / 27 / 57 |
| run | 36 / 24 / 86 | 31 / 33 / 24 | 29 / 41 / 49 | 49 / 49 / 63 | **118** / 58 / **142** | 72 / 37 / **114** |
| jump | 55 / 22 / **125** | 45 / 45 / 32 | 56 / 35 / 48 | **109** / 58 / **111** | **226** / 41 / **400** | **140** / 34 / **208** |
| drop, second run, 96.5M-step policy | 31 / 84 / 38 | 14 / 29 / 13 | 49 / 32 / 54 | 47 / 36 / 74 | 102 / 33 / 218 | 56 / 26 / 89 |

- **The ankle motors (X8-120) are the limit**, above all motor a. In the jump they are outside their torque-speed line about 1.5 % of the time,
  in the run 0.1 %. The peaks include landing impacts.
- The knee (X12-320) goes slightly over in the jump (109 %, outside its line 0.5-0.7 % of the time); the hips have room in torque.
- RMS torque stays under 60 % of rated everywhere, so these clips don't point to a heating problem.
- The X8-120 and X10-200 lines are an assumption (no published curve); the X12-320 uses the catalog's 48 V points.
- Left and right differ by up to 3x on ankle motor a: the gaits are lopsided.

## The drop
The landing is really hard, not a measurement spike: 10.6x body weight averaged over 20 ms, knees bending only 10-15 deg, the body
sinking 36 mm. Its motor figures say nothing about a soft landing. Causes, found afterwards on the Mac:
- **The penalty was cut off.** `only_positive_rewards` floors each step's score at zero, so an impact of one or two policy steps cost at most those
  steps' rewards, whatever its size. Now `hard_landing` is outside that floor for the drop, squared, and on the force averaged over 20 ms.
- **The policy couldn't see the floor coming.** A soft landing starts bending the knees 70-100 ms before touch-down. Now it is told its foot height
  and falling speed (`sees_height`), which the real robot will have to estimate.

What is possible (scripted landings from 0.3 m, searched for the softest): 4.1-4.2x body weight averaged over 20 ms at real motor limits with free
gains; with the policy's own gains and 20 ms targets 3.9-4.4x (relaxed motors) and about 5.9x (real limits). Landing without bending: 13.4x.
On a single 5 ms step none got below 5.4x, so the 3x pass limit on that figure in `demand.py` looks out of reach. `demand.py` now also reports the
20 ms figure.

## The drop, second run
Same hardware, commit ef39932, 101.6M steps. Landing from 0.3 m, in body weights (training model / full model); none fell in this check:

| Policy | Peak, one step | Averaged over 20 ms | Training score |
|---|---|---|---|
| first run, 50.8M | 23.4 / 22.6 | 10.6 / 10.6 | 15.2 |
| **second run, 96.5M (use this one)** | 5.2 / 5.1 | 3.7 / 3.5 | 15.35 |
| second run, 101.6M (last) | 3.6 / 3.8 | 3.1 / 3.2 | 4.8 (falls often in the training tests) |

- The pass limit is 5x averaged over 20 ms (the user's decision, made after these results; before it was 3x on a single step, which no policy
  meets). The training penalty still aims at 3x averaged over 20 ms. The last policy lands softest but ended on a dip in training, and
  uses up to 150 % of the knee's real peak torque. The 96.5M one keeps every motor at or just over its real peak torque (ankle motor a 102 %).
- The last policy got below the 5.4x that the scripted search reached, so that search was not a true lower bound.
- The score dips every 20-25M steps and recovers: pick a checkpoint, not simply the last policy.
- Hip yaw holds up to 84 % of rated torque (RMS over the 4 s clip): the robot ends in an awkward stance. Needs a longer check for heating.

## The same policies on the real motors
Without retraining, with each leg motor held to its own torque-speed line and the ankles limited at their two crank motors (`motors.py`,
`motor_limits = true`):

| Skill | Training model | Full model, all motors at 90 % |
|---|---|---|
| walk | works, 0.96 m/s | works, 0.93 m/s |
| run | works, 1.53 m/s (full model: 1.53) | works, 1.51 m/s |
| drop | works, 3.7x averaged over 20 ms | works, 3.4x |
| jump | **falls** on the first jump | not run |

So the walk, run and drop don't need stronger ankle motors in these flat-floor checks: the peaks above 100 % were not needed. Ankle motor a still touches its
limit in the run and drop. The X8-120 line is assumed, not published.

## The jump on the real motors
Retrained with `--real-motors` (commit cdc295c, 252M steps, 36 min). Never falls in these checks. Rise of the centre of mass in flight, lowest of 4
jumps, training / full model (pass: 0.225 m):

| Policy | Asked for 0.25 m | Asked for 0.30 m |
|---|---|---|
| first run, relaxed motors (2x torque) | 0.210 / 0.202 m | not run |
| second run, real motors | 0.203 / 0.195 m | **0.238 / 0.227 m** (0.30 is above its training range, 0.10-0.28) |
| second run, real motors at 90 % | not run | 0.225 (rounded; just fails) / 0.218 m |

- **Correction:** the first run was reported as 0.278 / 0.275 m and passing. `demand.py` took the moment the feet unload while dropping into
  the crouch for the take-off. It now uses the longest flight. Neither policy reaches the pass height when asked for 0.25 m.
- **The motors are not the main reason:** with twice the torque the jump is only about 0.01 m higher. The policy jumps about 0.05 m lower
  than asked, and asking for more gives more.
- At 0.25-0.30 m the knee and both ankle motors touch their limits, so there is little margin. Giving this policy 1.4x stronger ankles
  raises the lowest rise to 0.220 m, knees 0.212 m, both 0.235 m (training model, not retrained).
- Landings are hard: 7-10x body weight on one step, 5.1-5.5x averaged over 20 ms. There is no pass limit for the jump's landing.

## Files
Per skill: `run.json`, `metrics.jsonl`, `demand.json` (training model), `demand_full.json` (full model); curves for the finished ones. The drop's files come from its
checkpoint at 50.8M steps, evaluated on the Mac. Policies, traces and videos are git-ignored on the first Mac, in
`training/locomotion/runs/wave5-phase4/`.
