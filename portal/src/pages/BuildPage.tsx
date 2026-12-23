import { useState, type ReactNode } from 'react'
import BudgetBreakdown from '@/components/BudgetBreakdown'
import { useSearchParams } from 'react-router-dom'
import { motion } from 'motion/react'
import { Box, Download, Lock } from 'lucide-react'
import { Checkbox } from '@/components/ui/checkbox'
import { Button } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableFooter, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { cn } from '@/lib/utils'
import { HARDWARE, PRINT_PARTS, WIRING_STEPS } from '@/data/project'
import { useProject } from '@/data/ProjectContext'
import { Checkpoint, GlowPill, PageHeader, Panel, PanelTitle, Stat, VrLink } from '@/components/kit'
import { Page, Stagger } from '@/components/motion'
import AssemblyGuide from '@/components/AssemblyGuide'
import HumanoidParts from '@/components/HumanoidParts'
import HumanoidWiring from '@/components/HumanoidWiring'
import PowerSection from '@/components/power3d/PowerSection'
import { CostNote } from '@/components/CostNote'
import { DEFAULT_ROBOT, entryFor } from '@/data/robotEntries'
import { costFor, usd } from '@/data/costs'

const SECTIONS = [{ id: 'steps', label: 'Steps and screws' }, { id: 'parts', label: 'Parts to buy' }, { id: 'budget', label: 'Rough budget' }, { id: 'wiring', label: 'Connection plan' }, { id: 'power', label: 'Power in 3D' }]
const KITS = [{ id: 'humanoid', label: 'Streamlined humanoid' }, { id: 'arm', label: 'Tabletop arm' }]

export default function BuildPage() {
  const [params, setParams] = useSearchParams()
  const { robot } = useProject()
  // ?kit= wins; otherwise the robot picked on Design. Only these two robots have a build kit so far.
  const kit = params.get('kit') ? (params.get('kit') === 'arm' ? 'arm' : 'humanoid') : robot === 'arm' ? 'arm' : 'humanoid'
  const noKit = !params.get('kit') && robot !== 'arm' && robot !== DEFAULT_ROBOT
  const tabs = (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div role="group" aria-label="Robot to build" className="flex flex-wrap gap-2">
        {KITS.map(k => (
          <button key={k.id} type="button" aria-pressed={kit === k.id} onClick={() => setParams({ kit: k.id }, { replace: true })}
            className={cn('rounded-full border px-4 py-2 text-sm transition', kit === k.id ? 'border-teal bg-teal/15 text-teal' : 'border-line text-muted-foreground hover:text-foreground')}>{k.label}</button>
        ))}
      </div>
      <VrLink kit={kit} />
      {noKit && <p className="basis-full text-sm text-warn">The {entryFor(robot).label} has no build kit yet, so this shows the streamlined humanoid’s.</p>}
    </div>
  )
  if (kit === 'arm') return <ArmKit tabs={tabs} />
  return (
    <Page>
      <PageHeader eyebrow="03 · Build" title="Put the robot together, step by step"
        subtitle="A captioned video, a picture for every step, the exact screws, what to buy with links and prices, and how the parts connect." />
      {tabs}
      <nav aria-label="On this page" className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
        {SECTIONS.map(s => <button key={s.id} type="button" onClick={() => document.getElementById(s.id)?.scrollIntoView({ behavior: 'smooth' })} className="py-2 text-teal hover:underline">{s.label}</button>)}
      </nav>
      <div id="steps" className="flex scroll-mt-24 flex-col gap-8"><AssemblyGuide /></div>
      <div id="parts" className="scroll-mt-24 pt-6"><HumanoidParts /></div>
      <div id="budget" className="scroll-mt-24 pt-6"><BudgetBreakdown robot="humanoid_streamlined" /></div>
      <div id="wiring" className="scroll-mt-24 pt-6"><HumanoidWiring /></div>
      <div id="power" className="scroll-mt-24 pt-6"><PowerSection /></div>
    </Page>
  )
}

