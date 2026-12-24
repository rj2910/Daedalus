// Wiring plan of the streamlined humanoid. Every item says what it was checked against, or that it is our proposal.
// Makers' sheets: the X10-200, X8-120, X6-60 and X4-36-L parameter sheets, the RH-25 drawing and the STS3250 specification were read
// again on 22 December 2026 (MyActuator RMD-X V4.1 sheets; Feetech STS3250 edition A/0). The X series manual, the motor protocol V4.3
// and the X8-120, X6-60, X4-36-L and RH-25 cable sheets were read on 22 December 2026 from the maker's files linked below. Motor bus lines and the stop path: rj2910/kokalos main 24f9b75 and rj2910/theseus main a839184.
// Cable routes, lengths and slack: cad/templates/streamlined_cables.py, from the CAD (humanoidCables.json).
import cables from './humanoidCables.json'

const PDF = 'https://cdn.shopify.com/s/files/1/0673/6848/5000/files/'

export const SOURCES = {
  manual: { label: 'MyActuator X series manual', url: `${PDF}User_Manual_for_X_Series_Products.pdf?v=1756635394` },
  protocol: { label: 'MyActuator motor protocol', url: `${PDF}Motor_Motion_Protocol.pdf?v=1756635504` },
  x10: { label: 'X10-200 cable sheet', url: `${PDF}MyActuator_RMD-X10-200_Motor_Accessories-1.pdf?v=1792599345` },
  x8: { label: 'X8-120 cable sheet', url: `${PDF}X8-120_Accessories.pdf?v=1751436799` },
  x6: { label: 'X6-60 cable sheet', url: `${PDF}X6-60_Accessories.pdf?v=1751435836` },
  x4: { label: 'X4-36-L cable sheet', url: `${PDF}MyActuator_RMD-X4-36-L_Motor_Accessories-1.pdf?v=1792599344` },
  rh: { label: 'RH-25 cable sheet', url: `${PDF}RH-25_Accessories.pdf?v=1751629977` },
  sts3250: { label: 'STS3250 data sheet', url: `${PDF}STS3250-C001Specification.pdf?v=1744785378` },
  sts3032: { label: 'STS3032 page', url: 'https://aifitlab.com/products/feetech-sts3032-servo-motor' },
  kokalos: { label: 'kokalos motor table', url: 'https://github.com/rj2910/kokalos/blob/main/tools/gen_ros2_control.py' },
  kokalosIf: { label: 'kokalos timeouts and stop lease', url: 'https://github.com/rj2910/kokalos/blob/main/docs/interface.md' },
  cad: { label: 'Cable routes in the CAD', url: 'https://github.com/rj2910/Daedalus/blob/main/cad/templates/streamlined_cables.py' },
  board: { label: 'Power board', url: 'https://github.com/rj2910/Daedalus/blob/main/handoff/streamlined/POWER_BOARD.md' },
} as const
export type Source = keyof typeof SOURCES

// checked: against the document named in `by` (a maker's sheet, or our own tested code). proposal: ours, not bought, built or tested.
export type Status = 'checked' | 'proposal'
export interface Fact { text: string; status: Status; by: string; source?: Source }

