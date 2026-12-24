// The streamlined humanoid's rough budget, split: the known part prices (live), one rough estimate per item not yet
// evaluated, and the contingency that makes the rows add up to the budget exactly. All figures come from data/costs.ts.
import { Panel } from '@/components/kit'
import { CostNote } from '@/components/CostNote'
import { budgetFor, budgetSplit } from '@/data/costs'
import { money } from '@/data/humanoidParts'

export default function BudgetBreakdown({ robot }: { robot: string }) {
  const split = budgetSplit(robot)
  const b = budgetFor(robot)
  if (!split || !b) return null
  const tag = <span className="ml-2 rounded-full bg-warn/15 px-2 py-0.5 text-[11px] font-medium text-warn ring-1 ring-warn/30">rough estimate</span>
  return (
    <section className="flex flex-col gap-4">
      <div>
        <h2 className="font-display text-2xl font-semibold">{b.label}: <span className="whitespace-nowrap">about {money(b.usd).replace('.00', '')}<CostNote robot={robot} budget /></span></h2>
        <p className="mt-1 max-w-3xl text-sm text-muted-foreground">
          What is priced, and rough estimates for what is not evaluated yet. As items are priced, their real prices replace the
          rough estimates; if the total comes in lower, the budget will be reduced.
        </p>
      </div>
      <Panel className="overflow-x-auto p-0">
        <table className="w-full sm:min-w-[560px] text-sm">
          <thead>
            <tr className="border-b border-line text-left text-xs uppercase tracking-wider text-muted-foreground">
              <th className="px-5 py-3 font-medium">Item</th>
              <th className="hidden px-5 py-3 font-medium sm:table-cell">Basis</th>
              <th className="px-5 py-3 text-right font-medium">US dollars</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            <tr className="bg-teal/[0.05]">
              <td className="px-5 py-3 font-medium">Known: priced parts<p className="mt-1 text-xs font-normal text-muted-foreground sm:hidden">Read on {split.cost.asOf}. <a href="#parts" onClick={e => { e.preventDefault(); document.getElementById('parts')?.scrollIntoView() }} className="text-teal hover:underline">See the parts list</a></p></td>
              <td className="hidden px-5 py-3 text-muted-foreground sm:table-cell">Every part with a shop price, read on {split.cost.asOf}. <a href="#parts" onClick={e => { e.preventDefault(); document.getElementById('parts')?.scrollIntoView() }} className="text-teal hover:underline">See the parts list</a></td>
              <td className="whitespace-nowrap px-5 py-3 text-right font-mono">{money(split.known)}<CostNote robot={robot} /></td>
            </tr>
            {split.priced.length > 0 && <tr><td colSpan={3} className="px-5 pb-1 pt-4 text-xs font-medium uppercase tracking-wider text-muted-foreground">Proposed, with a list price (not chosen yet)</td></tr>}
            {split.priced.map(r => (
              <tr key={r.item}>
                <td className="px-5 py-3 font-medium">{r.item}<p className="mt-1 text-xs font-normal text-muted-foreground sm:hidden">Read on <a href={r.url} target="_blank" rel="noreferrer" className="text-teal hover:underline">{r.shop}</a>, {r.asOf}, quantity 1.</p></td>
                <td className="hidden px-5 py-3 text-muted-foreground sm:table-cell">List price on <a href={r.url} target="_blank" rel="noreferrer" className="text-teal hover:underline">{r.shop}</a>’s page, quantity 1, read on {r.asOf}. Not a quote.</td>
                <td className="whitespace-nowrap px-5 py-3 text-right font-mono">{money(r.usd)}<CostNote robot={robot} example /></td>
              </tr>
            ))}
            <tr><td colSpan={3} className="px-5 pb-1 pt-4 text-xs font-medium uppercase tracking-wider text-muted-foreground">Not yet evaluated: rough estimates</td></tr>
            {split.rows.map(r => (
              <tr key={r.item}>
                <td className="px-5 py-3 font-medium">{r.item}{tag}<p className="mt-1 text-xs font-normal text-muted-foreground sm:hidden">{r.basis}</p></td>
                <td className="hidden px-5 py-3 text-muted-foreground sm:table-cell">{r.basis}</td>
                <td className="whitespace-nowrap px-5 py-3 text-right font-mono">{money(r.usd)}<CostNote robot={robot} budget /></td>
              </tr>
            ))}
            <tr>
              <td className="px-5 py-3 font-medium">Contingency{tag}<p className="mt-1 text-xs font-normal text-muted-foreground sm:hidden">What is left after the rows above.</p></td>
              <td className="hidden px-5 py-3 text-muted-foreground sm:table-cell">What is left of the budget after the rows above, for anything they miss.</td>
              <td className="whitespace-nowrap px-5 py-3 text-right font-mono">{money(split.contingency)}<CostNote robot={robot} budget /></td>
            </tr>
            <tr className="border-t-2 border-line font-semibold">
              <td className="px-5 py-3">Total</td>
              <td className="hidden px-5 py-3 text-muted-foreground sm:table-cell">Known {money(split.known)}{split.pricedSum ? ` + list-priced ${money(split.pricedSum)}` : ''} + rough {money(split.rough)} + contingency {money(split.contingency)}</td>
              <td className="whitespace-nowrap px-5 py-3 text-right font-mono">{money(split.known + split.pricedSum + split.rough + split.contingency)}<CostNote robot={robot} budget /></td>
            </tr>
          </tbody>
        </table>
      </Panel>
    </section>
  )
}
