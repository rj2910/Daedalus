// Parts to buy for the streamlined humanoid. Quantities: spec/examples/humanoid_streamlined.robot.json and cad/templates/streamlined.py.
// Every link was opened and every price read off the shop's own page on SEEN. A price is never filled in from memory: no price, no number.
import { SCREWS } from '@/data/assembly'

export const SEEN = '19 December 2026'
export interface Link { label: string; url: string }
/** `each`: price of one piece. `pack`: pieces and price of a pack. Either or both, as the shop sells it. US dollars. */
export interface Price { each?: number; pack?: { n: number; price: number } }
export interface Part { name: string; where: string; maker?: string; model: string; qty: number; price?: Price; links: Link[]; note?: string }
export interface Group { name: string; intro?: string; parts: Part[] }
export interface OpenPart { name: string; need: string; example?: string; price?: string; links?: Link[] }

const LAB = 'https://aifitlab.com/products/', RMD = 'https://www.myactuator.com/', BOLT = 'https://boltdepot.com/', ZORO = 'https://www.zoro.com/', TME = 'https://www.tme.com/ca/en/details/'
const lab = (h: string): Link => ({ label: 'AIFITLAB', url: LAB + h })
const maker = (url: string): Link => ({ label: 'Maker', url })

/** Cheapest way to buy at least `qty`: how many packs, how many single pieces, and the sum. Null without a price. */
export function basket(qty: number, p?: Price): { packs: number; singles: number; sum: number } | null {
  if (!p || (p.each === undefined && !p.pack)) return null
  const each = p.each ?? Infinity
  if (!p.pack) return { packs: 0, singles: qty, sum: qty * each }
  const full = Math.floor(qty / p.pack.n), rest = qty - full * p.pack.n
  const single = rest > 0 && rest * each < p.pack.price
  const packs = full + (rest > 0 && !single ? 1 : 0), singles = single ? rest : 0
  return { packs, singles, sum: packs * p.pack.price + (singles ? singles * each : 0) }
}

const MOTORS: Group = {
  name: 'Motors and servos',
  intro: 'The 31 body joints use 23 motors and 8 servos. Twelve small servos move the fingers. Order the motors without the extra accessory kit.',
  parts: [
    { name: 'Hip swing and knee motor', where: 'Hip pitch and knee, both legs', maker: 'MyActuator', model: 'RMD-X10-P20-200-E (V4.1)', qty: 4, price: { each: 899 }, links: [lab('myactuator-rmd-x10-200-motor'), maker(`${RMD}x10-200-details`)] },
    { name: 'Hip side motor', where: 'Hip roll, both legs', maker: 'MyActuator', model: 'EPS-RH-25-100-E-N-D, without brake', qty: 2, price: { each: 1300 }, links: [lab('myactuator-rh-25-motor'), maker(`${RMD}rh-25details`)], note: 'Choose “RH-25-100” and “Without Brake”.' },
    { name: 'Hip turn, ankle and waist motor', where: '2 hip yaw, 4 ankle, 2 waist', maker: 'MyActuator', model: 'RMD-X8-P20-120-E (V4)', qty: 8, price: { each: 645 }, links: [lab('myactuator-rmd-x8-120-motor'), maker(`${RMD}x8-120details`)] },
    { name: 'Waist turn and shoulder motor', where: '1 waist yaw, 4 shoulder', maker: 'MyActuator', model: 'RMD-X6-P20-60-E (V4)', qty: 5, price: { each: 490 }, links: [lab('myactuator-rmd-x6-60-motor'), maker(`${RMD}x6-60details`)] },
    { name: 'Upper-arm turn and elbow motor', where: 'Shoulder yaw and elbow, both arms', maker: 'MyActuator', model: 'RMD-X4-P36-36-E-L (V4.1)', qty: 4, price: { each: 400 }, links: [lab('myactuator-rmd-x4-36-l-motor'), maker(`${RMD}x4-36-l-details`)], note: 'Take the “L” version. The X4-36 without L is a different motor.' },
    { name: 'Wrist and neck servo', where: '6 wrist, 2 neck', maker: 'Feetech', model: 'STS3250 (ST-3250-C001)', qty: 8, price: { each: 97 }, links: [lab('feetech-sts3250-servo-motor'), maker('https://www.feetechrc.com/562636')], note: 'The steps use the M2 screws and the horn from its bag. Check they are there.' },
    { name: 'Finger servo', where: '6 in each hand', maker: 'Feetech', model: 'STS3032 (ST-3032-C001)', qty: 12, price: { each: 40 }, links: [lab('feetech-sts3032-servo-motor'), maker('https://www.feetechrc.com/6v-45kg-magnetic-code-360-degree-serial-bus-steering-gear')], note: 'The finger drive is still being designed, so buy these last.' },
  ],
}

