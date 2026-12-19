# Demand capture: humanoid_dynamic, four skills, RTX 4090, 2026-12-18

What each skill asks of the leg motors, trained with relaxed motors (2x peak torque, 1.5x speed) and an energy penalty. These policies
show demand; they don't prove that the real motors can do the skills. Commit ec4c323, 137,000 steps/s, Runpod at $0.89/h.

| Skill | Steps | Result (training model / full robot model) |
|---|---|---|
| walk, 1 m/s | 200M | worked / worked: 0.96 m/s in both |
| run, 1.5 m/s | 300M | worked / worked: 1.53 m/s, airborne 5 % / 4 % of the time |
| squat jump, 0.25 m | 250M | worked / worked: 4 of 4 jumps, lowest rise 0.278 / 0.275 m; lands at 7.3 / 5.8x body weight |
| drop, 0.3 m | 50.8M of 100M | **did not work**: stays up, lands at 23x body weight (limit 3x) |

One scripted flat-floor rollout per skill and model, no pushes.

## Motor demand (worst side, worst of the two models)
Peak torque / RMS torque / top speed, as % of the real motor's peak torque / rated torque / rated speed.

| Skill | Hip yaw | Hip roll | Hip pitch | Knee | Ankle a | Ankle b |
|---|---|---|---|---|---|---|
| walk | 19 / 11 / 49 | 17 / 26 / 14 | 18 / 29 / 32 | 38 / 37 / 56 | 71 / 52 / 59 | 39 / 27 / 57 |
| run | 36 / 24 / 86 | 31 / 33 / 24 | 29 / 41 / 49 | 49 / 49 / 63 | **118** / 58 / **142** | 72 / 37 / **114** |
| jump | 55 / 22 / **125** | 45 / 45 / 32 | 56 / 35 / 48 | **109** / 58 / **111** | **226** / 41 / **400** | **140** / 34 / **208** |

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
20 ms figure. Not retrained yet.

## Files
Per skill: `run.json`, `metrics.jsonl`, `demand.json` (training model), `demand_full.json` (full model); curves for the finished ones. The drop's files come from its
checkpoint at 50.8M steps, evaluated on the Mac. Policies, traces and videos are git-ignored on the first Mac, in
`training/locomotion/runs/wave5-phase4/`.
