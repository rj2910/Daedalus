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
| 12 V | **Owner, 24 Dec: RECOM RPMGQ12-20 replaces the Bel UIQ48T20120, whose sheet is stamped END OF LIFE (#60).** From RECOM's sheet (REV 0/2022, saved by the owner): non-isolated open-frame quarter brick, 18-75 V in (80 V absolute), 12 V 20 A, 95-97 %; turns on at 16.5 V, off at 14.0 V (typical); short-circuit and overcurrent: hiccup at 20.6 A, recovering on its own; over-temperature 160 °C on the IC, auto restart; **no output over-voltage protection**, so the 12 V output gets a fuse and a clamp or crowbar below the servos' 14 V cut-out; startup 20 ms; output capacitance 1000 µF or more (12,000 µF max); 56.40 × 36.83 × 15.0 mm, pins 8.11 mm below it, 29 g, four Ø2.3 holes on 47.20 × 26.20 mm. At 48 V in, natural convection, full 20 A only to about 20 °C ambient, about half near 85 °C; at 1 m/s, full load to about 50 °C. The sheet says it is not authorised for safety-critical use without RECOM's written consent (vendor boilerplate, noted). Price: CHF 53.45 at Simpex (page); about $66 at Mouser (search summary, not read on the page). **Drawn (RECOM follow-up, 24 Dec):** long side upright at y 51.0-87.8, z 1045.6-1102.0, 15.0 mm tall; pins from the sheet's footprint (p. 7: rows 50.80 apart, input 1-3 at the bottom, output 7, 6, 5, 4 at the top, at -7.62 / -3.81 / 0 / +7.62 across), cut to 2.5 mm behind the board after soldering, since uncut they stand 6.5 mm out and the panel is 5 mm behind; four M2 through its 2.3 mm holes. The board's top-right screw moved from z 1097 to 1040, as the module's own corner hole fell on it. **Output protection** (the module has none for over-voltage): a 20 A MINI fuse after it, then a crowbar: an SCR fired by a TL431 set to 13.5 V, under the servos' 14 V cut-out; on a healthy converter the SCR shorts the output and holds the line through the module's hiccups (its current limit, 20.6 A, is about 103 % of the fuse's rating, under the 110 % no-open line), so the fuse stays closed; the fuse opens only when the converter has failed short from 48 V. A TVS alone can't hold under 14 V without conducting near 12 V. Proposed SCR Littelfuse S6025LTP (the S6025L is obsolete); from Littelfuse's Sxx20x/Sxx25x sheet (saved by the owner, read by the coordinator): 25 A device, 600 V, 16 A average, 350 A surge at 60 Hz, I²t 510 A²s at 8.3 ms, IGT 35 mA max, TO-220 isolated, 2.2 g; no prices read. **Not shown to outlast the fuse:** its I²t is only 1.34x the 997's 380 A²s melting figure, and the fuse's clearing I²t is not published: unknown; a larger SCR comes in a follow-up PR (owner, 24 Dec: "Follow-up PR"). **Trigger drive** (coordinator, 24 Dec): 110 Ω 1 % in series from the 12 V line to the TL431B's cathode (window 100-120 Ω: about 70 mA of gate current at -40 °C, 2x the 35 mA IGT max with VGT about 2.1 V, and under the TL431's 100 mA continuous cathode current hot), and 1 kΩ from the SCR's gate to its cathode for noise immunity. The TL431 dissipates up to about 0.3 W for the moment it fires, until the SCR latches and the line collapses. TI's TL431 data sheet (web version, read 24 Dec 2026): θJA 206 °C/W in SOT-23-3 (DBZ), 97 in SOIC-8 (D), 52 in SOT-89 (PK), 140 in TO-92 (LP); 100 mA continuous cathode current max; operating junction up to 150 °C. Even held, 0.3 W is a 29 K rise in SOIC-8 and 16 K in SOT-89, inside 150 °C at the I grade's 85 °C; in SOT-23-3 it is 62 K, at the limit. Proposed: the TL431BI (-40 to 85 °C) in SOIC-8 or SOT-89, not SOT-23. **Trigger and its tolerance** (electrical #67: the band is 13.5 V, 0.5 V under the servos' 14 V cut-out and 1.28 V over the highest normal output, 12.22 V): TI TL431B, the 0.5 % grade (TI's TL431 page, read 24 Dec 2026: Active; 0.5 / 1 / 2 % for the B / A / standard grades at 25 °C; Vref 2.495 V; typical drift of the B grade 14 mV over the I and Q temperature ranges; sinks 1 to 100 mA, so it drives the SCR's gate directly), with 0.1 % divider resistors. Our worst case, the grade's 0.5 % plus 14 mV drift plus the two resistors at opposite ends: trip 13.34 to 13.67 V, so 0.33 V under 14 V and 1.12 V over 12.22 V. With 1 % resistors it would be 13.14 to 13.87 V, only 0.13 V under 14 V, so 1 % is not enough. TI notes the newer TLA431 (also active). **Fuse (owner, 24 Dec: "Yes, 58 V and 997"):** Littelfuse 0997020.WXN, MINI 58 V (997 series), 20 A, fast-acting, 1000 A interrupting at 58 V DC, 3.21 mΩ cold, 96 mV drop, I²t 380 A²s typical (Littelfuse's 0997020.WXN and 997 series pages, read 24 Dec 2026: both Active; Littelfuse's 997 sheet "MINI Series Blade Fuses – Rated 58V", revised 11/18/2025, saved by the owner and read by the coordinator: ordering 0997xxx.WXN, 2-30 A, the same ratings, 0.57 g; body 10.9 × 8.8 mm, 3.8 mm thick, blades 7.5 × 2.8 × 0.8 mm). Why 58 V: the fuse is there for a converter failed short from the 48 V bus; then the crowbar fires and the fuse has to break current from the 48-52 V bus, which the 0297020.U first drawn here (MINI 297, 32 V) is not rated for, and the RECOM's input has no fuse of its own (only the 50 A main MIDI upstream). Littelfuse's pages give the same blade size and pitch as other MINI fuses, and a rejection feature against lower-voltage replacements; it sits in the same MINI 58 V PCB holder as the seven branch fuses, drawn as their 11 × 8 × 22 mm envelope (it was 10.8 × 10.5, narrower than the fuse body; holder not chosen; Littelfuse lists the MINI-FL1 58 V PCB holder). Derating: the sheet gives 16 A at 40 °C for the 20 A part, to be checked by the electrical session against the theseus cap. Its time-current curve is in the 997 sheet and not yet read here: treat the curve as unknown until read. On the 297's distributor curve figures (search summaries only, not read), the theseus cap's 16 A for 2 s (80 %) and 12 A (60 %) are well under the 110 % no-blow point and the converter's 20.6 A hiccup limit is 103 %; whether the 997 matches is not read, nor whether the SCR's 350 A surge rating (distributor listings) covers its clearing time in that fault. Superseded: Littelfuse 0297020.U (32 V). **Derating** (sheet p. 5, 48 V in, natural convection): 100 % to 20 °C, then down to 50 % near 85 °C, so about 85 % (16.9 A) at 40 °C; the theseus cap (16 A for 2 s or less, then 12 A or less) stays under it: 12 A continuous is 60 %, good to about 73 °C; 16 A for 2 s is 5 % under the 40 °C line. At 1 m/s it gives full load to about 50 °C. **Reserve fan (owner, 24 Dec; not fitted, not priced):** a printed frame on the module, on its four M2 screws, with holes on 32 mm for a 40 × 40 mm 12 V fan blowing onto it, and a 2-pin plug on the fused 12 V output beside it. Only a thin fan fits: the left shoulder motor leaves about 8 mm in front of the module, so it is drawn for 6.8 mm (for example Orion OD4006-12HSS, 40 × 40 × 6 mm); a 10 mm fan reaches 6 mm into the motor. Checked with the fan's envelope at 25 poses and on the lean grid: clear. Before (23 Dec, superseded): **Changed 23 Dec (owner, electrical round 2): a wide-input brick.** Proposed: Bel Power UIQ48T20120 quarter brick, 18 to 75 V in (100 V for 100 ms), 12 V 20 A, 240 W, 92.5 %. From Bel's datasheet ds_BPS_uiq48t20120_series-2309000, saved by the owner 23 Dec: operating input 18 / 48 / 75 V; undervoltage lockout on at 16.8 / 17.2 / 17.8 V and off at 14.9 / 15.5 / 16.1 V (min / typ / max); turn-on 100 to 130 ms from UVLO or the ON/OFF pin; current limit starts at 22 / 25 / 28 A and is non-latching: constant current, then shut down and a restart try every 500 ms until the overload clears (hiccup), short-circuit current 2.6 to 5 A RMS; output overvoltage (115 to 130 %) and over-temperature (130 °C) shutdowns also non-latching. Hold-up is not stated. Mass 62 g with the baseplate / heat spreader (-NDABG), 48 g without; height 0.520 in (13.21 mm) max with it, 0.440 in (11.18 mm) without. Proposed: the baseplate version, drawn 13.2 mm high on the board, as the closed-torso heat fix is a plate on the bricks. Backup only: Delta Q36SR12020 (18 to 75 V, 240 W, 93 %; 30-week lead on Digi-Key). It replaces the Bel SQE48T20120 (36 to 75 V in, stops below about 33 V), which dropped out in every 40 V and 42 V case: S3a's bus at the 42 V floor dips to 23.0 V (aged cells) and 21.9 V (cold) for 8 to 38 ms, and to 20.9 V at 40 V cold. An 18 V brick rides all of these; only the model's collapse steps (0.4 to 0.7 % of steps, cold) go lower. For the wrist and neck servos (10 to 15 A in use) and the 6 V module | Bel's datasheet ds_BPS_uiq48t20120_series-2309000, saved by the owner 23 Dec (sections 4.1, 4.2 and the electrical tables); Delta from search pages |
| 6 V | **Changed 23 Dec (owner): a 15 A module.** Proposed: Pololu D24V150F6, fed from the 12 V line: 4.5 to 40 V in, 6 V ±4 %, 15 A typical (falling with input voltage and heat: Pololu's graph), current limit about 32 A, over-temperature and short-circuit protection, reverse-voltage protection, 43.2 × 31.8 × 11 mm, four M2 holes on 1.53 × 1 in. It replaces the D42V110F6 (11 A), which all 12 fingers blocked (14.4 A) would overload. Pololu marks the D24V150F6 "rationed" and points to the D42V110F6 as the newer family. With the stall rule below the fingers stay well under 15 A; without it, all blocked is 1.04x | Pololu product page, read 23 Dec |
| Computer | Always on. **Proposed 23 Dec:** Mean Well RSDW40G-12, 18-75 V in, 12 V 3.33 A (40 W), 2 × 1 inch board mount, in the eighth-brick space kept for it. Its datasheet is not read yet (figures from distributor pages). The kit's DC jack J16 takes 9-20 V (NVIDIA SP-11324-001 v1.3, p27; a 19 V supply comes with it): 12 V sits in the middle. The kit draws 7 to 25 W plus its USB loads, so 40 W leaves about 1.4x. It must ride the same sags as the relay coil supply (18 V minimum in; S3a's lowest bus at the 42 V floor is 21.9 V cold) | NVIDIA carrier spec, read 23 Dec |

**Board:** two-layer FR4, 4 oz copper, 176 × 90 mm. The 48 V input and the feed side carry up to 50 A, so they need wide pours, or a
copper bar along the fuse rows.

**Mass:** 0.26 kg allowance (0.25 at first, 0.22 once the leg board took nine fuses, 0.26 with the 12 V quarter brick: 62 g with its baseplate, from Bel's sheet), set by us, not weighed or taken from datasheets: the board 0.07 kg, the rest its parts. The estimate
went from 44.9 to 45.2 kg with it.

## Servo stall rule (requirement for theseus; owner's decision, 23 Dec)

From the electrical round 2 (`tools/electrical/results/`): each finger servo (Feetech STS3032, 6 V) draws about 1.2 A blocked, all 12
14.4 A; each wrist or neck servo (STS3250, 12 V) about 4.2 A blocked, all 8 33.6 A. Everything blocked at once is 41.6 A on the 12 V line
(the fingers through the 6 V module count about 8.0 A there).

The rule, in theseus's servo loop, per servo:
- **Fingers:** if a finger's current stays over **0.8 A for 0.3 s**, set its torque limit to **30 %** (it then holds, at about 0.36 A).
  Full torque again on the next open command, or after 2 s with the current under 0.4 A.
- **Wrist and neck:** the same, over **3.0 A for 0.3 s**, torque limit **40 %** (about 1.7 A blocked).
- Report every easing to the log, with the servo and the time.

What it covers:
- Fingers: all 12 eased is about 4.3 A at 6 V against the D24V150F6's 15 A (3.5x). Before they ease (0.3 s), 14.4 A, 1.04x.
- 12 V line, everything blocked: once eased, 8 × 1.7 A + 2.4 A = 15.8 A against 20 A (1.27x). In the first 0.3 s it is 41.6 A, over
  the brick's 20 A.

**Everything blocked at once is a fault (owner's decision, 23 Dec, option 1).** It means a crash or a jam, not use. Three things cover it:
1. the stall rule above, which eases every servo within 0.3 s;
2. the 12 V brick's own current limit, which holds the line until the load drops. **Confirmed from Bel's datasheet (saved 23 Dec):**
   non-latching; it limits at 22 to 28 A, then shuts down and retries every 500 ms until the overload clears, so it recovers by itself.
   (The Delta Q36SR12020 stays a backup part only.);
3. **theseus re-homes the 12 V servos after a dropout** (requirement): when the servo bus loses the wrist, neck or finger servos, or
   their voltage reading falls under 9 V, theseus marks them unpowered, waits until all 20 answer again with 11 V or more for 0.5 s,
   rereads their positions, sets torque limits back to the eased values, and moves them back to their commanded pose at low speed. It
   logs the dropout with its time. Each dropout counts as a fault for the next start-up check. Its timeouts must allow for the brick's
   recovery: at least one 500 ms hiccup interval plus the 100 to 130 ms turn-on, so about 0.65 s before the servos can answer.

What it does not touch: the legs, waist and arms run on the 48 V motor line (through the relay and the leg board), and the stop circuit
and relay coils run on the always-on branch before the relay (Mean Well DDR-15L-12, fused 2 A), and the computer on its own converter.
None of them is fed from the 12 V brick, so a 12 V dropout leaves walking, the stop button and the computer running.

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

What (owner, 23 Dec, option A, after the electrical model showed the 50 W size failing: 585 J a stop, 109.8 °C after five stops). The
requirement: 1.0 Ω, **at least 40 W continuous with the housing at 100 °C, at least 50 J/K, and at least 1,170 J in a 1 s pulse.**

| Part | Choice | Why |
|---|---|---|
| Resistor | **1.0 Ω, Arcol HS100 1R J** (100 W on Arcol's heatsink, aluminium-housed wirewound, made for bolting to a heatsink with thermal compound). From Arcol's HS series sheet (RS copy A700000015436906.pdf, saved by the owner): body 65.2 mm, flange 47.5 wide and 3.7 thick, finned body 27.3 wide, 24.1 high, 93.2 mm over the terminals, about 115 g; 1.0 °C/W surface rise on Arcol's standard heatsink (995 cm², 3 mm); no 1 s pulse rating is published | At 52 V it takes 52 A, 2.70 kW (3.0 kW at 55 V): over the walker fall's 2.63 kW peak. With the battery refusing charge the fall then holds the bus at about 52.2 V |
| Heat-sinking plate | 3 mm black-anodised aluminium, **170 × 120 mm** (coordinator, 23 Dec: the smallest that passes the 2× rule below), 6 mm off the back panel's outer face on four aluminium spacers (M3 × 12 into heat-set inserts in the panel), air on both faces. The resistor is bolted to its outer face with thermal compound (four M4 × 6 into tapped holes, 35.0 × 37.0 mm, 4.4 mm holes, from Arcol's drawing). Drawn: `brake_plate`, `brake_resistor` | See the estimate below |
| Where | On the motor side of the relay, so it works after a stop; its two wires pass in through a 7 mm hole in the plate and panel to the board's brake pads. A printed vented guard goes over it (round 3, drawn: `brake_guard`, PA12-CF 2.5 mm, 6 mm clear of the resistor all round, slots top, bottom and back, on four M3 × 6 into the tapped plate) | Keeps fingers off the 100 °C housing; its temperature in use is to check on the bench |
| Wires | 2 × 14 AWG silicone (coordinator, 23 Dec), in the cables list: 60 mm each by the route, pads to terminals through the panel hole. 52 A for under 1 s at a time, about 9 A on average through a stop | |
| Switch | A 100 V N-MOSFET, 3 mΩ or less, 100 A or more, on the power board, with a flyback diode across the resistor (for example Infineon IPP030N10N3 G, TO-220: to check against its sheet). **Unchanged and still fits:** 52 A (55 A at 55 V) × 3 mΩ is 8.1 to 9.1 W, only while braking | |
| Control | A comparator with its own reference: on at 52.0 V, off at 51.0 V, powered from the motor bus itself | |

**Heat estimate (ours, a two-node model of housing and plate, to check on the bench).** Housing 90 J/K (0.10 kg, our mass estimate),
0.1 K/W to the plate with compound; the plate to air at 19.2 W/m²K over its area (12.8 on the outer, black face by natural convection
and radiation, half that on the face 6 mm from the panel) plus spreading. The 2× rule (the electrical session's): the rise for five
585 J stops 30 s apart, doubled, must stay within 30 K (70 °C peak in 40 °C air).

| Plate, 3 mm | Mass | Heat capacity with housing | Housing to air | Five stops: rise, doubled | 15 W continuous | 40 W continuous |
|---|---|---|---|---|---|---|
| 190 × 196 mm (first drawn) | 0.31 kg | 370 J/K | 1.7 K/W | 11.8 K, 23.5 K | 22 K | 58 K |
| **170 × 120 mm (drawn)** | **0.17 kg** | **250 J/K** | **2.8 K/W** | **14.5 K, 29.1 K: passes** | **34 K** | **90 K** |
| 160 × 116 mm | 0.16 kg | 233 J/K | 3.0 K/W | 15.0 K, 30.1 K: just fails | 36 K | 96 K |
| 120 × 100 mm | 0.11 kg | 185 J/K | 4.5 K/W | 17.4 K, 34.8 K: fails | 49 K | 131 K |

- With the 170 × 120 mm plate, 15 W continuous holds the housing at about 74 °C in 40 °C air. **40 W continuous would take it to about
  130 °C, over the owner's 40 W at 100 °C requirement.** It meets the electrical session's trade instead (about 100 J/K needs about
  15 W); the 40 W figure needs the 190 × 196 mm plate. Which rule governs is for the owner.
- Heat capacity: 250 J/K, over the 50 J/K asked.
- Pulse: 1,170 J in 1 s warms plate and housing by about 5 K on average; whether the winding takes it is **not published**: Arcol's sheet
  gives no 1 s rating (its HS400-600 sheet gives 10× power for 5 s, not for this size). Ask Arcol, or test one on the bench.

Mass: 0.28 kg (plate with spacers 0.17, resistor 0.115 from Arcol's sheet) plus the printed guard. The estimate is 45.4 kg; knee 1.529x.

Check on the bench before the first walk:
- the switching point and hysteresis;
- the housing temperature after five stops in a row from a fast walk, and at 15 W held for 10 minutes;
- Arcol's 1 s overload rating against 1,170 J, and its mass and hole spacing.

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
- The 12 V brick (18-75 V in, proposed) keeps running down to about 18 V, so it is not the limit.

## Heat (to check)

In the closed torso, about 20 W in use:
- the 12 V brick, about 12 W at 15 A (92.5 %; the SQE was about 11 W);
- the 6 V module, about 3 W;
- the computer converter (RSDW40G-12, proposed), about 4 W at 30 W out.

Check this on the bench in a closed torso before the first walk. A thin aluminium plate on the bricks, touching the back panel,
is the first fix.

## Still open

- **Computer:** its holes and size are now NVIDIA's (spec SP-11324-001 v1.3 and NVIDIA's STEP, fetched by the owner 23 Dec; see
  `CAD_OPEN_ITEMS.md` §5). Its converter is proposed (below); its plugs' and fan's room in the torso is open (`CAD_OPEN_ITEMS.md` §5).
- The brake resistor (Arcol HS100 1R J, owner 23 Dec): Arcol publishes no 1 s overload rating (ask Arcol or test one); its rating on the 170 × 120 mm plate (15 W continuous, the five-stop rise) is our estimate, to measure on the bench; whether 40 W is still required is for the owner.
- The pre-charge sequencer's firmware, and a check on the bench (bench B5 measures the motors' input capacitance).
- PCB holders for the MINI fuses: not chosen. The envelope, 11 × 8 × 22 mm each, is our estimate.