const MOVING: Group = {
  name: 'Bearings, bushings, clips and belts',
  parts: [
    { name: 'Ball bearing 15 × 28 × 7 mm, sealed', where: 'Hip roll and knee', maker: 'Tritan', model: '61902-2RS, the same size as 6902-2RS', qty: 4, price: { each: 4.45 }, links: [{ label: 'Zoro', url: `${ZORO}tritan-radial-ball-bearing-ps-15mm-61902-2rs-61902-2rs-prx/i/G2098227/` }] },
    { name: 'Ball bearing 12 × 24 × 6 mm, sealed', where: 'Shoulder roll and elbow', maker: 'Tritan', model: '61901-2RS, the same size as 6901-2RS', qty: 4, price: { each: 3.5 }, links: [{ label: 'Zoro', url: `${ZORO}tritan-radial-ball-bearing-ps-12mm-61901-2rs-61901-2rs-prx/i/G2727518/` }] },
    { name: 'Plain bushing with collar, 12 mm bore, 9 mm long', where: 'Ankle joints', maker: 'igus', model: 'GFM-1214-09', qty: 8, price: { each: 3.11 }, links: [{ label: 'TME', url: `${TME}gfm-1214-09/plain-bearings/igus/` }] },
    { name: 'Plain bushing with collar, 10 mm bore, 9 mm long', where: 'Waist joint, front and rear', maker: 'igus', model: 'GFM-1012-09', qty: 2, price: { each: 2.81 }, links: [{ label: 'TME', url: `${TME}gfm-1012-09/plain-bearings/igus/` }], note: 'Its collar is 18 mm wide; the drawing shows 17 mm.' },
    { name: 'Plain bushing with collar, 10 mm bore, 6 mm long', where: 'Waist joint, left and right', maker: 'igus', model: 'GFM-1012-06', qty: 2, price: { each: 2.77 }, links: [{ label: 'TME', url: `${TME}gfm-1012-06/plain-bearings/igus/` }], note: 'Its collar is 18 mm wide; the drawing shows 17 mm.' },
    { name: 'Shaft clip for a 12 mm shaft', where: 'Ankle joints', maker: 'Zoro Select', model: 'M36000.012.0001', qty: 2, price: { pack: { n: 100, price: 7.15 } }, links: [{ label: 'Zoro', url: `${ZORO}zoro-select-external-retaining-ring-for-shaft-steel-plain-finish-100-pk-m360000120001/i/G2276955/` }] },
    { name: 'Shaft clip for a 10 mm shaft', where: 'Waist joint', maker: 'Zoro Select', model: 'M36000.010.0001', qty: 1, price: { pack: { n: 100, price: 5.65 } }, links: [{ label: 'Zoro', url: `${ZORO}zoro-select-external-retaining-ring-for-shaft-steel-plain-finish-100-pk-m360000100001/i/G2276961/` }] },
    { name: 'Toothed belt, 64 teeth', where: 'Wrist pitch. 3 mm pitch, 192 mm long, 9 mm wide', maker: 'D&D', model: '192-3M-09E', qty: 2, price: { pack: { n: 7, price: 8.05 } }, links: [{ label: 'Zoro', url: `${ZORO}dd-curvilinear-timing-belt-64-teeth-fiberglass-192-mm-wide-3-mm-pitch-192-3m-09e-192-3m-09e/i/G016188256/` }], note: 'The design sets the size, not the brand. Ask the shop to confirm it fits HTD-3M pulleys.' },
    { name: 'Toothed belt, 47 teeth', where: 'Wrist yaw. 3 mm pitch, 141 mm long, 9 mm wide', maker: 'Optibelt', model: 'Omega 141-3M-9', qty: 2, price: { each: 16.94 }, links: [{ label: 'Motion', url: 'https://www.motion.com/products/sku/04628637' }], note: 'The design sets the size, not the brand.' },
  ],
}

