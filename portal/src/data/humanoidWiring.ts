// Connection plan of the streamlined humanoid: only what the design and the makers' own papers say. Read on 19 December 2026.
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
} as const
export type Source = keyof typeof SOURCES

export interface Connection { from: string; to: string; power: string; data: string; plug: string; sources: Source[] }
export const CONNECTIONS: Connection[] = [
  { from: 'Battery', to: 'Emergency stop, fuses, power board', power: 'About 48 V. Never above 55 V', data: 'None', plug: 'Open', sources: ['manual'] },
  { from: 'Power board, CAN board', to: '4 X10-200 motors: hip pitch, knee', power: '48 V', data: 'CAN, in a separate plug', plug: 'XT60H for power, on a 20 cm cable (12 AWG)', sources: ['x10'] },
  { from: 'Power board, CAN board', to: '2 RH-25 motors: hip roll', power: '48 V', data: 'CAN, in a separate plug', plug: 'XT30 (2+2) for power, GH1.25 2-pin for CAN', sources: ['rh'] },
  { from: 'Power board, CAN board', to: '8 X8-120 motors: hip yaw, ankles, waist', power: '48 V', data: 'CAN, in the same plug', plug: 'XT30 (2+2)', sources: ['x8'] },
  { from: 'Power board, CAN board', to: '5 X6-60 motors: waist yaw, shoulders', power: '48 V', data: 'CAN, in the same plug', plug: 'XT30 (2+2)', sources: ['x6'] },
  { from: 'Power board, CAN board', to: '4 X4-36-L motors: shoulder yaw, elbow', power: 'Rated at 24 V, takes 20 to 55 V', data: 'CAN, in the same plug', plug: 'XT30 (2+2), on a 20 cm cable (18 AWG)', sources: ['x4'] },
  { from: '12 V converter, servo board', to: '8 STS3250 servos: wrists, neck', power: '12 V. Up to 4.2 A each when blocked', data: 'Servo bus, in the same plug', plug: '5264 3-pin, on a 15 cm cable', sources: ['sts3250'] },
  { from: '6 V converter, servo board', to: '12 STS3032 servos: fingers', power: '6 V. Up to 1.2 A each when blocked', data: 'Servo bus, in the same cable', plug: 'Cable 20 cm. Plug not stated', sources: ['sts3032'] },
  { from: 'Computer', to: 'CAN board, servo board', power: 'Open', data: 'Open, depends on the boards', plug: 'Open', sources: [] },
  { from: 'Motion sensor', to: 'Computer', power: 'Open', data: 'Open, depends on the sensor', plug: 'Open', sources: [] },
]

export const RULES: { text: string; source?: Source }[] = [
  { text: 'Give every motor its own number before you connect them together. The protocol allows 1 to 32, and the robot has 23 motors.', source: 'protocol' },
  { text: 'The motor bus (CAN) runs at 1 Mbit/s over a twisted, shielded pair. It needs a 120 Ω resistor at the board and at the last motor of each line.', source: 'manual' },
  { text: 'The maker advises a direct power cable to each strong motor. Weaker motors may share one cable in a chain.', source: 'manual' },
  { text: 'Braking motors push power back and raise the voltage. Above 55 V a motor’s electronics can fail. A battery can take up this power if it is not full.', source: 'manual' },
  { text: 'Switching motor power on can cause a short voltage peak. The maker shows a capacitor (1000 µF, 100 V as an example) after the switch.', source: 'manual' },
  { text: 'The four X4-36-L motors (upper-arm turn and elbow) are rated at 24 V and accept 20 to 55 V. On the 48 V line they can turn faster than their rated speed, so limit their speed in the software.', source: 'x4' },
  { text: 'Keep the 12 V and 6 V servos on separate lines. Their cable carries power and data together, so 12 V would reach the 6 V servos.', source: 'sts3032' },
]