export interface Connection { from: string; to: string; power: string; data: string; plug: string; status: Status; by: string; sources: Source[] }
export const CONNECTIONS: Connection[] = [
  { from: 'Battery, through the main fuse and the motor relay', to: 'Power board', power: '12 cells in series: 43.2 V, 50.4 V full. Motors never above 55 V', data: 'None', plug: 'XT90-S on the battery lead (proposal)', status: 'checked', by: 'Voltages: Molicel P50B sheet (parts list) and the 55 V limit on every MyActuator parameter sheet. Plug and fuse: proposal', sources: ['manual'] },
  { from: 'Power board; motor bus line', to: '4 X10-200: hip swing, knee', power: '48 V rated, 20 to 55 V. One fused feed each', data: 'CAN in its own pins, on an IN and an OUT port', plug: 'XT60H-F on a 20 cm 12 AWG lead. 120 Ω plug-in resistor in the box', status: 'checked', by: 'X10-200 parameter sheet, pages 1 to 24 (interface, accessories), read 22 Dec', sources: ['x10'] },
  { from: 'Power board; motor bus line', to: '2 RH-25: hip side', power: '48 V rated. One fused feed each', data: 'CAN, separate plug', plug: 'XT30 (2+2) for power, GH1.25 2-pin for CAN', status: 'checked', by: 'Voltage: RH-25 drawing. Plugs: RH-25 cable sheet (power cable A, CAN cable B), read 22 Dec. It also has a bleeder resistor port and a multi-turn battery port, with cables in the box; we leave both unused (the brake resistor sits on the power board)', sources: ['rh'] },
  { from: 'Power board; motor bus line', to: '8 X8-120: hip turn, ankles, waist', power: '48 V rated, 20 to 55 V. Hip turn alone; ankle and waist pairs on one feed with a Y', data: 'CAN in the power plug, IN and OUT ports on the back', plug: 'XT30 (2+2): red VCC, black GND, white CAN_H, yellow CAN_L', status: 'checked', by: 'Voltage and IN/OUT ports: X8-120 parameter sheet. Plug and colours: X8-120 cable sheet, read 22 Dec', sources: ['x8'] },
  { from: 'Power board; motor bus line', to: '5 X6-60: waist turn, shoulders', power: '48 V rated, 20 to 55 V. Shoulder pair on one feed with a Y', data: 'CAN in the power plug, IN and OUT ports', plug: 'XT30 (2+2): red VCC, black GND, white CAN_H, yellow CAN_L', status: 'checked', by: 'Voltage and ports: X6-60 parameter sheet. Plug and colours: X6-60 cable sheet, read 22 Dec', sources: ['x6'] },
  { from: 'Power board; motor bus line', to: '4 X4-36-L: upper-arm turn, elbow', power: 'Rated 24 V, takes 20 to 55 V: over its rated voltage, keep under its rated 83 rpm', data: 'CAN in the power plug, IN and OUT ports', plug: 'XT30 (2+2)-F on a 20 cm lead: 18 AWG power, 26 AWG CAN', status: 'checked', by: 'Voltage and speed rule: X4-36-L parameter sheet. Plug and wires: X4-36-L cable sheet, read 22 Dec', sources: ['x4'] },
  { from: '12 V converter; servo bus board', to: '8 STS3250: wrists, neck', power: '12 V (6 to 12 V rated). 4.2 A each when blocked. Cuts out above 14 V', data: 'Servo bus (half-duplex, 1 Mbit/s from the factory), in the same cable', plug: 'Two 5264 3-pin ports (GND, V+, signal) on each servo, 15 cm lead: one in, one on to the next', status: 'checked', by: 'STS3250 specification A/0, sections 5, 6-7, 7-1, 7-2, read 22 Dec', sources: ['sts3250'] },
  { from: '6 V converter; servo bus board', to: '12 STS3032: fingers', power: '6 V. Up to 1.2 A each when blocked', data: 'Servo bus, in the same cable', plug: 'Left for the finger design', status: 'checked', by: 'STS3032 page, read 19 Dec. The finger wiring is designed with the fingers', sources: ['sts3032'] },
  { from: 'Computer (USB)', to: '6 motor bus adapters, servo bus board', power: 'From the computer’s USB, through two hubs', data: 'One USB-CAN adapter per line (can0 to can5); USB to the servo board', plug: 'USB; screw terminals on the adapters (proposal)', status: 'checked', by: 'Line names and 1 Mbit/s: kokalos motor table. Adapters and hubs: parts list (their data sheets, read 21 Dec)', sources: ['kokalos'] },
  { from: 'Motion sensor', to: 'Computer', power: '3.3 V from the computer', data: 'I²C or UART (proposal)', plug: 'JST-SH 4-pin (proposal)', status: 'proposal', by: 'Sensor not chosen; BNO085 board as the example', sources: [] },
]