// class 12.9, black: [price of one, price of a bag of 100]
const cap = (d: string) => `${BOLT}Metric_socket_cap_Class_12.9_alloy_steel_black_oxide_finish_${d}`
const CAP25 = cap('2.5mm_x_0.45mm'), CAP3 = cap('3mm_x_0.5mm'), CAP4 = cap('4mm_x_0.7mm'), CAP5 = cap('5mm_x_0.8mm')
const CSK3 = `${BOLT}Metric_socket_flat_head_Class_12.9_alloy_steel_black_oxide_finish_3mm_x_0.5mm`
const bag = (url: string, no: string, each: number, hundred: number) => ({ shop: 'Bolt Depot', url, no, price: { each, pack: { n: 100, price: hundred } } as Price })
const ten = (d: 4 | 5, no: string, price: number) => ({ shop: 'Monster Bolts', url: `https://monsterbolts.com/products/socket-cap-b12-9-m${d}`, no, price: { pack: { n: 10, price } } as Price })
const SCREW_SHOP: Record<string, { shop: string; url: string; no: string; price: Price }> = {
  'M2.5 x 16|cap head': bag(CAP25, '13333', 0.22, 14.52),
  'M3 x 6|cap head': bag(CAP3, '13634', 0.11, 7.42), 'M3 x 10|cap head': bag(CAP3, '13636', 0.11, 7.66), 'M3 x 12|cap head': bag(CAP3, '13637', 0.12, 7.72),
  'M3 x 8|countersunk': bag(CSK3, '13250', 0.16, 8.48), 'M3 x 12|countersunk': bag(CSK3, '13252', 0.17, 10.23),
  'M4 x 10|cap head': bag(CAP4, '6506', 0.12, 8.29), 'M4 x 12|cap head': bag(CAP4, '6507', 0.13, 8.39), 'M4 x 14|cap head': bag(CAP4, '6508', 0.13, 8.68), 'M4 x 16|cap head': bag(CAP4, '6509', 0.13, 8.88),
  'M4 x 22|cap head': ten(4, 'M4 × 22, pack of 10', 1.66),
  'M5 x 10|cap head': bag(CAP5, '6519', 0.13, 8.63), 'M5 x 12|cap head': bag(CAP5, '6520', 0.13, 8.72), 'M5 x 14|cap head': bag(CAP5, '6521', 0.14, 9.16), 'M5 x 16|cap head': bag(CAP5, '6522', 0.14, 9.36), 'M5 x 25|cap head': bag(CAP5, '6524', 0.17, 11.12),
  'M5 x 18|cap head': ten(5, 'M5 × 18, pack of 10', 1.48),
}
const FASTENERS: Group = {
  name: 'Screws and thread lock',
  intro: 'Class 12.9 black steel. The numbers are exact, so add a few spares of each. The M2 screws come with the servos.',
  parts: [
    ...SCREWS.map((s): Part => {
      const q = SCREW_SHOP[`${s.size}|${s.head}`]
      return { name: `${s.size.replace(' x ', ' × ')} ${s.head}`, where: '', model: q ? (q.shop === 'Bolt Depot' ? `Product ${q.no}` : q.no) : 'No shop checked yet', qty: s.count, price: q?.price, links: q ? [{ label: q.shop, url: q.url }] : [] }
    }),
    { name: 'M4 × 6 set screw', where: 'Locks the ankle shafts', model: 'Product 8836', qty: 2, price: { each: 0.12 }, links: [{ label: 'Bolt Depot', url: `${BOLT}Metric_set_screws_Allen_Cup_point_Alloy_steel_black_oxide_finish_4mm_x_0.7mm` }], note: 'The drawing leaves 6 mm for it. The design does not name a length.' },
    { name: 'M4 × 4 set screw', where: 'Locks the waist shaft', model: 'Product 8834', qty: 1, price: { each: 0.11 }, links: [{ label: 'Bolt Depot', url: `${BOLT}Metric_set_screws_Allen_Cup_point_Alloy_steel_black_oxide_finish_4mm_x_0.7mm` }], note: 'The drawing leaves 4 mm for it. The design does not name a length.' },
    { name: 'Screws and nuts for the converter bracket and relay mount', where: 'Inside the chest: bracket on the front wall, rail on the bracket, relay mount under the top plate, relay on its mount', model: 'M3 button head (ISO 7380): 2 × 12, 3 × 10, 2 × 8; M4 × 8 countersunk (ISO 10642): 2; M3 nuts: 7', qty: 16, links: [], note: 'No shop checked yet. Held by nuts in the printed parts: tighten gently.' },
    { name: 'Thread lock, medium strength, 10 ml', where: 'Wherever a step says so', maker: 'Loctite', model: '243', qty: 1, price: { each: 21.89 }, links: [{ label: 'Zoro', url: `${ZORO}loctite-primerless-threadlocker-loctite-243-blue-medium-strength-liquid-10-ml-bottle-1329837/i/G0366222/` }], note: 'The guide asks for medium strength. The brand is our example.' },
  ],
}

