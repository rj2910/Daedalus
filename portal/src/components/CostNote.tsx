// The `*` after every cost on the site. Click or tap it (or focus it and press Enter) to read the disclaimer.
// One component, used everywhere a cost appears; the robot's entry in data/costs.ts fills in the date and source.
import { Popover } from 'radix-ui'
import { cn } from '@/lib/utils'
import { costFor, type RobotCost } from '@/data/costs'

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

export function CostNote({ robot, cost, budget, example, className }: CostNoteProps) {
  const c = cost ?? costFor(robot)
  const lines: string[] = []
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

  return (
    <Popover.Root>
      <Popover.Trigger asChild>
        <button type="button" aria-label="About this cost (disclaimer)"
          className={cn('ml-0.5 inline-grid min-h-6 min-w-6 cursor-help place-items-center rounded-full align-super font-sans text-[0.7em] font-semibold leading-none text-teal outline-none hover:bg-teal/15 focus-visible:ring-2 focus-visible:ring-teal', className)}>
          *
        </button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content side="top" align="center" sideOffset={6} collisionPadding={12}
          className="z-50 w-[min(22rem,calc(100vw-24px))] rounded-xl border border-line bg-popover p-4 text-left text-xs leading-relaxed text-popover-foreground shadow-xl">
          <p className="mb-2 font-display text-[11px] font-semibold uppercase tracking-[0.14em] text-teal">About this cost</p>
          <ul className="list-disc space-y-1.5 pl-4">{lines.map(l => <li key={l}>{l}</li>)}</ul>
          <Popover.Arrow className="fill-[var(--color-line)]" />
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  )
}