export const RULES: Fact[] = [
  { text: 'Give every motor its own number before you connect them together. The protocol allows 1 to 32; on each line the numbers start at 1 (table below).', status: 'checked', by: 'protocol; kokalos motor table', source: 'protocol' },
  { text: 'The motor bus runs at 1 Mbit/s over a twisted, shielded pair, with a 120 Ω resistor at the adapter and at the last motor of each line. Every motor comes with a plug-in resistor, and the maker’s USB-CAN module has a switch for its own.', status: 'checked', by: 'manual, section 6.2; protocol V4.3, section 1.1 (1 Mbit/s); every cable sheet, accessories', source: 'manual' },
  { text: 'Join the bus adapter’s ground (CAN-G on the maker’s module) to the motors’ ground: the maker wires the controller and the motors to one ground.', status: 'checked', by: 'manual, section 6.2; USB-CAN module pins on the cable sheets', source: 'manual' },
  { text: 'Each motor cuts its output when its commands stop for longer than a set time (command 0xB3, in ms; 0 turns it off). kokalos sets 100 ms.', status: 'checked', by: 'protocol V4.3, section 2.31; kokalos', source: 'protocol' },
  { text: 'The maker advises a direct power cable to each strong motor. Weaker motors may share one cable.', status: 'checked', by: 'manual, section 6.1', source: 'manual' },
  { text: 'Every motor sheet: the motors must never see more than 55 V. Add a capacitor to steady the supply. Above the rated voltage, keep under the rated speed.', status: 'checked', by: 'X10-200, X8-120, X6-60 and X4-36-L parameter sheets, note 1 and 2', source: 'manual' },
  { text: 'Braking motors push power back and raise the voltage. A battery can take it up if it is not full.', status: 'checked', by: 'manual', source: 'manual' },
  { text: 'Switching motor power on can cause a short voltage peak. The maker shows a capacitor (1000 µF, 100 V as an example) after the switch.', status: 'checked', by: 'manual, section 5.1', source: 'manual' },
  { text: 'Keep the 12 V and 6 V servos on separate lines. Their cable carries power and data together, so 12 V would reach the 6 V servos.', status: 'checked', by: 'STS3250 specification (12 V, cut-out above 14 V); STS3032 page', source: 'sts3250' },
]

// Motor bus lines: which motor is on which line, from kokalos. Timing: one command and its reply take 222-270 µs at 1 Mbit/s (kokalos README).
export const BUS: Fact[] = [
  { text: 'Five motor lines and a spare, each at 1 Mbit/s: can0 left leg, can1 right leg, can2 waist, can3 left arm, can4 right arm, can5 spare. Linux sees each USB adapter as can0 to can5. Every plug into the computer is right-angle (layout C, 23 Dec): its plug edge has 42 mm of room.', status: 'checked', by: 'kokalos motor table and README', source: 'kokalos' },
  { text: 'The robot updates every motor 500 times a second (a 2 ms cycle). 1 kHz does not fit: a leg line needs 1.33 to 1.62 ms per cycle.', status: 'checked', by: 'kokalos README; theseus runs it at 500 Hz', source: 'kokalos' },
  { text: 'At 500 Hz a leg line is 67 to 81 % busy, an arm line 45 to 54 %, the waist 33 to 41 %. At the top of that range a leg line is over the 75 % we aimed for: measure the real time per motor on the bench, and move the hip turn motor to the spare line if a leg line runs late.', status: 'checked', by: 'kokalos bus-load figures (its plugin warns above 75 %); the remedy is our proposal', source: 'kokalos' },
  { text: 'Each line is a chain: adapter, then the motors in number order (the waist line runs a, b, then the waist turn motor, so it crosses the waist once), through each motor’s IN and OUT ports, with 120 Ω at both ends. On the X8, X6 and X4 the bus is in the power plug, so the harness joins the bus pair from the chain and the power pair from its feed in one XT30 (2+2).', status: 'proposal', by: 'chain order and harness: ours; IN/OUT ports from the parameter sheets', source: 'manual' },
]
export const LINES = cables.lines