const CUSTOM: Group = {
  name: 'Have it made',
  intro: 'These parts exist only as our drawings. Send the 3D files to a workshop and ask for a quote. The links are examples of such services, not recommendations.',
  parts: [
    { name: 'Aluminium parts', where: 'Pelvis, brackets, rings, cranks, feet, wrists and four pulley sets', model: 'Aluminium 7075-T6, CNC milled and turned', qty: 69, links: [{ label: 'Xometry', url: 'https://www.xometry.com/capabilities/cnc-machining-service/cnc-aluminum/' }], note: 'The belt pulleys (14, 15, 30 and 35 teeth) are part of these pieces.' },
    { name: 'Steel pins and shafts', where: '8 bearing pins, 6 joint pins and 3 hollow shafts', model: 'Hardened steel, turned, some with a thread and a key socket', qty: 17, links: [{ label: 'Xometry', url: 'https://www.xometry.com/capabilities/cnc-machining-service/' }], note: 'The steel grade is not chosen yet.' },
    { name: 'Carbon tubes', where: '2 thighs, 2 forearms', model: 'Carbon fibre, cut to length and bonded to metal ends', qty: 4, links: [{ label: 'DragonPlate', url: 'https://dragonplate.com/custom-carbon-fiber-fabrication' }], note: 'The glue is not chosen yet.' },
    { name: 'Carbon plates', where: '2 shin channels, 1 electronics tray', model: 'Carbon fibre, moulded or cut by CNC', qty: 3, links: [{ label: 'DragonPlate', url: 'https://dragonplate.com/cnc-cutting-service' }] },
    { name: 'Printed parts', where: 'Torso, back, head, palms, fingers, the converter bracket (it carries the relay coil supply) and the motor relay mount', model: 'PA12-CF nylon with carbon fibre, about 0.98 kg', qty: 39, links: [{ label: 'JLC3DP', url: 'https://jlc3dp.com/help/article/pa12-cf-plastic' }], note: 'The torso and back may still change a little, so order them last.' },
  ],
}

export const GROUPS: Group[] = [MOTORS, MOVING, FASTENERS, CUSTOM]

