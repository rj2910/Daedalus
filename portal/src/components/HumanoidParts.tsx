import { ExternalLink, TriangleAlert } from 'lucide-react'
import { GlowPill, Panel, PanelTitle } from '@/components/kit'
import { CostNote } from '@/components/CostNote'
import { GROUPS, KNOWN_TOTAL, NOT_CHOSEN, SEEN, basket, groupTotal, money, type Link, type Part, type Price } from '@/data/humanoidParts'

/** Its prices, totals and disclaimer come from data/costs.ts under this id. */
const ROBOT = 'humanoid_streamlined'

const Links = ({ links, of }: { links: Link[]; of: string }) => (
  <span className="flex flex-wrap gap-x-4 gap-y-1">
    {links.map(l => (
      <a key={l.url} href={l.url} target="_blank" rel="noreferrer noopener" aria-label={`${l.label}: ${of} (opens in a new tab)`} className="inline-flex items-center gap-1 py-1 text-teal hover:underline">
        {l.label}<ExternalLink className="size-3" />
      </a>
    ))}
  </span>
)

const how = (p: Price, qty: number) => {
  const b = basket(qty, p)
  if (!b) return ''
  const packs = b.packs > 0 && p.pack ? `${b.packs} ${b.packs === 1 ? 'pack' : 'packs'} of ${p.pack.n} at ${money(p.pack.price)}` : ''
  const singles = b.singles > 0 && p.each !== undefined ? `${packs ? `${b.singles} at ` : ''}${money(p.each)} each` : ''
  return [packs, singles].filter(Boolean).join(' and ')
}

function Row({ p }: { p: Part }) {
  const sum = basket(p.qty, p.price)?.sum ?? null
  return (
    <li className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-1 py-3.5 text-sm md:grid-cols-[1.35fr_1.25fr_3rem_9.5rem_7.5rem] md:items-start">
      <div className="min-w-0">
        <p className="font-medium">{p.name}</p>
        {p.where && <p className="text-xs text-muted-foreground">{p.where}</p>}
      </div>
      <div className="col-start-1 min-w-0 md:col-start-auto">
        <p className="text-muted-foreground md:text-foreground">{[p.maker, p.model].filter(Boolean).join(' ')}</p>
        <div className="text-xs"><Links links={p.links} of={p.name} /></div>
        {p.note && <p className="text-xs text-muted-foreground">{p.note}</p>}
      </div>
      <span className="col-start-2 row-start-1 text-right font-mono md:col-start-auto md:row-start-auto">×{p.qty}</span>
      <span className="col-start-1 text-xs text-muted-foreground md:col-start-auto md:pt-0.5 md:text-right">{p.price ? how(p.price, p.qty) : ''}</span>
      <span className="col-start-2 whitespace-nowrap text-right font-mono md:col-start-auto">{sum === null ? <span className="font-sans text-xs text-warn">Ask for a quote</span> : <>{money(sum)}<CostNote robot={ROBOT} /></>}</span>
    </li>
  )
}

export default function HumanoidParts() {
  return (
    <section aria-label="Parts to buy" className="space-y-6">
      <div>
        <h2 className="font-display text-2xl font-semibold">Parts to buy</h2>
        <p className="mt-2 max-w-3xl text-sm text-muted-foreground">
          Prices are in US dollars, read on each shop’s own page on {SEEN}. They can change any day. Shipping, tax and import duty come on top. The shops are examples: another shop is fine if the model is the same.
        </p>
      </div>

      <Panel className="p-6">
        <div className="flex flex-col gap-5 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="text-sm text-muted-foreground">Known prices so far</p>
            <p><span className="text-gradient font-display text-5xl font-semibold tabular-nums">{money(KNOWN_TOTAL)}</span><CostNote robot={ROBOT} className="text-3xl" /></p>
          </div>
          <div className="max-w-xl space-y-2 text-sm">
            <GlowPill tone="warn">Not the full cost</GlowPill>
            <p>Still missing: all custom-made parts (aluminium, steel pins, carbon, printed), the battery, computer, circuit boards, motion sensor, ball rods, emergency stop, cables and covers.</p>
            <p className="text-muted-foreground">Ask a workshop for a quote on the aluminium parts early. It is the largest open item by number of parts.</p>
          </div>
        </div>
      </Panel>

      {GROUPS.map(g => (
        <Panel key={g.name} className="p-5 sm:p-6">
          <PanelTitle hint={groupTotal(g) > 0 ? <span className="font-mono">{money(groupTotal(g))}<CostNote robot={ROBOT} /></span> : 'No published price'}>{g.name}</PanelTitle>
          {g.intro && <p className="mb-2 max-w-3xl text-sm text-muted-foreground">{g.intro}</p>}
          <ul className="divide-y divide-line">{g.parts.map(p => <Row key={p.name} p={p} />)}</ul>
        </Panel>
      ))}

      <Panel className="p-5 sm:p-6">
        <PanelTitle hint={<TriangleAlert className="size-4" />}>Not chosen yet</PanelTitle>
        <p className="mb-2 max-w-3xl text-sm text-muted-foreground">The design does not name a model for these, so do not buy them yet. The examples only show what such a part costs. They are not tested with this robot and not in the total.</p>
        <ul className="divide-y divide-line">
          {NOT_CHOSEN.map(o => (
            <li key={o.name} className="grid gap-x-6 gap-y-1 py-3.5 text-sm md:grid-cols-[1fr_1.3fr_1.3fr]">
              <p className="font-medium">{o.name}</p>
              <p className="text-muted-foreground">{o.need}</p>
              <div className="text-muted-foreground">
                {o.example && <p>Example: {o.example}, <span className="font-mono text-foreground">{o.price}</span>{o.price && <CostNote robot={ROBOT} example />}</p>}
                {o.links && <div className="text-xs"><Links links={o.links} of={o.example ?? o.name} /></div>}
              </div>
            </li>
          ))}
        </ul>
      </Panel>
    </section>
  )
}