// Proposed answers to the open wiring items. Our own first proposal, built on the facts above:
// nothing here is bought, built or tested yet. Every number must be checked against the maker's sheet.
export interface Proposal { open: string; title: string; points: string[]; check: string }
export const PROPOSALS: Proposal[] = [
  {
    open: 'Battery model, plug and charger',
    title: 'Battery: 12 cells in series',
    points: [
      'Use 12 lithium-ion cells in series (12S). Full, that is 50.4 V; on average about 43 V. Thirteen cells would reach 54.6 V, too close to the 55 V limit, with no room for braking power.',
      'Two layers of 18650 cells do not fit: wrapped, they need about 40 mm, and the waist frame stops the space at 37 mm. One layer of twelve 21700 cells does (12S1P, 6 across and 2 deep): about 216 Wh and 1 kg, checked in the 3D model. The space can grow from 130 to 138 mm wide for the wrap, and 28 mm is left at one end for the battery board (BMS).',
      'An XT90-S plug, which stops the spark, on the main lead. A separate plug for charging and balancing.',
      'A 12S lithium-ion balance charger. For everyday use, charge only to 4.1 V a cell (49.2 V).',
    ],
    check: 'One string of cells gives 60 A at most: measure the robot’s peak current on the bench before trusting it for jumps. Ask the pack maker for a 12S battery board of at least 50 A that never cuts charging on its own (see braking power).',
  },
  {
    open: 'Fuses and their sizes',
    title: 'Fuses: one main, one per branch',
    points: [
      'Every fuse must be rated for 58 V DC or more. Ordinary car blade fuses are rated for 32 V only and may not break the current safely.',
      'One main fuse right after the battery, slow-blow, a little below what the cells, the battery board and the main wire can carry: about 50 A, as the 12S1P pack gives 60 A at most.',
      'On the power board: 15 to 20 A for each X10 and each RH-25 motor. 10 to 15 A for each pair of X8 motors. 5 to 7.5 A for each chain of two or three X6 or X4 motors. One fuse for each converter.',
      'A fuse protects its wire: it must be smaller than what the wire can carry, and larger than the motor’s peak current.',
    ],
    check: 'Read the peak current on each motor’s sheet before choosing the final values.',
  },
  {
    open: 'Wire sizes for the main cables',
    title: 'Wire sizes',
    points: [
      'Battery to emergency stop to power board: 10 AWG.',
      'Power board to each X10 and RH-25 motor: 12 AWG, the same as the X10’s own lead.',
      'Power board to the X8 chains: 14 AWG. To the X6 and X4 chains: 16 to 18 AWG.',
      'Motor bus (CAN): twisted, shielded pair, 24 to 26 AWG.',
      'Fine-strand silicone wire everywhere. Through the joints, cable made for constant bending (robot or drag-chain cable).',
    ],
    check: 'Check each length against its fuse once the routes are measured: long thin wires drop voltage.',
  },
  {
    open: 'Cable lengths and routes, above all through the moving joints',
    title: 'Routes through the joints',
    points: [
      'Draw every cable in the 3D model. Measure it with the joint at both ends of its range.',
      'A loop across a joint needs about its distance from the axis × the angle it turns, plus 20 %.',
      'Run cables close to the joint’s axis where you can, so that they twist instead of bending.',
      'Clamp each cable on both sides of every joint. Only the loop between the clamps may move.',
      'Order 10 to 15 % longer than measured.',
    ],
    check: 'Move one joint 10,000 times on the bench with its cable before the full build.',
  },
  {
    open: 'Plugs between the boards, and holders that stop cables pulling loose',
    title: 'Plugs and cable holders',
    points: [
      'Only plugs that latch: JST-GH or Molex Micro-Fit between boards. No plain push-on pins.',
      'Clamp every cable within about 50 mm of its plug, with P-clips, screw-down tie mounts or printed clamps.',
      'Add the holes for these holders to the parts now, while the covers are still being drawn.',
    ],
    check: 'Pull each cable by hand after fitting: the clamp should take the load, not the plug.',
  },
  {
    open: 'How many motor lines (CAN) to use and which motors share one',
    title: 'Five motor lines',
    points: [
      'One command and its answer take about 250 µs at 1 Mbit/s. At 500 updates a second, one line can carry about 8 motors at full load. Keep each line below three quarters full.',
      'Left leg: 6 motors. Right leg: 6. Waist: 3. Left arm: 4. Right arm: 4. That is 23.',
      'A board with only 2 lines is not enough: 11 or 12 motors on one line allows only about 300 updates a second.',
      'Each line is a chain, not a star, with a 120 Ω resistor at both ends. On the X8, X6 and X4 the bus is in the power plug, so power and data run together.',
    ],
    check: 'Use 6 lines: one small USB adapter per line, as on the Parts list, is the simplest way. Measure the real time per motor on the bench.',
  },
  {
    open: 'The 12 V and 6 V converters, and the supply for the computer',
    title: 'Converters and computer supply',
    points: [
      'Choose converters that accept up to 75 V at the input. Braking can raise the battery line above 55 V for a moment.',
      '12 V: 8 servos × 4.2 A blocked is 34 A at worst; in use, 10 to 15 A. One 15 to 20 A converter, or one 10 A converter for each side.',
      '6 V: 12 servos × 1.2 A is 14 A at worst. One 10 to 15 A converter. Keep the 12 V and 6 V lines apart.',
      'The computer gets its own converter, so that a blocked servo cannot switch it off. A Jetson developer kit takes 19 V.',
    ],
    check: 'Check each converter’s size against the 3D model and its heat in the closed torso.',
  },
  {
    open: 'What the emergency stop cuts. Without motor power the robot falls, so it must hang on a hoist',
    title: 'Emergency stop',
    points: [
      'Two levels. Soft stop: the software tells all motors to hold or go limp slowly. Hard stop: the button opens a relay (contactor) on the 48 V motor line. The button itself does not carry the 50+ A.',
      'The relay’s 12 V coil is fed from a small converter before the relay, through the button’s contact: pressing the button, or a broken cable, cuts the coil and opens the relay (see the Parts list).',
      'The computer and motion sensor are fed from before the relay. They keep running and recording what happened.',
      'The 12 V and 6 V converters sit after the relay, so the servos stop too.',
      'A resistor charges the motor line slowly before the relay closes, together with the capacitor the maker shows (1000 µF, 100 V).',
      'A second, wireless stop button. The robot always hangs on the hoist with a little slack in the line.',
    ],
    check: 'Test the stop on the bench with one motor and a weight before testing it on the robot.',
  },
  {
    open: 'How to handle the power that braking motors send back when the battery is full',
    title: 'Braking power',
    points: [
      'Never fill the battery completely: at 49.2 V there is room for braking power.',
      'A brake resistor that switches on above about 52 V and off below about 50 V, and burns off the extra power as heat. This is the real answer.',
      'A battery board that never cuts charging on its own. If it does, the braking power has nowhere to go and the voltage jumps.',
      'A surge clamp (TVS diode) on the line as the last safety.',
      'In the software, limit how hard the motors brake. Limit the speed of the four X4 motors, as the maker asks.',
    ],
    check: 'Measure the line voltage while a leg brakes hard on the bench with a full battery.',
  },
  {
    open: 'Computer, circuit boards and motion sensor: no model chosen',
    title: 'Computer, boards and motion sensor',
    points: [
      'The motor bus uses six small USB adapters on two small USB hubs, with the servo board (see the Parts list). Choose a computer that can power both hubs from its own USB: the Jetson has two USB stacks of 3 A each, one for each hub.',
      'The BNO085 example is a sensible motion sensor. Mount it on the tray with soft mounts so that motor shaking does not reach it.',
    ],
    check: 'Check each board against its space in the tray before ordering.',
  },
]