function ArmKit({ tabs }: { tabs: ReactNode }) {
  const { groupStatus } = useProject()
  const [done, setDone] = useState<boolean[]>(WIRING_STEPS.map(() => false))
  const grams = PRINT_PARTS.reduce((s, p) => s + p.grams * p.qty, 0)
  const hours = PRINT_PARTS.reduce((s, p) => s + p.hours * p.qty, 0)
  const locked = groupStatus('build') === 'pending'
  const count = done.filter(Boolean).length

  return (
    <Page>
      <PageHeader eyebrow="03 · Build" title="Everything you need to make it"
        subtitle="Print-ready files, a parts list with prices, and wiring steps in the order you do them."
        right={locked ? <GlowPill tone="warn">Unlocks after design approval</GlowPill> : <GlowPill>Ready to build</GlowPill>} />
      {tabs}

      <Stagger className="grid grid-cols-2 gap-6 md:grid-cols-4" delay={0.1}>
        <Stat value={PRINT_PARTS.reduce((s, p) => s + p.qty, 0)} label="Printed parts" />
        <Stat value={grams} unit="g" label="PLA filament" />
        <Stat value={hours} decimals={1} unit="h" label="Total print time" />
        <Stat value={costFor('arm')!.total} prefix="$" label="Parts to buy (illustrative estimate)" note={<CostNote robot="arm" />} />
      </Stagger>

      <div className={cn('grid gap-6 lg:grid-cols-[1.25fr_1fr] [&>*]:min-w-0', locked && 'opacity-60')}>
        <Panel className="p-6">
          <PanelTitle hint={<a href={`${import.meta.env.BASE_URL}models/arm.glb`} download className="inline-flex items-center gap-1.5 text-teal hover:underline"><Box className="size-3.5" />arm.glb</a>}>Print kit</PanelTitle>
          <Table>
            <TableHeader>
              <TableRow className="border-line hover:bg-transparent">
                {['Part', 'File', 'Qty', 'PLA (g)', 'Time (h)'].map((h, i) => <TableHead key={h} className={cn('font-display text-[11px] uppercase tracking-[0.12em]', i > 1 && 'text-right')}>{h}</TableHead>)}
              </TableRow>
            </TableHeader>
            <TableBody>
              {PRINT_PARTS.map(p => (
                <TableRow key={p.part} className="border-line">
                  <TableCell className="font-medium">{p.label}</TableCell>
                  <TableCell className="font-mono text-xs text-muted-foreground">{p.part.replace('_left', '')}.3mf</TableCell>
                  <TableCell className="text-right font-mono">{p.qty}</TableCell>
                  <TableCell className="text-right font-mono">{p.grams * p.qty}</TableCell>
                  <TableCell className="text-right font-mono">{(p.hours * p.qty).toFixed(1)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
            <TableFooter className="bg-transparent">
              <TableRow className="border-line hover:bg-transparent">
                <TableCell colSpan={3} className="font-display font-semibold">Total</TableCell>
                <TableCell className="text-right font-mono font-semibold">{grams}</TableCell>
                <TableCell className="text-right font-mono font-semibold">{hours.toFixed(1)}</TableCell>
              </TableRow>
            </TableFooter>
          </Table>
          <Button variant="outline" disabled className="mt-5 rounded-xl border-line">
            {locked ? <Lock className="size-4" /> : <Download className="size-4" />} Download 3MF kit
          </Button>
        </Panel>

        <div className="flex flex-col gap-6">
          <Panel className="p-6">
            <PanelTitle hint={<>Illustrative, USD<CostNote robot="arm" /></>}>Parts to buy</PanelTitle>
            <ul className="divide-y divide-line text-sm">
              {HARDWARE.map(h => (
                <li key={h.item} className="flex items-center gap-3 py-2.5">
                  <span className="flex-1">{h.item}</span>
                  <span className="font-mono text-xs text-muted-foreground">×{h.qty}</span>
                  <span className="w-20 whitespace-nowrap text-right font-mono">{usd(h.qty * h.unitUsd)}<CostNote robot="arm" /></span>
                </li>
              ))}
            </ul>
            <div className="mt-3 flex items-baseline justify-between border-t border-teal/30 pt-3">
              <span className="font-display font-semibold">Total</span>
              <span><span className="text-gradient font-display text-3xl font-semibold">{usd(costFor('arm')!.total)}</span><CostNote robot="arm" /></span>
            </div>
          </Panel>

          <Panel className="p-6">
            <PanelTitle hint={`${count} / ${WIRING_STEPS.length} done`}>Wiring</PanelTitle>
            <div className="mb-4 h-1 overflow-hidden rounded-full bg-white/10">
              <motion.div className="h-full bg-gradient-to-r from-teal-deep to-teal-pale" animate={{ width: `${(count / WIRING_STEPS.length) * 100}%` }} />
            </div>
            <ol className="space-y-1">
              {WIRING_STEPS.map((s, i) => (
                <li key={i}>
                  <label className={cn('flex cursor-pointer items-start gap-3 rounded-xl px-2 py-2 text-sm transition hover:bg-white/[0.04]', locked && 'pointer-events-none')}>
                    <Checkbox checked={done[i]} disabled={locked} onCheckedChange={v => setDone(d => d.map((x, j) => (j === i ? v === true : x)))} className="mt-0.5" />
                    <span className={cn(done[i] && 'text-muted-foreground line-through')}>{s}</span>
                  </label>
                </li>
              ))}
            </ol>
          </Panel>
        </div>
      </div>

      <Checkpoint group="build" detail="Print, assemble and wire the arm, then run the calibration on the Train page." />
    </Page>
  )
}
