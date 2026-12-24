// The one place a page gets a robot's cost from. Every cost on the site (Describe, Design, Build) reads this,
// and every cost carries the same `*` disclaimer (components/CostNote.tsx), filled from the entry here.
// The figures themselves stay where their parts lists are: data/project.ts (arm) and data/humanoidParts.ts (streamlined).
import { HARDWARE_TOTAL } from '@/data/project'
import { KNOWN_TOTAL, money } from '@/data/humanoidParts'
import { requirements as armRequirements } from '../../../spec/examples/arm.robot.json'

export type CostKind =
  /** Prices read on each shop's own page on a stated date. */
  | 'shop'
  /** Round illustrative figures for a demo: no shop and no date behind them. */
  | 'illustrative'

export interface RobotCost {
  robot: string
  kind: CostKind
  /** US dollars. */
  total: number
  currency: 'USD'
  /** What the total is, in a few words, e.g. "known part prices". */
  what: string
  /** False when parts are still unpriced, so the total is not the robot's full cost. */
  complete: boolean
  /** The date the prices were read, or null when no price was read from a shop. */
  asOf: string | null
  /** Where each price comes from. */
  source: string
  /** What is not counted, beyond the shipping, tax, tools and spares every cost leaves out. */
  missing?: string
}

const COSTS: RobotCost[] = [
  {
    robot: 'arm', kind: 'illustrative', total: HARDWARE_TOTAL, currency: 'USD', what: 'hardware estimate', complete: true, asOf: null,
    source: 'Round example prices for generic parts (serial bus servos, a Raspberry Pi 5, a power supply), written for the demo. No shop was checked, so treat them as a rough guide only.',
    missing: 'Printing (filament is counted, the printer is not).',
  },
  {
    robot: 'humanoid_streamlined', kind: 'shop', total: KNOWN_TOTAL, currency: 'USD', what: 'known part prices', complete: false, asOf: '19 to 23 December 2026',
    source: 'Each line’s own shop page, linked on the Build page (MyActuator motors and Feetech servos at AIFITLAB; bearings, clips, belts and thread lock at Zoro, TME and Motion; screws at Bolt Depot and Monster Bolts). Electronics: ODrive and Adafruit read on 21 December, Pololu and Bravo Electro on 23 December 2026. The examples under “Not chosen yet” were read on 21 and 22 December 2026 and are not in the total; nor are the chosen parts with no US price (the RECOM 12 V converter and the Arcol brake resistor).',
    missing: 'All custom-made parts (aluminium, steel pins, carbon); 3D-printing material; the power board and its converters, the pelvis leg board and the cable drum; cables, clips, ties and connectors; heat-set inserts and extra fasteners; and two chosen parts with no US price read (the RECOM RPMGQ12-20 12 V converter and the Arcol HS100 1R J brake resistor); and every part not chosen yet: battery, computer, motion sensor, rods, relay, fuses, emergency stop and covers.',
  },
]

/** A robot's cost, or null when it has no priced parts list yet. */
export const costFor = (robotId?: string | null): RobotCost | null => COSTS.find(c => c.robot === robotId) ?? null

// ---- budgets ---------------------------------------------------------------------------------------------------
// A budget is not a cost and not a quote. Every page that shows a robot's budget reads it here, with
// <CostNote robot=… budget />, so they all agree.

export interface RobotBudget {
  robot: string
  /** US dollars, for one build. */
  usd: number
  /** How the site names it, e.g. "Rough budget". */
  label: string
  /** Who set it. */
  source: string
  /** A round figure for a demo rather than a budget someone set for a real build. */
  illustrative?: boolean
}

const BUDGETS: RobotBudget[] = [
  { robot: 'humanoid_streamlined', usd: 25_000, label: 'Rough budget', source: 'The owner’s rough budget for one hobbyist build of the streamlined humanoid, set on 23 December 2026.' },
  { robot: 'arm', usd: armRequirements.budget_usd, label: 'Budget (illustrative)', source: 'The bench arm demo’s own figure, from its spec (spec/examples/arm.robot.json).', illustrative: true },
]

/** A robot's budget, or null when none is set. */
export const budgetFor = (robotId?: string | null): RobotBudget | null => BUDGETS.find(b => b.robot === robotId) ?? null

/** What every price on the site leaves out (the `*` on each price says this). */
export const PRICE_EXCLUDES = 'Prices exclude applicable taxes (sales tax, VAT or GST), import duties and tariffs, shipping and handling, customs and brokerage fees, currency conversion and payment fees, and any other charges that apply where you buy.'
export const PRICES_CHANGE = 'Prices and availability can change; each price is as read on the date shown.'

// ---- the rough budget, split ----------------------------------------------------------------------------------
// The streamlined humanoid's rough budget = the known part prices (live, from data/humanoidParts.ts) + one rough
// estimate per item not yet evaluated + a contingency for whatever is left. The rough rows are allowances with a
// stated basis, not prices and not quotes. As items are priced, their real prices move into the known total and the
// rough rows shrink or go; if the total comes in lower, the budget is reduced.

export interface RoughRow {
  item: string
  /** US dollars, rounded: a rough allowance. */
  usd: number
  /** How the figure was arrived at, in one line. */
  basis: string
}

