// The one place a page gets a robot's cost from. Every cost on the site (Describe, Design, Build) reads this,
// and every cost carries the same `*` disclaimer (components/CostNote.tsx), filled from the entry here.
// The figures themselves stay where their parts lists are: data/project.ts (arm) and data/humanoidParts.ts (streamlined).
import { HARDWARE_TOTAL } from '@/data/project'
import { KNOWN_TOTAL, SEEN, money } from '@/data/humanoidParts'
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
    robot: 'humanoid_streamlined', kind: 'shop', total: KNOWN_TOTAL, currency: 'USD', what: 'known part prices', complete: false, asOf: SEEN,
    source: 'Each line’s own shop page, linked on the Build page (MyActuator motors and Feetech servos at AIFITLAB; bearings, clips, belts and thread lock at Zoro, TME and Motion; screws at Bolt Depot and Monster Bolts). The examples under “Not chosen yet” were read on 21 and 22 December 2026 and are not in the total.',
    missing: 'All custom-made parts (aluminium, steel pins, carbon); 3D-printing material; the power board and its converters, the pelvis leg board and the cable drum; cables, clips, ties and connectors; heat-set inserts and extra fasteners; and every part not chosen yet: battery, computer, motor bus adapters, motion sensor, rods, relay, fuses, emergency stop and covers.',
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
    { item: 'Custom-made metal and carbon parts', usd: 3_000, basis: 'About 7.9 kg of aluminium parts, 0.6 kg of carbon fibre and the steel pins (from the spec’s mass estimate), cut by an online machining service. An allowance; no quote asked for.' },
    { item: 'Parts not chosen yet', usd: 1_500, basis: 'The example parts under “Not chosen yet” on the parts list (battery cells, computer, motor bus adapters, motion sensor, rods, relay, fuses, stop button) add up to about $1,100 at prices read on 21 and 22 December 2026; the rest allows for building the battery pack and for different choices.' },
    { item: 'Power board and converters, pelvis leg board, cable drum', usd: 600, basis: 'Two or three small custom circuit boards made and assembled by a board service, with their converters and connectors. An allowance; not designed to a parts list yet.' },
    { item: 'Cables, clips, ties and connectors', usd: 400, basis: 'Motor, bus and power cables, plugs and clips for 31 joints: about $13 a joint. An allowance.' },
    { item: 'Heat-set inserts and extra fasteners', usd: 150, basis: 'The screws on the parts list are priced (in Known); this covers inserts for the printed parts and screws bought as spares.' },
    { item: '3D-printing material', usd: 100, basis: 'About 1 kg of printed parts (spec mass estimate), so about 3 kg of filament with failed prints, at about $25–35 a kilogram.' },
    { item: 'Tools', usd: 500, basis: 'Crimpers, hex and torque drivers, soldering iron and a meter, if you do not have them. An allowance.' },
    { item: 'Spares and breakages', usd: 1_000, basis: 'About 6% of the known parts, for a part broken in assembly or in the first falls. An allowance.' },
  ],
}

/** The rough budget split into known prices, rough rows and the contingency that makes it add up exactly. */
export function budgetSplit(robotId: string) {
  const b = budgetFor(robotId), c = costFor(robotId), rows = ROUGH_ROWS[robotId]
  if (!b || !c || !rows) return null
  const known = c.total
  const rough = rows.reduce((s, r) => s + r.usd, 0)
  return { budget: b.usd, known, rows, rough, contingency: Math.round((b.usd - known - rough) * 100) / 100, cost: c }
}

/** The assumptions behind a rough budget, as plain sentences (shown on Describe and behind its `*`). */
export function budgetAssumptions(robotId: string): string[] {
  const split = budgetSplit(robotId)
  if (!split) return []
  return [
    'For one hobbyist build, not the price of a product. Not a quote.',
    `Known parts priced so far: ${money(split.known)}, read on each shop’s page on ${split.cost.asOf}.`,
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
