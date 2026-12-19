# Streamlined humanoid: motors and servos to order

**Do not order the full set yet.** Order one of each first and check it against the parts. Prices seen on 18 Dec 2026 are from resellers,
not quotes; MyActuator has not been asked for a price. State of the checks: see `handoff/streamlined/HANDOFF.md`.

| Qty | Exact model | Where | Maker's 3D file | Output screws in our parts | Body mount |
|---|---|---|---|---|---|
| 8 | MyActuator RMD-X8-P20-120-E (V4) | hip yaw, ankles, waist lean | fits | cut: 12 x M4 (hip yaw 9) + 2 pins of 4 mm | 10 x M3 countersunk |
| 5 | MyActuator RMD-X6-P20-60-E (V4) | shoulder pitch and roll, waist yaw | fits | cut: 12 x M4 (waist yaw 8) | 10 x M3 countersunk |
| 4 | MyActuator RMD-X10-P20-200-E (V4.1) | hip pitch, knees | fits | cut: 12 x M5 + 3 pins of 4 mm | 16 x M4 |
| 4 | MyActuator RMD-X4-P36-36-E-L (V4.1) | shoulder yaw, elbows | fits | cut: 6 x M3 + 3 pins of 3 mm | 6 x M3 countersunk |
| 2 | MyActuator EPS-RH-25-100-E-N-D | hip roll | fits | cut: 16 x M4 | 8 x M4, through |
| 8 | Feetech STS3250 (ST-3250-C001), 12 V | wrists, neck | fits (parts redrawn) | hole for the M3 shaft screw; spline still to be cut | 4 x M2 |
| 12 | Feetech STS3032 (ST-3032-C001), 6 V | fingers and thumbs | fits (palm now 35 mm) | finger drive not designed | 4 x M2 |
| 4 | Ball bearing 6902-2RS, 15 x 28 x 7 mm | hip roll, knee (side away from the motor's output) | standard size | press fit, M4 screw and washer | - |
| 4 | Ball bearing 6901-2RS, 12 x 24 x 6 mm | shoulder roll, elbow (same) | standard size | press fit, M4 screw and washer | - |

Screws: class 12.9, dry, tightened to 75 % of proof load. Friction alone then holds 2.0 to 4.2 times peak torque, except the X4 joints
at 1.1 times, which is why their three pins must be fitted. Hand calculation with friction 0.15, torque only (no bending from the limb).

Why STS3032 for the fingers: 1 kg hooked over four fingers needs about 0.15 N.m each. STS3032 gives 0.147 N.m continuously and
0.44 at stall; the SCS0009 gives 0.069 and 0.23. It is about right, not generous: holding 1 kg for long needs a 2:1 reduction at the finger.
Seen at about USD 40 each (12 pieces: about USD 480, before shipping), some sellers out of stock.

Screws between our own parts: hip pitch rings 8 x M3 each, hip yaw cups 4 x M5 each, shin plates 8 x M3 each, shoulder rings 8 x M3
countersunk each, waist frame 8 x M4, waist yaw cup 4 x M5, shoulder yaw cups 4 x M4 each, hand mounts 6 x M3 each.