// Power distribution from the battery. Feeds, wire sizes and fuses: our proposal (humanoidCables.json FEEDS).
export const POWER: Fact[] = [
  { text: 'Battery (XT90-S) → the power board inside the back panel: main fuse 50 A, 58 V DC, on the board → two branches. The board is a custom one, defined and drawn by us (handoff/streamlined/POWER_BOARD.md): 176 × 90 mm, 0.26 kg allowed, on five M3 screws into the panel.', status: 'proposal', by: 'fuse and plug from the parts list; the board is ours, placed in the CAD and checked for clashes at 25 poses', source: 'board' },
  { text: 'Always on, before the relay: the computer’s own 19 V converter (fused 3 A), the relay coil’s 12 V supply (fused 2 A), and the 5 V hub supply if it is needed. The computer and the bus adapters keep running when the motors are cut, and record what happened.', status: 'proposal', by: 'ours; coil supply from the parts list' },
  { text: 'Through the motor relay (contactor, 100 A, in the chest) and back to the board: a pre-charge relay and a 47 Ω resistor charge the 1000 µF, 100 V capacitor first; a small sequencer closes the main relay only once the motor line is at 95 % of the battery voltage, and the stop button cuts both coils directly. Then one fuse per feed (table below), the 12 V converter (RECOM RPMGQ12-20, 12 V 20 A, owner 24 Dec) with the 6 V module after it (Pololu D24V150F6, 6 V 15 A), a brake switch that puts a 1.0 Ω resistor (outside the back panel) across the motor line above 52 V, run from the motor line itself so it works after a stop, and a surge clamp (TVS).', status: 'proposal', by: 'ours, after the owner’s decisions of 23 Dec from the electrical model; capacitor from the maker’s manual; converter figures from the Pololu page and Bel’s datasheet', source: 'board' },
  { text: 'Sixteen motor feeds, eleven of them from the leg power board in the pelvis (both legs and the waist turning motor) and five from the torso’s board: each X10-200 and RH-25 and each hip turn X8 on its own; the ankle, waist and shoulder pairs and the X4 pairs share a feed that splits at a crimped Y next to the motors. No motor carries another’s current: the sheets do not rate the OUT plugs for it.', status: 'proposal', by: 'ours, after the maker’s advice to feed strong motors directly' },
  { text: 'Each fuse is below what its wire carries and near the feed’s rated input current (rated output power ÷ efficiency ÷ 43.2 V: an X10-200 about 13.5 A, an X8-120 about 17 A, an X6-60 about 10 A, an X4-36-L about 4 A). A pair gets less than twice that: its two motors seldom work hard together. The fuses add up to far more than the 50 A main fuse for the same reason: measure the robot’s real peak on the bench.', status: 'proposal', by: 'rated power and efficiency from the parameter sheets; the sizes are ours' },
]
export const FEEDS = cables.cables.filter(c => c.kind === 'power' || c.kind === 'supply')

// The stop path: a hardware stop that cuts motor power, and theseus's software stop that damps first.
export const STOP: Fact[] = [
  { text: 'Hardware stop. A red mushroom button (one N.C. contact) in a hand-held box sits in the relay coil’s circuit. Pressing it, or a broken cable, drops the coil and the relay opens the 48 V motor line. The servos stop too: their converters sit after the relay. Without motor power the robot falls, so it always hangs on the hoist.', status: 'proposal', by: 'parts chosen in the parts list; not built or tested' },
  { text: 'Software stop. theseus-stop is its own process: the remote sends a heartbeat (10 Hz or more), stop and clear over UDP; every 5 ms it writes a 64-byte shared-memory lease. kokalos reads it in every write and damps every motor (kp 0, kd 3, no torque; servos hold) when it says stop or goes quiet for 50 ms.', status: 'checked', by: 'theseus and kokalos code; end-to-end test in CI with simulated motors', source: 'kokalosIf' },
  { text: 'Measured with real processes and simulated motors: stop button → every motor damped 2 to 4 ms later; remote quiet → about 200 ms after its last beat; runtime hung or killed → the stop process marks it lost after 50 ms and kokalos damps every motor; bus process killed → each motor cuts itself after 100 ms (its own 0xB3 timeout).', status: 'checked', by: 'theseus tools/e2e_stop_kokalos.py on CI; not on hardware', source: 'kokalosIf' },
  { text: 'Order: theseus damps first (a silent motor is caught at 15 ms), kokalos cuts torque as the backstop (20 ms), the motors cut themselves at 100 ms, and the relay is the last resort a person can always reach.', status: 'checked', by: 'kokalos interface, order decided by the owner on 22 Dec', source: 'kokalosIf' },
  { text: 'A second contact on the same button, to a pin of the computer, so that theseus latches damping the moment the hardware stop is pressed. A wireless second button for the operator.', status: 'proposal', by: 'ours; not chosen' },
  { text: 'Plug the stop box into the back panel with a latching 4-pin plug, wired so that pulling the plug opens the coil circuit like the button.', status: 'proposal', by: 'ours' },
]

