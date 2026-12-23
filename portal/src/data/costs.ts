// The one place a page gets a robot's cost from. Every cost on the site (Describe, Design, Build) reads this,
// and every cost carries the same `*` disclaimer (components/CostNote.tsx), filled from the entry here.
// The figures themselves stay where their parts lists are: data/project.ts (arm) and data/humanoidParts.ts (streamlined).
import { HARDWARE_TOTAL } from '@/data/project'
import { KNOWN_TOTAL, SEEN, money } from '@/data/humanoidParts'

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
    missing: 'All custom-made parts (aluminium, steel pins, carbon, printed), and every part not chosen yet: battery, computer, circuit boards, motion sensor, rods, emergency stop, cables and covers.',
  },
]

/** A robot's cost, or null when it has no priced parts list yet. */
export const costFor = (robotId?: string | null): RobotCost | null => COSTS.find(c => c.robot === robotId) ?? null

// A robot's budget is not a cost: it is the target in its spec (`requirements.budget_usd`), shown with <CostNote budget />.

/** A cost as text: `$16,880.06`, or `$221` for whole dollars. */
export const usd = (v: number) => (Number.isInteger(v) ? `$${v.toLocaleString('en-US')}` : money(v))

/** What the Design checkpoint says about cost, per robot: that robot's own figure, or a plain note that it has none. */
export function checkpointCost(robotId?: string | null): { text: string; cost: RobotCost | null } {
  const c = costFor(robotId)
  if (!c) return { text: 'This robot has no hardware estimate yet.', cost: null }
  const amount = `${usd(c.total)} ${c.what}`
  return { text: c.complete ? `the ${amount}` : `the ${amount} (not the full cost: custom-made parts and electronics are not priced yet)`, cost: c }
}
