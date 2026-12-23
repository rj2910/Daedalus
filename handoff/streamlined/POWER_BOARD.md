# Power board (23 Dec 2026)

No bought board has what this robot needs together: sixteen fused 48 V motor feeds (since 23 Dec split over two boards: 7 here, 11 on the leg board), a 50 A main fuse, pre-charge for the motor relay,
a brake switch and resistor, and the 12 V, 6 V and computer converters. So this is a **custom board, defined here** and drawn in
`cad/templates/streamlined.py` (`PB_*`, `power_board()`). The circuit and parts are **our proposal**. Each figure below is marked
with where it comes from. Nothing is bought, laid out or tested.

## Place and fixing (drawn)

- It stands upright inside the back panel, parts facing forward: board y ±88 mm, z 1012 to 1102 mm, back face at x -66.
  - The panel's inner face is at x -71, so the board stands 5 mm off it.
  - It sits under the panel's upper screw strip (z 1105) and above the battery (top z 1001.8).
- It is held by five M3 × 6 cap-head screws into heat-set inserts. The inserts sit in five printed bosses (Ø8 mm) inside the panel,
  at y ±83 / z 1017 and 1097, and at y 0 / z 1017.
  - It comes off with the panel. Unplug the feeds first: the assembly guide's "Close the back" step connects them.
- The power feed routes start at its feed pads (`streamlined_cables.py`, `POWER_START`), on the middle line, as the connection plan asked.
- Behind the computer and the bus board (z below 1043) only low parts fit, 6 mm tall. Above them the parts may reach forward to the
  shoulder motors.
- Checked in the CAD, at 25 poses: no clashes. The closest parts:
  - the computer, 1.2 mm under the computer converter;
  - the shoulder motors, 2.4 mm in front of the outer fuses;
  - the torso, 3.0 mm;
  - the bus board, 3.4 mm;
  - the neck servo, 6.8 mm.

## Circuit (proposal)