export const ROUGH_ROWS: Record<string, RoughRow[]> = {
  humanoid_streamlined: [
    { item: 'Custom-made metal and carbon parts', usd: 3_000, basis: 'About 8.1 kg of aluminium parts, 0.6 kg of carbon fibre and the steel pins (from the spec’s mass estimate), cut by an online machining service. An allowance; no quote asked for.' },
    { item: 'Parts not chosen yet', usd: 1_133.82, basis: 'The example parts under “Not chosen yet” on the parts list (battery cells, computer, motion sensor, rods, relay, fuses, stop button) at prices read on 21 and 22 December 2026, plus building the battery pack and different choices. Was $1,500; lowered by $366.18 when build round 3 moved the motor bus adapters, USB hubs and converters into the priced list.' },
    { item: 'Power board, leg power board, 12 V converter, brake resistor and its plate, cable drum', usd: 600, basis: 'The two custom boards made and assembled by a board service; two chosen parts with no US price yet: the RECOM RPMGQ12-20 12 V converter (unpriced in US dollars; CHF 53.45 at Simpex) and the Arcol HS100 1R J brake resistor (no US shop page with a price); the 170 × 120 × 3 mm aluminium plate, 4 spacers and thermal compound for the resistor; the printed cable drum. An allowance.' },
    { item: 'Cables, clips, ties and connectors', usd: 400, basis: 'The wiring plan’s order list: 50 cables, 32.2 m of cable runs with 10 % spare (about 1.39 kg of wire), 45 P-clips, 82 cable ties, 7 Y splices, and right-angle USB and power cables for the computer: about $13 a joint for 31 joints. The cable itself is not chosen. An allowance.' },
    { item: 'Heat-set inserts and extra fasteners', usd: 150, basis: 'The screws on the parts list are priced (in Known); this covers inserts for the printed parts and screws bought as spares.' },
    { item: '3D-printing material', usd: 100, basis: 'About 1 kg of printed parts (spec mass estimate), so about 3 kg of filament with failed prints, at about $25–35 a kilogram.' },
    { item: 'Tools', usd: 500, basis: 'Crimpers, hex and torque drivers, soldering iron and a meter, if you do not have them. An allowance.' },
    { item: 'Spares and breakages', usd: 1_000, basis: 'About 6% of the known parts, for a part broken in assembly or in the first falls. An allowance.' },
  ],
}

/** Parts proposed but not chosen yet that have a public list price: read on the shop's own page, quantity 1, not in
 *  the parts list's known total. When a part is chosen, it moves into the parts list and out of here. */
export interface PricedRow { item: string; usd: number; shop: string; url: string; asOf: string }

export const PRICED_ROWS: Record<string, PricedRow[]> = {
  humanoid_streamlined: [
    // Empty since build round 3 (24 Dec 2026): the Pololu D24V150F6 and the Mean Well RSDW40G-12 were chosen and are
    // now in the parts list's known total.
  ],
}

/** The rough budget split into known prices, rough rows and the contingency that makes it add up exactly. */
export function budgetSplit(robotId: string) {
  const b = budgetFor(robotId), c = costFor(robotId), rows = ROUGH_ROWS[robotId]
  if (!b || !c || !rows) return null
  const known = c.total
  const priced = PRICED_ROWS[robotId] ?? []
  const pricedSum = Math.round(priced.reduce((s, r) => s + r.usd, 0) * 100) / 100
  const rough = rows.reduce((s, r) => s + r.usd, 0)
  return { budget: b.usd, known, priced, pricedSum, rows, rough, contingency: Math.round((b.usd - known - pricedSum - rough) * 100) / 100, cost: c }
}

/** The assumptions behind a rough budget, as plain sentences (shown on Describe and behind its `*`). */
export function budgetAssumptions(robotId: string): string[] {
  const split = budgetSplit(robotId)
  if (!split) return []
  return [
    'For one hobbyist build, not the price of a product. Not a quote.',
    `Known parts priced so far: ${money(split.known)}, read on each shop’s page on ${split.cost.asOf}.`,
    ...(split.pricedSum ? [`Proposed parts with a list price, not chosen yet: ${money(split.pricedSum)}.`] : []),
    `The rest is rough estimates for items not yet evaluated (${money(split.rough)}), plus ${money(split.contingency)} contingency. The Build page shows each one and its basis.`,
    'In US dollars (USD). ' + PRICE_EXCLUDES,
    'As items are priced, rough estimates are replaced with real prices; if the total comes in lower, the budget will be reduced.',
    PRICES_CHANGE,
  ]
}

/** A cost as text: `$16,880.06`, or `$221` for whole dollars. */
export const usd = (v: number) => (Number.isInteger(v) ? `$${v.toLocaleString('en-US')}` : money(v))

/** What the Design checkpoint says about cost, per robot: that robot's own figure, or a plain note that it has none. */
export function checkpointCost(robotId?: string | null): { text: string; cost: RobotCost | null } {
  const c = costFor(robotId)
  if (!c) return { text: 'This robot has no hardware estimate yet.', cost: null }
  const amount = `${usd(c.total)} ${c.what}`
  return { text: c.complete ? `the ${amount}` : `the ${amount} (not the full cost: custom-made parts and electronics are not priced yet)`, cost: c }
}