// not fixed by the design: at most an example, never counted in the total
export const NOT_CHOSEN: OpenPart[] = [
  // Molicel INR-21700-P50B: size, weight, current and voltages read off Molicel's data sheet; price read on Battery Junction's page (10 to 24 cells) on 22 December 2026.
  // Fit checked in the 3D model on 22 December 2026: the battery space is 130 × 168 × 33 mm (it can grow to 138 wide); 1.2 mm under it for the straps, then the waist frame.
  { name: 'Battery, 1', need: 'About 48 V, and never above 55 V when full. Space 130 × 168 × 33 mm, 1.4 kg planned; it can grow to 138 mm wide. Two hook-and-loop straps hold it under the tray. Two layers of 18650 cells are too tall once wrapped, so: one layer of twelve 21700 cells in series (12S1P), 6 across and 2 deep, with the battery board (BMS) in the 28 mm left at one end. Have a pack maker build it, with a 12S board of at least 50 A that never cuts charging on its own, and an XT90-S lead.', example: '12 × Molicel P50B 21700, 5 Ah, 60 A each: 43.2 V, 50.4 V full, about 216 Wh. Cells 21.55 × 70.15 mm, 71 g each; 129 × 140 × 22 mm and 852 g of cells, about 1 kg built. Price read 22 December 2026, cells only', price: '12 × $10.50 = $126.00', links: [{ label: 'Battery Junction', url: 'https://www.batteryjunction.com/products/molicel-inr21700-p50b' }, { label: 'Data sheet', url: 'https://www.fsaeonline.com/content/Molicel-TDS--INR-21700-P50B-80122.pdf' }] },
  // ODrive USB-CAN Adapter: price read on its US shop page on 21 December 2026; size from its datasheet. One-box 6-line interfaces (PEAK PCAN-USB X6, 170 × 93 × 65 mm, 550 g) do not fit the space.
  { name: 'Motor bus adapters (CAN), 6', need: 'Six lines at 1 Mbit/s, one adapter each: left leg, right leg, waist, left arm, right arm and a spare. See the connection plan. Six small adapters laid out 3 × 2 take about 108 × 80 × 14 mm of the 110 × 80 × 25 mm space. They plug into the USB hubs below, and must share a ground with the motors.', example: 'ODrive USB-CAN Adapter, 36 × 40 × 14 mm, standard Linux CAN driver (gs_usb), price read 21 December 2026', price: '6 × $37.00 = $222.00', links: [{ label: 'ODrive', url: 'https://shop.odriverobotics.com/products/usb-can-adapter' }, { label: 'Datasheet', url: 'https://docs.odriverobotics.com/v/latest/hardware/usb-can-datasheet.html' }] },
  // Jetson Orin Nano Developer Kit user guide (hardware layout), read 22 December 2026 (19 V 45 W supply and price on SparkFun's page, 7 to 25 W on NVIDIA's product page): two dual-stacked USB 3.2 Type-A connectors, each stack limited to 3 A on VBUS.
  // Adafruit CH334F Mini 4-Port USB Hub Breakout (5997): size, weight and price read on its shop page on 21 December 2026.
  // Replaces the Waveshare USB-HUB-7U (114 × 51 × 21 mm): tested in the CAD on 21 December 2026, it only fit above the boards with right-angle plugs and no room for its own sockets.
  { name: 'USB hubs, 2', need: 'Eight USB ports in all, for the six motor bus adapters and the servo bus board. Two small hub boards, each on its own cable from the computer. They lie in the 11 mm left above the six adapters, inside the motor bus space. Their ports are pads: solder a short USB-C cable to each, and clamp it. Powered from the computer’s USB: plug the two hubs into different USB stacks of the computer. Each stack of the Jetson gives 3 A, and four devices need 2 A at most under the USB rules, so the 5 V converter below is likely not needed.', example: 'Adafruit CH334F Mini 4-Port USB Hub Breakout, 4 × USB 2.0, 31.6 × 20.4 × 4.8 mm, 2.9 g, four mounting holes, price read 21 December 2026', price: '2 × $4.95 = $9.90', links: [{ label: 'Adafruit', url: 'https://www.adafruit.com/product/5997' }, { label: 'Guide', url: 'https://learn.adafruit.com/adafruit-ch334f-mini-4-port-usb-hub-breakout' }] },
  // Mean Well DDR-15L-5: input range, size and weight from Mean Well's DDR-15 datasheet; price read on Bravo Electro's page on 21 December 2026.
  { name: '5 V converter, 0 or 1', need: 'Only if the computer’s USB cannot feed the hubs: measure their current on the bench first. Worked out on paper, it can (see the USB hubs). If it is needed: it feeds the USB hubs from the battery. It must take the whole battery range, about 36 V empty to 50.4 V full, plus braking peaks: choose one rated up to 75 V. 3 A is plenty for the hubs. Connect it before the emergency stop relay, like the computer, so the motor bus adapters keep talking when the motors are cut. The relay coil supply below takes the printed bracket inside the front of the chest, just left of the middle (checked against the 3D model); this converter would need a second place.', example: 'Mean Well DDR-15L-5, 18 to 75 V in, 5 V 3 A out, isolated, 17.5 × 90 × 54.5 mm, 68 g, clips onto the DIN rail below, price read 21 December 2026', price: '$20.50', links: [{ label: 'Bravo Electro', url: 'https://bravoelectro.com/ddr-15l-5.html' }, { label: 'Data sheet', url: 'https://www.meanwell.com/Upload/PDF/DDR-15/DDR-15-SPEC.PDF' }] },
  // AutomationDirect DN-R35S-075-4: length, material and price read on its shop page on 21 December 2026.
  { name: 'DIN rail, 1 piece', need: 'A standard 35 mm rail (35 × 7.5 mm) for the relay coil supply (or the 5 V converter, if it is needed) to clip onto. Cut an 18 mm piece and drill two 3.2 mm holes; two M3 × 8 screws hold it to the converter bracket. It sits between the chest’s front wall and the bracket’s lip, which also stop the converter sliding off, so no end stops are needed.', example: 'AutomationDirect DN-R35S-075-4, 75 mm long, plated steel, pack of 4, price read 21 December 2026', price: '$6.50 for 4', links: [{ label: 'AutomationDirect', url: 'https://www.automationdirect.com/adc/shopping/catalog/wire_-a-_cable_management/din_rail/din_rail/dn-r35s-075-4' }] },
  { name: 'Servo bus board', need: 'Links the computer to the wrist, neck and finger servos.', example: 'Feetech FE-URT-2', price: '$15.00', links: [lab('feetech-fe-urt-2-module')] },
  { name: 'Computer, 1', need: 'Space 110 × 90 × 35 mm, 0.35 kg planned. NVIDIA’s pages give no outer size for the kit: measure it before ordering the torso. It has four USB ports in two stacks of 3 A each, one stack for each USB hub, and runs on 19 V (a 45 W supply comes with it), from its own converter before the relay. 7 to 25 W.', example: 'NVIDIA Jetson Orin Nano Super Developer Kit', price: '$399.00', links: [{ label: 'SparkFun', url: 'https://www.sparkfun.com/nvidia-jetson-orin-nano-developer-kit.html' }] },
  { name: 'Motion sensor (IMU), 1', need: 'Space 30 × 30 × 10 mm.', example: 'Adafruit BNO085 board', price: '$29.50', links: [{ label: 'Adafruit', url: 'https://www.adafruit.com/product/4754' }] },
  // J.W. Winco DIN71802-13-M8-C: price and stock read on Zoro's page on 22 December 2026.
  { name: 'Ankle and waist rods, 6', need: 'Aluminium rods, 8 mm thick, with a ball socket at each end. Ball to ball: two 189 mm, two 92 mm, two 80.8 mm. The 3D model has 13 mm balls on the feet, the ankle cranks, the waist bracket and the waist cranks, to suit these joints, checked against the rest of the robot across the ankle and waist ranges. Thread each rod M8 at both ends, one end left-handed, so that turning it sets its length.', example: 'J.W. Winco DIN71802-13-M8-C angled ball joint, 13 mm ball, M8, steel, 12 needed (one at each rod end). Price read 22 December 2026', price: '12 × $4.65 = $55.80', links: [{ label: 'Zoro', url: 'https://www.zoro.com/jw-winco-din71802-13-m8-c-angled-ball-joint-8nxf3a/i/G4604810/' }] },
  // OptiFuse MIDA-50A: 58 V DC, 2 kA at 58 V DC, fast-acting; price and stock read on Zoro's page on 22 December 2026.
  { name: 'Main fuse, 1 (+1 spare)', need: 'Right after the battery, rated for 58 V DC or more. 50 A, below the 60 A the cells can give. Bolt-on, in a MIDI fuse holder (not chosen).', example: 'OptiFuse MIDA-50A, MIDI, 50 A, 58 V DC, breaks 2 kA at 58 V DC. Listed as fast-acting, not slow-blow: check it does not blow when all motors start at once. Price read 22 December 2026', price: '2 × $3.95 = $7.90', links: [{ label: 'Zoro', url: 'https://www.zoro.com/optifuse-automotive-bolt-on-fuse-mida-series-30a-to-200a-fast-acting-midi-style-mida-50a/i/G413841877/' }] },
  // Littelfuse 997 Series MINI 58V: sizes 2 to 30 A and 1 kA at 58 V DC read on Littelfuse's page; 5 A price and stock read on Farnell's page on 22 December 2026.
  { name: 'Branch fuses, one per motor branch and converter', need: 'Rated for 58 V DC: ordinary car blade fuses are 32 V only. Sizes as in the wiring plan’s feed table: 20 A for each X10 and each hip turn X8, 15 A for each RH-25 and the waist turn X6, 25 A for each pair of X8, 20 A for each pair of X6, 10 A for each pair of X4; 16 motor feeds in all. The power board that holds them is not chosen or drawn yet.', example: 'Littelfuse MINI 58V (997 series): 2, 3, 4, 5, 10, 15, 20, 25 and 30 A, breaks 1 kA at 58 V DC, fast-acting. Price read 22 December 2026, for the 5 A size', price: 'US$1.11 each, US$0.88 from 10', links: [{ label: 'Littelfuse', url: 'https://www.littelfuse.com/products/fuses-overcurrent-protection/fuses/automotive-fuses/blade-fuses-shunt/mini/997' }, { label: 'Farnell', url: 'https://il.farnell.com/littelfuse/0997005-wxn/auto-blade-fuse-5a-58v/dp/2748834' }] },
  // TE Kilovac LEV100A4ANG: 100 A, 12 V coil (pick-up 8 V, 461 mA, 5.5 W), body about 39.5 mm across and 58 mm tall, read off TE's data sheet on Farnell; price, stock and 0.19 kg read on Farnell's page on 22 December 2026.
  // The 48 V coil (LEV100A6ANG) would need no 12 V supply, but Farnell sells it only by 50 (US$160.76 each), read 22 December 2026.
  { name: 'Motor relay (contactor), 1', need: 'Opens the 48 V motor line when the stop button is pressed: the button only carries the coil current. 50 A or more at 60 V DC, sealed. Its coil needs a supply that stays on when the motors are cut. A resistor and the maker’s 1000 µF capacitor charge the motor line before it closes (not chosen). Only one place in the torso is big enough: lying across the middle of the chest, in front of the neck servo and behind the converter bracket, in a box 40 × 72 × 48 mm (x 10 to 50 mm, z 1054 to 1102 mm), checked against the 3D model. The shoulder motors sit right past both ends, so turn the cable lugs on its studs up. It hangs in a printed mount under the chest’s top plate, held by three M3 × 10 screws from above (three 3.2 mm holes drawn in the torso); two M4 × 8 countersunk screws hold its bottom plate to the mount’s end wall. The plate’s hole spacing is not confirmed from TE’s drawing: the wall has slots for 25 to 35 mm, so check the relay before printing. Checked against the 3D model: no clashes, and it goes in through the open back before the neck servo.', example: 'TE Kilovac LEV100A4ANG, 100 A, 12 V coil (0.46 A), sealed, about 40 mm across and 58 mm tall, 0.19 kg, two M4 screws. Price read 22 December 2026', price: 'US$143.45', links: [{ label: 'Farnell', url: 'https://il.farnell.com/te-connectivity-kilovac/lev100a4ang/load-current-inductive-100a/dp/1436198' }, { label: 'Data sheet', url: 'https://www.farnell.com/datasheets/1728703.pdf' }, { label: 'Mount STEP', url: `${import.meta.env.BASE_URL}models/relay_mount.step` }, { label: 'Mount STL', url: `${import.meta.env.BASE_URL}models/relay_mount.stl` }] },
  // Mean Well DDR-15L-12: 18 to 75 V in, 12 V 1.25 A, price read on Bravo Electro's page on 22 December 2026.
  { name: 'Relay coil supply (12 V), 1', need: 'Feeds the relay’s coil through the stop button, from before the relay, so it stays on. 0.46 A for the coil. It lies on the printed converter bracket inside the front of the chest, just left of the middle, with its wires out at both ends: checked against the 3D model. Two M3 × 12 screws hold the bracket through the front wall, in two 3.2 mm holes drawn in the torso. Wire the converter before it goes in, as its terminal screws cannot be reached in the chest. The bracket goes in through the open back before the neck servo.', example: 'Mean Well DDR-15L-12, 18 to 75 V in, 12 V 1.25 A out, 17.5 × 90 × 54.5 mm, DIN rail. Price read 22 December 2026', price: '$20.50', links: [{ label: 'Bravo Electro', url: 'https://bravoelectro.com/ddr-15l-12.html' }, { label: 'Bracket STEP', url: `${import.meta.env.BASE_URL}models/converter_bracket.step` }, { label: 'Bracket STL', url: `${import.meta.env.BASE_URL}models/converter_bracket.stl` }] },
  // AutomationDirect GCX3131 and SA101SL: price and stock read on AutomationDirect's pages on 22 December 2026.
  { name: 'Stop button and its box, 1', need: 'A red mushroom button that locks when pressed and turns to release, with one contact that opens (N.C.), in a hand-held box on a cable to the robot. The wireless second button is not chosen.', example: 'AutomationDirect GCX3131, 22 mm, 40 mm red mushroom, twist to release, 1 N.C., IP65, $12.00; in an AutomationDirect SA101SL one-hole box, 70 × 70 × 51 mm, yellow cover, $9.50. Prices read 22 December 2026', price: '$12.00 + $9.50 = $21.50', links: [{ label: 'Button', url: 'https://www.automationdirect.com/adc/shopping/catalog/pushbuttons_-z-_switches_-z-_indicators/emergency_stop_pushbuttons/gcx3131' }, { label: 'Box', url: 'https://www.automationdirect.com/adc/shopping/catalog/enclosures_-a-_racks/pushbutton_enclosures/sa101sl' }] },
  { name: 'Power board, 12 V, 6 V and 19 V converters', need: 'See the connection plan. Not chosen yet: each converter must take up to 75 V in and fit the torso.' },
  { name: 'Cables and plugs', need: 'Routes, lengths, wire sizes and fuses are in the wiring plan (about 34 m of wire and bus cable with 10 % spare, from the CAD). The cable itself is not chosen: fine-strand silicone or robot cable rated for constant bending, at least 10 × its diameter in bending radius.' },
  { name: 'Shin covers, 2', need: 'Printed in PA12, solid, 2 mm: about 40 g each, drawn in the CAD (cover_shank). Each is held by four M3 × 8 screws into M3 rivet nuts set in the carbon shin plate’s flanges. The robot carries no covers above the knee (the owner’s choice, for the knee’s margin).' },
  { name: 'Battery straps, 2', need: 'Hook-and-loop strap, 20 mm wide, about 450 mm long, with a buckle or a rubber-backed face. Each passes round battery and tray through the slots beside the battery and over the tray under the boards (drawn in the CAD).' },
  { name: 'Board screws', need: '8 countersunk M3 × 10 screws up through the tray, 8 nylon spacers 6 mm across and 3 mm high, 8 M3 nylon-insert nuts: four for the computer, four for the plate that carries the six bus adapters and the two USB hubs. The holes in the boxes drawn for them are 7 mm from each end; move them to the chosen boards’ own holes.' },
]

export const groupTotal = (g: Group) => g.parts.reduce((s, p) => s + (basket(p.qty, p.price)?.sum ?? 0), 0)
export const KNOWN_TOTAL = GROUPS.reduce((s, g) => s + groupTotal(g), 0)
export const money = (v: number) => `$${v.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