// Cable routes through each joint, from the CAD.
export const ROUTES = cables
export const BILL = cables.bill
export const ROUTE_FACTS: Fact[] = [
  { text: `Every bus cable and power feed is drawn in the CAD as a centre line from the tray (bus) or the power board (feeds) to its motor, joint by joint: ${cables.cables.length} cables, ${cables.total_order_m} m to order with 10 % spare, about ${cables.copper_kg} kg of wire. That is inside the 10 % the mass estimate allows for fasteners, bearings and wiring.`, status: 'checked', by: 'computed from the CAD’s joint positions, limits and motor sizes', source: 'cad' },
  { text: 'Across a pitch or roll joint the cable passes the motor 6 mm outside its housing, or farther where the thickest wire needs it, and gets a loop of radius × range + 20 %. On the turning joints with large ranges (waist, upper arm, wrist, neck) it coils round the motor like a clock spring, sized the same way. Down the thigh it twists along the hip turn axis: 100 mm of free cable for its 90°.', status: 'proposal', by: 'the rules are ours; the radii, ranges and room come from the CAD' },
  { text: 'Bending radius at least 10 × the cable’s outside diameter for cable that moves, and at most 90° of twist per 100 mm. Check both against the sheet of the cable you buy (robot or drag-chain cable).', status: 'proposal', by: 'rule of thumb, not a maker’s figure' },
  { text: 'Clamp every cable on both sides of each joint, and within 50 mm of each plug. Only the loop between the clamps may move.', status: 'proposal', by: 'ours' },
  { text: 'The routes give lengths and slack, not clearance: the clips and the exact path round each part are fitted on the first robot. Move one joint 10,000 times on the bench with its cable before the full build.', status: 'proposal', by: 'ours' },
]