| Block | What | Source of the figures |
|---|---|---|
| Input | Battery lead, XT90-S, to two M5 studs (battery +, -) | plug: connection plan (#40) |
| Main fuse | MIDI 50 A, 58 V DC, in a bolt-down holder on the board. It breaks 1 kA at 58 V DC (2 kA only at 32 V); the robot's fault current is 304 A, 3.3x under | OptiFuse MIDA sheet, read by the electrical session (#49) |
| Always-on branch | After the main fuse, before the relay: the computer converter (fused 3 A) and the relay coil supply (fused 2 A) | connection plan (#40) |
| Relay | Out through two M5 studs to the TE Kilovac LEV100A4ANG in the chest, and back | relay: parts list |
| Pre-charge | A small relay and a 47 Ω resistor across the main relay, run by a sequencer (below). Today, with no pre-charge, closing the relay draws up to about 260 A | 260 A, 141 ms: electrical model (#48) |
| Motor bus | 1000 µF 100 V capacitor, TVS clamp, a 10 kΩ 1 W bleed resistor, and the brake switch (below) | 52 V: connection plan and electrical model (#48) |
| Feeds | 7 MINI 58 V fuses in PCB holders: the waist pair, both shoulders, both arms (sizes as in the feed table), and two 30 A for the leg board's supply pairs. Feed wires soldered to pads, with tie slots for strain relief. (Until 23 Dec all 16 motor feeds were here; see the leg board below) | fuses: Littelfuse 997 series (parts list); sizes: feed table |
| 12 V | Bel Power SQE48T20120 eighth brick: 36 to 75 V in (80 V continuous, 100 V for 100 ms at most), 12 V 20 A, 240 W, 94.2 % at 48 V; 11.18 mm tall, 32 g. It starts at about 35 V and stops below about 33 V. For the wrist and neck servos (10 to 15 A in use) and the 6 V module | Bel's datasheet, `vendor/bel/SQE48T20120_DS.pdf` (downloaded 23 Dec with the owner's yes) |
| 6 V | Pololu D42V110F6, fed from the 12 V line: 6 to 60 V in, 6 V 11 A (at 42 V in), 31.8 × 43.2 × 9 mm, four M2 holes. For the finger servos | Pololu product page, read 23 Dec |
| Computer | Always on. **Proposed 23 Dec:** Mean Well RSDW40G-12, 18-75 V in, 12 V 3.33 A (40 W), 2 × 1 inch board mount, in the eighth-brick space kept for it. Its datasheet is not read yet (figures from distributor pages). The kit's DC jack J16 takes 9-20 V (NVIDIA SP-11324-001 v1.3, p27; a 19 V supply comes with it): 12 V sits in the middle. The kit draws 7 to 25 W plus its USB loads, so 40 W leaves about 1.4x. It must ride the same sags as the relay coil supply (18 V minimum in; S3a's lowest bus at the 42 V floor is 21.9 V cold) | NVIDIA carrier spec, read 23 Dec |

**Board:** two-layer FR4, 4 oz copper, 176 × 90 mm. The 48 V input and the feed side carry up to 50 A, so they need wide pours, or a
copper bar along the fuse rows.

**Mass:** 0.22 kg allowance (0.25 until the leg board took nine fuses), set by us, not weighed or taken from datasheets: the board 0.07 kg, the rest its parts. The estimate
went from 44.9 to 45.2 kg with it.

## Leg power board (owner's decision, 23 Dec, revised)

The central board failed the waist coil check: its 14 cables across the waist's turning joint gave 43° of the 300° needed. The owner
chose a leg power board in the pelvis, fed by two 12 AWG pairs that cross the waist in a printed cable drum, keeping the full ±150°.

| Item | What (proposal) |
|---|---|
| Place (drawn: `leg_board`, `LB_*`) | On the back of the pelvis, parts facing it: board y ±60 mm, z 706 to 752 mm, back face at x -92. Four M3 × 55 through 46 mm aluminium spacer tubes into tapped holes in the pelvis's rear wall (x -44). No clashes at 25 poses |
| Inputs | Pair A (left leg and the waist turning motor) and pair B (right leg), each 2 × 12 AWG, each fused 30 A (MINI 58 V) on the central board, on the motor side of the relay. Two M5 studs each |
| Feeds | 11 MINI 58 V fuses in PCB holders, sizes as in the feed table: per leg hip swing, hip roll, hip turn, knee, the ankle pair; and the waist turning motor. A TVS clamp at the inputs |
| Mass | 0.10 kg allowed (board, fuses and holders, studs, TVS, tubes). The central board's allowance went from 0.25 to 0.22 kg (nine fewer fuses) |
| To check | That the 30 A supply fuses ride through each leg's peaks (S3a per-leg current: electrical session), and that 12 AWG carries a leg's RMS (S3a whole-pack RMS is 9 to 15 A for both legs, arms and waist) |

**Cable drum** (drawn: `cable_drum`, `drum_hub`, `DRUM_*`): printed, PA12-CF. The fixed half lies on the waist motor's cup (four countersunk
M3; the cup's own M5 screws are now countersunk under it): floor at z 758 to 760.5, wall inside r 79, top z 793.5. The turning half is a 2 mm
sleeve (outside r 46.5) round the cup, held under the waist bracket by two M3 × 25 into inserts. The band (two 12 AWG pairs and three CAN
pairs, 31.9 mm wide, one layer) is wound as a clock spring: a 1.40 m loop gives 324° of the 300° needed. The tightest bend is 46.5 mm,
at least 10 × the 4.6 mm wire. See `CAD_OPEN_ITEMS.md` §5 for where it fits and the one place it does not.

## Brake resistor and switch (owner's decision, 23 Dec)

Why: the electrical model (#48, `tools/electrical/README.md`) found that braking power has nowhere safe to go.
- In the walker's fall the motors send back about 2.07 kW, which lifts the bus to 56.4 V even with the battery taking it (the motors' limit is 55 V).
- If the battery cannot take it (its board refuses charge, or the relay is open), 13.3 J into 1000 µF would mean about 171 V.
- After a stop, with the relay open, the legs' damping sends 436 W (S3a) to 475 W (walker) into a bus with no battery: 55 V in about 0.5 ms.

What (proposal; the rating is **pending an S3a fall trace**, as S3a has no fall yet):

| Part | Choice | Why |
|---|---|---|
| Resistor | **1.0 Ω** (owner, 23 Dec, from the electrical round 2; was 1.2 Ω), 50 W aluminium-housed wirewound (Arcol HS50 class) | At 52 V it takes 52 A, 2.70 kW (3.0 kW at 55 V): over the walker fall's 2.63 kW peak, which 1.2 Ω (2.25 kW) was not. With the battery refusing charge the fall then holds the bus at about 52.2 V (electrical model, 1.2 Ω gave 56.0 V) |
| Where | On the motor side of the relay, so it works after a stop. Outside the back panel, behind the power board, on two 4 mm aluminium spacers, under a printed vented guard (guard not drawn yet). Drawn: `brake_resistor` | The outside air is its heat path; the spacers keep it off the printed panel |
| Switch | A 100 V N-MOSFET, 3 mΩ or less, 100 A or more, on the power board, with a flyback diode across the resistor (for example Infineon IPP030N10N3 G, TO-220: to check against its sheet) | 52 A (55 A at 55 V) × 3 mΩ is 8.1 to 9.1 W, only while braking: on for a few ms at a time in a fall, about 9 A average in a stop. Its pulse current and safe-operating area are far above 55 A |
| Control | A comparator with its own reference: on at 52.0 V, off at 51.0 V. Powered from the motor bus itself through a small regulator, so it works with the relay open and with the converters off | |
| Energy per event | 500 J allowed, at most one event every 30 s. A fall is 13 J; damping after a stop is under 475 W for under 1 s | 475 J: the walker's stop |
| Continuous | About 15 W in free air under the guard (a third of its rating on a heatsink). Walking with the battery refusing charge needs well under 1 W (S3a's worst stretch is 0.07 J) | |
| Temperature | Housing 100 °C at most: the guard must keep fingers off it | |

Mass: 0.04 kg allowed (housing and spacers). The estimate went from 45.2 to 45.3 kg with it.

Check on the bench before the first walk:
- the switching point and hysteresis;
- the housing temperature after five stops in a row from a fast walk;
- the maker's pulse rating: 500 J in 1 s, and 2.7 kW for 5 ms pulses (about 14 J each). If the 50 W size fails it, the next size up is a 100 W housing (65.5 × 47.5 × 26 mm), which would need a new place.

## Pre-charge sequencing (owner's decision, 23 Dec)

A small microcontroller on the power board (for example a Microchip ATtiny), with a 5 V regulator fed from the relay coil supply
(Mean Well DDR-15L-12, always on). It sits between the stop button and the relay coil:

1. When the stop loop closes, it closes the pre-charge relay: 47 Ω from the battery side to the motor side. At most about 1.1 A flows.
2. It measures both sides through dividers. When the motor side reaches 95 % of the battery side, and at least 150 ms have passed,
   it switches on the main relay's coil. At 47 Ω, 1000 µF reaches 95 % in 141 ms; the motors' own input capacitance (bench B5) adds to that.
3. 50 ms after the main relay closes, it opens the pre-charge relay.
4. If the motor side has not reached 95 % after 2 s (a short, or more capacitance than expected), it opens everything and blinks a fault.

The stop loop also feeds both coils (the pre-charge relay's and the main relay's) directly, in series with the controller's switches.
So pressing stop cuts both in hardware, whatever the controller does, and **the pre-charge path never keeps the motor line live while stopped**.
The bleed resistor (10 kΩ, about 0.23 W at 48 V) then takes the motor side under 5 V in about 23 s per 1000 µF. The brake switch
still holds it at 52 V or less while the legs damp.

Parts:
- the pre-charge resistor: 47 Ω in a TO-220 thick-film package (20 W class), lying on a copper pad. It takes 1.27 J per charge.
- the pre-charge relay: a PCB relay, 12 V coil, 5 A, 60 V DC or more.

## Battery charge limit and the low-voltage rule (owner's decisions, 23 Dec)

- **Charge to 48.0 V at most (4.0 V a cell).** Set the charger to this. Then the knee motors stay within the MyActuator X10-200 sheet's
  note 2: above 48 V their speed must stay under the rated 74 rpm (7.75 rad/s), and S3a's knees reach 8.3 to 8.6 rad/s.
- **Until the cells' resistance is measured, don't walk below about 42 V when the battery is cold or aged.**
- The 12 V brick keeps running down to about 33 V, so it is not the limit.

## Heat (to check)

In the closed torso, about 18 W in use:
- the 12 V brick, about 11 W at 15 A;
- the 6 V module, about 3 W;
- the computer converter, about 3 W.

Check this on the bench in a closed torso before the first walk. A thin aluminium plate on the bricks, touching the back panel,
is the first fix.

## Still open

- **Computer:** its holes and size are now NVIDIA's (spec SP-11324-001 v1.3 and NVIDIA's STEP, fetched by the owner 23 Dec; see
  `CAD_OPEN_ITEMS.md` §5). Its converter is proposed (below); its plugs' and fan's room in the torso is open (`CAD_OPEN_ITEMS.md` §5).
- The brake resistor's final rating: pending an S3a fall trace. Its guard is not drawn, and Arcol's hole spacing is not confirmed.
- The pre-charge sequencer's firmware, and a check on the bench (bench B5 measures the motors' input capacitance).
- PCB holders for the MINI fuses: not chosen. The envelope, 11 × 8 × 22 mm each, is our estimate.
