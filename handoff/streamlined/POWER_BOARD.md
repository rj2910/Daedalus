# Power board (23 Dec 2026)

No bought board has what this robot needs together: sixteen fused 48 V feeds, a 50 A main fuse, pre-charge for the motor relay,
a brake switch and the 12 V, 6 V and computer converters. So this is a **custom board, defined here** and drawn in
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
| Main fuse | MIDI 50 A, 58 V DC, in a bolt-down holder on the board | parts list: OptiFuse MIDA-50A |
| Always-on branch | After the main fuse, before the relay: the computer converter (fused 3 A) and the relay coil supply (fused 2 A) | connection plan (#40) |
| Relay | Out through two M5 studs to the TE Kilovac LEV100A4ANG in the chest, and back | relay: parts list |
| Pre-charge | A small relay and resistor across the main relay. It charges the 1000 µF capacitor first, opens when the stop is pressed, and lets the main relay close only above 90 % of the battery voltage | capacitor: MyActuator manual §5.1 |
| Motor bus | 1000 µF 100 V capacitor, TVS clamp, brake switch (MOSFET; above about 52 V it switches in an off-board brake resistor) | 52 V: connection plan; resistor size: open item "Braking power" |
| Feeds | 16 MINI 58 V fuses in PCB holders, sizes as in the feed table; feed wires soldered to pads, with tie slots for strain relief | fuses: Littelfuse 997 series (parts list); sizes: feed table |
| 12 V | Bel Power SQE48T20120 eighth brick: 36 to 75 V in, 12 V 20 A, 240 W, about 94 %; 58.4 × 22.8 mm, about 11 mm tall. For the wrist and neck servos (10 to 15 A in use) and the 6 V module | search snippet of Bel's datasheet: **datasheet download asked for** |
| 6 V | Pololu D42V110F6, fed from the 12 V line: 6 to 60 V in, 6 V 11 A (at 42 V in), 31.8 × 43.2 × 9 mm, four M2 holes. For the finger servos | Pololu product page, read 23 Dec |
| Computer | Space for an eighth brick, always on. Model chosen when NVIDIA's carrier board spec gives the developer kit's input range (the kit comes with a 19 V supply) | NVIDIA user guide, read 23 Dec: **carrier spec asked for** |

**Board:** two-layer FR4, 4 oz copper, 176 × 90 mm. The 48 V input and the feed side carry up to 50 A, so they need wide pours, or a
copper bar along the fuse rows.

**Mass:** 0.25 kg allowance, set by us, not weighed or taken from datasheets: the board 0.07 kg, the rest its parts. The estimate
went from 44.9 to 45.2 kg with it.

## Heat (to check)

In the closed torso, about 18 W in use:
- the 12 V brick, about 11 W at 15 A;
- the 6 V module, about 3 W;
- the computer converter, about 3 W.

Check this on the bench in a closed torso before the first walk. A thin aluminium plate on the bricks, touching the back panel,
is the first fix.

## Still open

- The real hole patterns:
  - **Computer:** NVIDIA's carrier board spec. It is behind NVIDIA's login, so the owner has to download it.
  - **USB hubs:** Adafruit's 3D model or fab print, asked for.
  - **Motor bus adapters:** the ODrive USB-CAN adapter's pattern is read from ODrive's page: 25 × 32 mm, M2.5. The tray holes stay as
    drawn until those two documents are in.
- The brake resistor's value and place: open item "Braking power when the battery is full".
- PCB holders for the MINI fuses: not chosen. The envelope, 11 × 8 × 22 mm each, is our estimate.
