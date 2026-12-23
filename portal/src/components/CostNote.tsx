// The `*` after every cost on the site. Click or tap it (or focus it and press Enter) to read the disclaimer.
// One component, used everywhere a cost appears; the robot's entry in data/costs.ts fills in the date and source.
import { Popover } from 'radix-ui'
import { cn } from '@/lib/utils'
import { budgetAssumptions, budgetFor, costFor, PRICE_EXCLUDES, PRICES_CHANGE, usd, type RobotCost } from '@/data/costs'

export interface CostNoteProps {
  /** The robot whose cost this is (an id from data/costs.ts), or its entry. */
  robot?: string | null
  cost?: RobotCost | null
  /** A budget, not a cost. */
  budget?: boolean
  /** An example price for a part not chosen yet, read on its own date. */
  example?: boolean
  className?: string
}

/** What the `*` after a budget says: its assumptions, worked out from the robot's priced parts today. */
function budgetLines(robot: string | null | undefined, c: RobotCost | null): string[] | null {
  const b = budgetFor(robot ?? c?.robot)
  if (!b) return null
  if (!b.illustrative) {
    const lines = budgetAssumptions(b.robot)
    if (lines.length) return lines
  }
  const lines = [b.illustrative ? 'An illustrative figure for the demo, not a quote.' : 'A rough budget, not a quote.', b.source]
  if (c) {
    lines.push(`Priced so far: ${usd(c.total)}, the ${c.what}${c.asOf ? ` read on ${c.asOf}` : ' (illustrative, no shop read)'}.`)
    const gap = Math.round(b.usd - c.total)
    lines.push(gap >= 0 ? `That leaves ${usd(gap)} as a contingency.` : `That is ${usd(-gap)} over the budget.`)
    if (c.missing) lines.push(`${c.complete ? 'Also not counted' : 'Not priced yet'}: ${c.missing}`)
  }
  lines.push('In US dollars (USD). ' + PRICE_EXCLUDES)
  lines.push(PRICES_CHANGE)
  return lines
}

export function CostNote({ robot, cost, budget, example, className }: CostNoteProps) {
  const c = cost ?? costFor(robot)
  const fromBudget = budget ? budgetLines(robot, c) : null
  const lines: string[] = fromBudget ?? []
  if (!fromBudget) {
    lines.push(example ? 'An example price for a part not chosen yet; it is not in the total. Not a quote.' : 'An estimate only, not a quote.')
    if (c?.kind === 'shop') lines.push(`In US dollars (USD), read on each shop’s own page on ${c.asOf}${example ? ' or on the date given in the line' : ''}.`)
    else if (c?.kind === 'illustrative') lines.push('In US dollars (USD). These are illustrative demo figures: no shop price was read, so there is no date.')
    else lines.push('In US dollars (USD).')
    if (c) lines.push(`Source: ${c.source}`)
    if (c?.missing) lines.push(`${c.complete ? 'Also not counted' : 'Not priced yet'}: ${c.missing}`)
    lines.push(PRICE_EXCLUDES)
    lines.push(PRICES_CHANGE + ' Check the shop before you buy.')
  }

  return (
    <Popover.Root>
      <Popover.Trigger asChild>
        <button type="button" aria-label={budget ? 'About this budget (assumptions)' : 'About this cost (disclaimer)'}
          className={cn('ml-0.5 inline-grid min-h-6 min-w-6 cursor-help place-items-center rounded-full align-super font-sans text-[0.7em] font-semibold leading-none text-teal outline-none hover:bg-teal/15 focus-visible:ring-2 focus-visible:ring-teal', className)}>
          *
        </button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content side="top" align="center" sideOffset={6} collisionPadding={12}
          className="z-50 w-[min(22rem,calc(100vw-24px))] rounded-xl border border-line bg-popover p-4 text-left text-xs leading-relaxed text-popover-foreground shadow-xl">
          <p className="mb-2 font-display text-[11px] font-semibold uppercase tracking-[0.14em] text-teal">{fromBudget ? 'About this budget' : 'About this cost'}</p>
          <ul className="list-disc space-y-1.5 pl-4">{lines.map(l => <li key={l}>{l}</li>)}</ul>
          <Popover.Arrow className="fill-[var(--color-line)]" />
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  )
}