// Proposed answers to the items still open in the wiring. Nothing here is bought, built or tested.
export interface Proposal { open: string; title: string; points: string[]; check: string }
export const PROPOSALS: Proposal[] = [
  {
    open: 'Battery model and charger',
    title: 'Battery: 12 cells in series',
    points: [
      'Use 12 lithium-ion cells in series (12S). Full, that is 50.4 V; on average about 43 V. Thirteen cells would reach 54.6 V, too close to the 55 V limit, with no room for braking power.',
      'One layer of twelve 21700 cells (12S1P, 6 across and 2 deep): 22 mm of cells, about 216 Wh and 1 kg built. Its space in the CAD is now 130 × 168 × 33 mm, under the tray, held by two hook-and-loop straps.',
      'An XT90-S plug, which stops the spark, on the main lead. A separate plug for charging and balancing.',
      'A 12S lithium-ion balance charger, set to 48.0 V (4.0 V a cell) at most: the owner’s limit of 23 Dec, so that the knee motors stay within their sheet’s rule above 48 V.',
      'Until the cells’ resistance is measured, do not walk below about 42 V when the battery is cold or aged.',
    ],
    check: 'One string of cells gives 60 A at most: measure the robot’s peak current on the bench before trusting it for jumps. Ask the pack maker for a 12S battery board of at least 50 A that never cuts charging on its own.',
  },
  {
    open: 'The power board: defined and drawn 23 Dec; its circuit is not laid out or built',
    title: 'Power board',
    points: [
      'A custom board, as no bought one has all of it: main fuse, pre-charge with its sequencer, seven fused feeds (the arms, the shoulders, the waist pair and two 30 A pairs to the leg power board in the pelvis, which fuses the other eleven motor feeds) and two converter feeds (Littelfuse MINI 58V), the 12 V and 6 V converters, the computer converter, the brake switch and the surge clamp.',
      'Upright inside the back panel, parts forward, 5 mm off it on five printed bosses with M3 heat-set inserts. It comes off with the panel. The feed routes start at its pads, on the middle line.',
      'Checked in the CAD at 25 poses: no clashes. Closest: the computer 1.2 mm, the shoulder motors 2.4 mm, the torso 3.0 mm.',
    ],
    check: 'Lay the board out and check its heat (about 18 W in use) in the closed torso. Check each fuse against its wire once the cable is bought.',
  },
  {
    open: 'Revised 23 Dec (owner): a leg power board in the pelvis and a cable drum; the torso trimmed to clear it',
    title: 'The leg cables at the waist',
    points: [
      'First plan (owner, 23 Dec): keep one power board in the torso, so all ten leg feeds, both leg bus lines and the waist turning motor’s feed and bus cross the waist’s turning joint (±150°): 25 wires, 108 mm side by side. Checked in the CAD: a coil round the waist motor turns only about 43° of the 300° needed.',
      'Revised 23 Dec (owner): a leg power board on the back of the pelvis feeds both legs and the waist turning motor (11 fuses). The torso’s board feeds it through two 12 AWG pairs, fused 30 A each. Now 5 cables cross the waist turn: the two pairs and three bus pairs, 7 wires, 31.9 mm side by side.',
      'They cross in a printed cable drum round the waist motor, wound as a clock spring: hub radius 46.5 mm (turning with the waist), wall radius 79 mm (fixed), 1.40 m of loop. That turns 324° for the 300° needed, and no wire bends tighter than 10 × its diameter.',
      'Checked in the CAD: clear at every waist turn, at full forward and back lean and at full side lean. Where the torso’s lower corners and the waist frame came down onto the drum’s wall in a far forward-and-side lean, they are trimmed (owner, 23 Dec), so every pose keeps at least 2 mm.',
    ],
    check: 'handoff/streamlined/CAD_OPEN_ITEMS.md §5 and POWER_BOARD.md; tools/streamlined_checks/waist_coil.py. On the bench: turn the waist 150° each way and check the band neither pulls tight nor jams.',
  },
  {
    open: 'The 12 V and 6 V converters chosen 23 Dec; the computer’s converter waits for NVIDIA’s spec',
    title: 'Converters and computer supply',
    points: [
      'Choose converters that accept up to 75 V at the input. Braking can raise the battery line above 55 V for a moment.',
      '12 V: 8 servos × 4.2 A blocked is 34 A at worst; in use, 10 to 15 A. One 15 to 20 A converter, or one 10 A converter for each side.',
      '6 V: 12 servos × 1.2 A is 14 A at worst. One 10 to 15 A converter. Keep the 12 V and 6 V lines apart.',
      'The computer gets its own converter, before the relay, so that a blocked servo or a stop cannot switch it off. The Jetson developer kit comes with a 19 V supply.',
      'Changed 23 Dec (owner, from the electrical model), on the power board: 12 V a wide-input brick, as the first choice (36 to 75 V in) stopped in a cold or aged battery’s sags: the owner’s pick of 24 Dec is the RECOM RPMGQ12-20 (18 to 75 V in, off at 14.0 V, 12 V 20 A, hiccup current limit; no output over-voltage protection, so its output has a 20 A fuse and a crowbar set at 13.5 V), replacing the end-of-life Bel UIQ48T20120; 6 V Pololu D24V150F6 (6 V 15 A), fed from the 12 V line, so it never sees the 48 V line’s braking peaks; the computer’s, proposed Mean Well RSDW40G-12 (18 to 75 V in, 12 V 40 W), for the kit’s 9 to 20 V jack. A stall rule eases a blocked servo’s grip after 0.3 s.',
    ],
    check: 'Bel’s datasheet is read (23 Dec). Read NVIDIA’s carrier spec before choosing the computer converter. Check the heat in the closed torso on the bench.',
  },
  {
    open: 'Braking power: the resistor is chosen (23 Dec); its final rating waits for a fall from the S3a policy',
    title: 'Braking power',
    points: [
      'The electrical model found that in a fall the motors send back about 2 kW, which lifts the line over the motors’ 55 V even with the battery taking it; with the relay open after a stop, the legs’ damping sends 436 to 475 W into a line with no battery.',
      'Never fill the battery completely: charge to 48.0 V at most.',
      'A 1.0 Ω brake resistor (1.2 Ω until the electrical round 2, 23 Dec), Arcol HS100 1R J (115 g, four M4 holes on 35 × 37 mm, from Arcol’s sheet), bolted to a 170 × 120 mm aluminium plate outside the back panel under a drawn, printed vented guard 6 mm clear of it (owner, 23 Dec; plate sized to the five-stop rule), wired with 2 × 14 AWG, on the motor side of the relay. A MOSFET switches it on at 52 V and off at 51 V, run from the motor line itself, so it works after a stop. At 52 V it takes 52 A, 2.7 kW, over a fall’s 2.6 kW peak. Allowed: 500 J per event, about 15 W continuous.',
      'A battery board that never cuts charging on its own. If it does, the braking power has nowhere to go and the voltage jumps.',
      'A surge clamp (TVS diode) on the line as the last safety. In the software, limit how hard the motors brake and how fast the X4 motors turn.',
    ],
    check: 'Measure the line voltage while a leg brakes hard on the bench with a full battery.',
  },
  {
    open: 'Plugs between the boards, and cable holders',
    title: 'Plugs and cable holders',
    points: [
      'Only plugs that latch: JST-GH or Molex Micro-Fit between boards. No plain push-on pins.',
      'P-clips on both sides of each joint (45, drawn in the CAD, placed clear of every part in all 25 test poses; none on the waist cross, where the cable drum’s entry holds the band), and ties within 50 mm of each plug. The wiring steps are in the assembly guide; tension and slack are checked on the first robot. The list to order is in the cables and clips table above, counted from the routes.',
    ],
    check: 'Pull each cable by hand after fitting: the clamp should take the load, not the plug.',
  },
]
