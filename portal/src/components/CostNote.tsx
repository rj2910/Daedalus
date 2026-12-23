// The `*` after every cost on the site. Click or tap it (or focus it and press Enter) to read the disclaimer.
// One component, used everywhere a cost appears; the robot's entry in data/costs.ts fills in the date and source.
import { Popover } from 'radix-ui'
import { cn } from '@/lib/utils'
import { budgetFor, costFor, usd, type RobotCost } from '@/data/costs'

export interface CostNoteProps {
  /** The robot whose cost this is (an id from data/costs.ts), or its entry. */
  robot?: string | null
  cost?: RobotCost | null
  /** A spec budget: a target, not a cost. */
  budget?: boolean
  /** An example price for a part not chosen yet, read on its own date. */
  example?: boolean
  className?: string
}

/** What the `*` after a budget says: the target's assumptions, worked out from the robot's priced parts today. */
function budgetLines(robot: string | null | undefined, c: RobotCost | null): string[] | null {
  const b = budgetFor(robot ?? c?.robot)
  if (!b) return null
  const lines = [
    b.illustrative
      ? 'An illustrative target for the demo, not a quote.'
      : 'A target for one hobbyist build, not a quote and not the price of a product.',
    b.source,
  ]
  if (c) {
    lines.push(`Priced so far: ${usd(c.total)}, the ${c.what}${c.asOf ? ` read on ${c.asOf}` : ' (illustrative, no shop read)'}.`)
    const gap = b.usd - c.total
    if (!c.complete && c.missing) {
      lines.push(`Not priced yet: ${c.missing}`)
      lines.push(gap > 0
        ? `The other ${usd(Math.round(gap))} of the target is room for those parts and a contingency. Whether it is enough is not known until they are priced.`
        : `The priced parts already exceed the target by ${usd(Math.round(-gap))}.`)
    } else {
      lines.push(gap >= 0 ? `That leaves ${usd(Math.round(gap))} of the target as a contingency.` : `That is ${usd(Math.round(-gap))} over the target.`)
      if (c.missing) lines.push(`Also not counted: ${c.missing}`)
    }
  } else lines.push('No part of this robot is priced yet.')
  lines.push('In US dollars (USD). Shipping, tax, import duty, tools and spares are not included.')
  lines.push('Prices change, often without notice: check each shop before you buy.')
  return lines
}

export function CostNote({ robot, cost, budget, example, className }: CostNoteProps) {
  const c = cost ?? costFor(robot)
  const fromBudget = budget ? budgetLines(robot, c) : null
  const lines: string[] = fromBudget ?? []
  if (!fromBudget) {
    if (budget) lines.push('This is the budget the spec sets for the robot: a target for the design, not a price.')
    lines.push('An estimate only, not a quote.')
    if (c?.kind === 'shop') lines.push(`Prices in US dollars (USD), read on each shop’s own page on ${c.asOf}${example ? ' or on the date given in the line' : ''}.`)
    else if (c?.kind === 'illustrative') lines.push('In US dollars (USD). These are illustrative demo figures: no shop price was read, so there is no date.')
    else lines.push('In US dollars (USD).')
    if (example) lines.push('This part is not chosen yet: the price is for an example model and is not in the total.')
    if (c) lines.push(`Source: ${c.source}`)
    lines.push('Shipping, tax, import duty, tools and spares are not included unless a line says so.')
    if (c && !c.complete && c.missing) lines.push(`Not priced yet: ${c.missing}`)
    else if (c?.missing) lines.push(`Also not counted: ${c.missing}`)
    lines.push('Prices change, often without notice: check the shop before you buy.')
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
