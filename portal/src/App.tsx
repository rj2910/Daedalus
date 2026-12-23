import { lazy, Suspense, useEffect, useLayoutEffect, useRef, type ReactNode } from 'react'
import { AnimatePresence, MotionConfig, motion } from 'motion/react'
import { Bot } from 'lucide-react'
import { NavLink, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { cn } from '@/lib/utils'
import { GROUPS, STAGES } from '@/data/project'
import { useProject } from '@/data/ProjectContext'
import { GlowPill, GROUP_ICONS } from '@/components/kit'
import { DEFAULT_ROBOT, entryFor } from '@/data/robotEntries'
import { SiteAssistant } from '@/assistant/SiteAssistant'

// Each page is its own chunk; the Design page's 3D stage is split further (see DesignPage).
const DescribePage = lazy(() => import('@/pages/DescribePage'))
const DesignPage = lazy(() => import('@/pages/DesignPage'))
const BuildPage = lazy(() => import('@/pages/BuildPage'))
const TrainPage = lazy(() => import('@/pages/TrainPage'))
const page = (el: ReactNode) => <Suspense fallback={null}>{el}</Suspense>

const dotClass = { done: 'bg-done', active: 'bg-teal shadow-[0_0_8px_var(--color-teal)]', pending: 'bg-white/15' } as const

function StepNav() {
  const { groupStatus, stageStatus, robot } = useProject()
  const { pathname } = useLocation()
  // Every page follows the robot picked on Design; the default robot needs no parameter.
  const query = robot === DEFAULT_ROBOT ? '' : `?robot=${encodeURIComponent(robot)}`
  return (
    <nav aria-label="Pipeline steps" className="flex items-center gap-1 rounded-xl bg-white/[0.03] p-1">
      {GROUPS.map((g, i) => {
        const Icon = GROUP_ICONS[g.id]
        const active = pathname.startsWith(g.path)
        const st = groupStatus(g.id)
        return (
          <NavLink key={g.id} to={g.path + (g.id === 'build' ? '' : query)} aria-label={`Step ${i + 1}: ${g.name}`} className="relative rounded-lg px-2.5 py-2 outline-none focus-visible:ring-2 focus-visible:ring-teal sm:px-3.5">
            {active && (
              <motion.span layoutId="step-pill" className="absolute inset-0 rounded-lg border border-teal/40 bg-teal/[0.12]" transition={{ type: 'spring', stiffness: 420, damping: 34 }} />
            )}
            <span className="relative flex items-center gap-2.5">
              <Icon className={cn('size-4', st === 'done' ? 'text-done' : st === 'active' ? 'text-teal' : 'text-muted-foreground')} />
              {/* On a phone only the open step shows its name, so the four steps fit in 375 px. */}
              <span className={cn('font-display text-sm', active ? 'text-foreground' : 'hidden text-muted-foreground sm:inline')}>
                <span className="mr-1.5 font-mono text-[11px] opacity-60">0{i + 1}</span>{g.name}
              </span>
              <span className="ml-0.5 hidden gap-1 sm:flex">
                {STAGES.filter(s => s.group === g.id).map(s => (
                  <Tooltip key={s.id}>
                    <TooltipTrigger asChild><span role="img" aria-label={`${s.name}: ${stageStatus(s.id)}`} className={cn('size-1.5 rounded-full', dotClass[stageStatus(s.id)])} /></TooltipTrigger>
                    <TooltipContent>{s.name}</TooltipContent>
                  </Tooltip>
                ))}
              </span>
            </span>
          </NavLink>
        )
      })}
    </nav>
  )
}

function TopBar() {
  const { progress, robot } = useProject()
  // The header's height, for anything that must sit or scroll clear of it (see --header-h in index.css).
  const ref = useRef<HTMLElement>(null)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const set = () => document.documentElement.style.setProperty('--header-h', `${Math.ceil(el.getBoundingClientRect().height)}px`)
    set()
    const ro = new ResizeObserver(set)
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  return (
    // Sticky from the very top, on an opaque band with a short fade below it: the page scrolls under the band, never
    // shows through the bar, and nothing sits in a gap above it. The step nav shares the bar's row only from xl (1280 px),
    // where the row has room for it; below that it has a row of its own.
    <header ref={ref} className="sticky top-0 z-40 bg-background pb-2 pt-3 after:pointer-events-none after:absolute after:inset-x-0 after:top-full after:h-4 after:bg-gradient-to-b after:from-background after:to-transparent">
      <div className="mx-auto w-full max-w-[1440px] px-4 md:px-6">
        <div className="glass flex items-center gap-4 rounded-2xl px-4 py-2.5">
          <div className="flex min-w-0 items-center gap-2.5 pr-2">
            <span className="grid size-9 shrink-0 place-items-center rounded-xl border border-teal/50 bg-teal/10 shadow-[0_0_22px_rgb(63_180_198/0.3)]">
              <Bot className="size-[18px] text-teal" />
            </span>
            <div className="min-w-0 leading-tight">
              <p className="font-display text-[17px] font-semibold tracking-tight">Daedalus</p>
              <p className="truncate text-[11px] text-muted-foreground">{entryFor(robot).label}</p>
            </div>
          </div>
          <div className="mx-auto hidden xl:block"><StepNav /></div>
          <div className="ml-auto flex shrink-0 items-center gap-4 xl:ml-0">
            <GlowPill tone="warn"><span className="whitespace-nowrap">Demo data</span></GlowPill>
            <div className="hidden w-36 md:block">
              <div className="mb-1 flex justify-between text-[11px] text-muted-foreground">
                <span>Pipeline</span><span className="font-mono">{Math.round(progress * 100)}%</span>
              </div>
              <div className="h-1 overflow-hidden rounded-full bg-white/10">
                <motion.div className="h-full rounded-full bg-gradient-to-r from-teal-deep to-teal-pale" animate={{ width: `${progress * 100}%` }} transition={{ type: 'spring', stiffness: 120, damping: 20 }} />
              </div>
            </div>
          </div>
        </div>
        <div className="mt-2 flex justify-center xl:hidden"><div className="glass max-w-full overflow-x-auto rounded-2xl p-1"><StepNav /></div></div>
      </div>
    </header>
  )
}

/** A new page opens at its top (or at its #section), not at the scroll position of the page before it. */
function ScrollToTop() {
  const { pathname, hash } = useLocation()
  useEffect(() => {
    if (!hash) { window.scrollTo(0, 0); return }
    // A #section on another page: wait for it to render, then jump to it.
    let tries = 40, t = 0
    const go = () => {
      const el = document.getElementById(decodeURIComponent(hash.slice(1)))
      if (!el) { if (tries-- > 0) t = window.setTimeout(go, 100); return }
      el.scrollIntoView({ block: 'start' })
      // Pictures above it may still be loading and push it down: look again once they have.
      t = window.setTimeout(() => { if (Math.abs(el.getBoundingClientRect().top - parseFloat(getComputedStyle(el).scrollMarginTop || '0')) > 40) el.scrollIntoView({ block: 'start' }) }, 900)
    }
    go()
    return () => window.clearTimeout(t)
  }, [pathname, hash])
  return null
}

export default function App() {
  const location = useLocation()
  return (
    <MotionConfig reducedMotion="user">
    <div className="min-h-screen pb-16">
      <ScrollToTop />
      <TopBar />
      <main className="mx-auto w-full max-w-[1440px] px-4 pt-10 md:px-6">
        <AnimatePresence mode="wait">
          <Routes location={location} key={location.pathname}>
            <Route path="/" element={<Navigate to="/design" replace />} />
            <Route path="/describe" element={page(<DescribePage />)} />
            <Route path="/design" element={page(<DesignPage />)} />
            <Route path="/build" element={page(<BuildPage />)} />
            <Route path="/train" element={page(<TrainPage />)} />
            {/* Deploying is the last part of "Train & deploy". */}
            <Route path="/deploy" element={<Navigate to="/train" replace />} />
            <Route path="*" element={<Navigate to="/design" replace />} />
          </Routes>
        </AnimatePresence>
      </main>
      <footer className="mx-auto mt-16 max-w-[1440px] px-6 text-xs text-muted-foreground">
        The streamlined humanoid's figures come from its CAD model, the sizing engine and simulation; it is not built yet. The interview and the arm's prices are sample data.
      </footer>
      <SiteAssistant />
    </div>
    </MotionConfig>
  )
}
