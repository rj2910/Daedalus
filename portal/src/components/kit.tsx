import type { ReactNode } from 'react'
import { motion } from 'motion/react'
import { Check, Glasses, UserCheck } from 'lucide-react'
import {
  Box, Cable, Cpu, Hand, MessageSquareText, PencilRuler, Printer, Rocket, Repeat, Settings2, Video, Wrench, BrainCircuit, Workflow,
  type LucideIcon,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { GROUPS, type GroupId } from '@/data/project'
import { useProject } from '@/data/ProjectContext'
import { CountUp, StaggerItem } from './motion'

export const STAGE_ICONS: Record<string, LucideIcon> = {
  talk: MessageSquareText, video: Video, cad: PencilRuler, actuators: Settings2, sim: Box,
  print: Printer, wiring: Cable, policy: BrainCircuit, sim2real: Repeat, deploy: Rocket,
}
export const GROUP_ICONS: Record<GroupId, LucideIcon> = { understand: Hand, design: Workflow, build: Wrench, train: Cpu }

/** The Daedalus VR app (rj2910/Daedalus-VR): two technicians build the robot in 3D, with narration. */
export const VR_APP = 'https://rj2910.github.io/Daedalus-VR/'
export const vrUrl = (kit: 'humanoid' | 'arm') => (kit === 'arm' ? `${VR_APP}?kit=arm` : VR_APP)

export function VrLink({ kit, className, children = 'Watch the build in VR' }: { kit: 'humanoid' | 'arm'; className?: string; children?: ReactNode }) {
  return (
    <a href={vrUrl(kit)} target="_blank" rel="noopener"
      className={cn('inline-flex items-center gap-2 rounded-full border border-teal bg-teal/15 px-4 py-2 text-sm font-medium text-teal transition hover:bg-teal/25', className)}>
      <Glasses className="size-4" />{children}
    </a>
  )
}

export function Eyebrow({ children, className }: { children: ReactNode; className?: string }) {
  return <p className={cn('font-display text-[11px] font-semibold uppercase tracking-[0.2em] text-teal', className)}>{children}</p>
}

export function PageHeader({ eyebrow, title, subtitle, right }: { eyebrow: string; title: string; subtitle: string; right?: ReactNode }) {
  return (
    <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
      <div className="max-w-4xl">
        <Eyebrow>{eyebrow}</Eyebrow>
        <motion.h1
          initial={{ opacity: 0, y: 16, filter: 'blur(8px)' }}
          animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
          transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1] }}
          className="text-gradient mt-2 pb-1 font-display text-5xl font-bold tracking-tight md:text-6xl"
        >
          {title}
        </motion.h1>
        <p className="mt-3 text-[15px] leading-relaxed text-muted-foreground">{subtitle}</p>
      </div>
      {right}
    </div>
  )
}

/** Big figure + unit + caption under a thin rule. */
export function Stat({ value, decimals, prefix, unit, label, tone, note }: { value: number; decimals?: number; prefix?: string; unit?: string; label: string; tone?: string; note?: ReactNode }) {
  return (
    <StaggerItem className="border-t border-teal/30 pt-3">
      <div className="flex items-baseline gap-1.5">
        <span className={cn('font-display text-4xl font-semibold tabular-nums leading-none md:text-5xl', !tone && 'text-gradient')} style={tone ? { color: tone } : undefined}>
          <CountUp value={value} decimals={decimals} prefix={prefix} />
        </span>
        {unit && <span className="font-display text-lg font-semibold" style={{ color: tone ?? 'var(--color-teal)' }}>{unit}</span>}
        {note && <span className="self-start text-2xl">{note}</span>}
      </div>
      <p className="mt-2 text-xs text-muted-foreground">{label}</p>
    </StaggerItem>
  )
}

/** A small glowing status pill. */
export function GlowPill({ children, tone = 'teal' }: { children: ReactNode; tone?: 'teal' | 'warn' | 'done' }) {
  const c = { teal: 'text-teal bg-teal/10 border-teal/40 shadow-[0_0_18px_rgb(63_180_198/0.25)]', warn: 'text-warn bg-warn/10 border-warn/40 shadow-[0_0_18px_rgb(245_180_84/0.2)]', done: 'text-done bg-done/10 border-done/40' }[tone]
  const dot = { teal: 'bg-teal shadow-[0_0_8px_var(--color-teal)]', warn: 'bg-warn shadow-[0_0_8px_var(--color-warn)]', done: 'bg-done' }[tone]
  return (
    <span className={cn('inline-flex items-center gap-2 rounded-full border px-3 py-1 font-display text-[10.5px] font-semibold uppercase tracking-[0.14em]', c)}>
      <span className={cn('size-1.5 rounded-full', dot)} />
      {children}
    </span>
  )
}

export function Panel({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn('panel rounded-2xl', className)}>{children}</div>
}

export function PanelTitle({ children, hint }: { children: ReactNode; hint?: ReactNode }) {
  return (
    <div className="mb-4 flex items-baseline justify-between gap-3">
      <h3 className="font-display text-base font-semibold tracking-tight">{children}</h3>
      {hint && <span className="text-xs text-muted-foreground">{hint}</span>}
    </div>
  )
}

/** The human checkpoint at the end of a stage group. */
export function Checkpoint({ group, detail }: { group: GroupId; detail: ReactNode }) {
  const { approved, approve, groupStatus } = useProject()
  const g = GROUPS.find(x => x.id === group)!
  const done = approved[group]
  const waiting = groupStatus(group) === 'pending'
  return (
    <motion.div layout className={cn('flex items-center gap-4 rounded-2xl border p-4 pl-5 transition-colors', done ? 'border-done/40 bg-done/[0.04]' : waiting ? 'border-line bg-panel' : 'border-teal/40 bg-teal/[0.05]')}>
      <div className={cn('grid size-10 shrink-0 place-items-center rounded-xl border', done ? 'border-done/40 text-done' : 'border-teal/40 text-teal')}>
        {done ? <Check className="size-5" /> : <UserCheck className="size-5" />}
      </div>
      <div className="min-w-0 flex-1">
        <p className="font-display text-sm font-semibold">Checkpoint · {g.checkpoint}</p>
        <p className="text-sm text-muted-foreground">{done ? 'Approved. The pipeline has moved on.' : waiting ? 'Waiting for the earlier checkpoints.' : detail}</p>
      </div>
      <Button
        disabled={done || waiting}
        onClick={() => approve(group)}
        className={cn('rounded-xl px-5 font-display', !done && !waiting && 'bg-gradient-to-r from-[#06343f] via-teal-deep to-teal text-foreground glow-teal hover:brightness-110')}
        variant={done ? 'outline' : 'default'}
      >
        {done ? 'Approved' : 'Approve'}
      </Button>
    </motion.div>
  )
}
