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

export const OPEN_WIRING = [
  'Battery model, plug and charger',
  'Fuses and their sizes',
  'Wire sizes for the main cables',
  'Cable lengths and routes, above all through the moving joints',
  'Plugs between the boards, and holders that stop cables pulling loose',
  'How many motor lines (CAN) to use and which motors share one',
  'The 12 V and 6 V converters, and the supply for the computer',
  'What the emergency stop cuts. Without motor power the robot falls, so it must hang on a hoist',
  'How to handle the power that braking motors send back when the battery is full',
  'Computer, circuit boards and motion sensor: no model chosen',
]
