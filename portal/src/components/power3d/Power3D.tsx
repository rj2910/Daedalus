import { Component, Fragment, Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Pause, Play, RotateCcw } from 'lucide-react'
import { cn } from '@/lib/utils'
import { palette } from '@/lib/palette'
import indexJson from '@/data/power3d/index.json'
import findingsJson from '@/data/power3d/findings.json'
import { BusGauge, BusPlot } from './BusPlot'
import { DetailCard, Dot, PartList } from './PartPanel'
import type { ColorBy, Layout } from './Scene'
import { MENU, START_SPEED, STATUSES, STATUS_LABEL, at, duration, fmt, frame, loadColor, relayState, type Finding, type Index, type Scenario } from './data'

const PowerScene = lazy(() => import('./Scene'))
const index = indexJson as unknown as Index
const findings = findingsJson as unknown as Finding[]
const SCEN = import.meta.glob<Scenario>('../../data/power3d/scen_*.json', { import: 'default' })
const loadScen = (id: string) => {
  const key = Object.keys(SCEN).find(k => k.endsWith(`/scen_${id}.json`))
  return key ? SCEN[key]() : Promise.reject(new Error(`no scenario ${id}`))
}

class GlBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  render() {
    return this.state.failed
      ? <div className="grid h-full place-items-center p-6 text-center text-sm text-muted-foreground">The 3D view could not start in this browser (WebGL). The plot, the part list and the checks below still work.</div>
      : this.props.children
  }
}

function usePrefersReducedMotion() {
  const q = '(prefers-reduced-motion: reduce)'
  const [r, setR] = useState(() => typeof window !== 'undefined' && window.matchMedia(q).matches)
  useEffect(() => {
    const m = window.matchMedia(q)
    const on = () => setR(m.matches)
    m.addEventListener('change', on)
    return () => m.removeEventListener('change', on)
  }, [])
  return r
}

export default function Power3D() {
  const reduced = usePrefersReducedMotion()
  const [family, setFamily] = useState('walk')
  const [variant, setVariant] = useState('walk_s3a_1.0')
  const [scen, setScen] = useState<Scenario | null>(null)
  const [playing, setPlaying] = useState(!reduced)
  const [speed, setSpeed] = useState(1)
  const [t, setT] = useState(0)
  const clock = useRef({ t: 0 })
  const [colorBy, setColorBy] = useState<ColorBy>('load')
  const [markers, setMarkers] = useState(true)
  const [selected, setSelected] = useState<string | null>(null)
  const [layout, setLayout] = useState<Layout | null>(null)
  const [active, setActive] = useState(true)
  const box = useRef<HTMLDivElement>(null)

  const byPart = useMemo(() => {
    const m = new Map<string, Finding[]>()
    for (const f of findings) m.set(f.part, [...(m.get(f.part) ?? []), f])
    return m
  }, [])

  // Load the chosen scenario's time series (each is its own small chunk).
  useEffect(() => {
    let live = true
    loadScen(variant).then(s => {
      if (!live) return
      setScen(s)
      clock.current.t = 0
      setT(0)
      setSpeed(START_SPEED[s.id] ?? 1)
    })
    return () => { live = false }
  }, [variant])
  useEffect(() => { if (reduced) setPlaying(false) }, [reduced])

  // Render only while the section is on screen.
  useEffect(() => {
    const el = box.current
    if (!el) return
    const io = new IntersectionObserver(([e]) => setActive(e.isIntersecting), { rootMargin: '100px' })
    io.observe(el)
    return () => io.disconnect()
  }, [])

  // Playback clock: advances while playing; the UI reads it about 15 times a second, the 3D scene every frame.
  useEffect(() => {
    if (!scen || !active) return
    let raf = 0, prev = performance.now(), lastUi = 0
    const d = duration(scen)
    const tick = (now: number) => {
      const dt = Math.min(0.1, (now - prev) / 1000)
      prev = now
      if (playing) {
        let nt = clock.current.t + dt * speed
        if (nt >= d) {
          if (scen.kind === 'stop') { nt = d; setPlaying(false) } else nt %= d
        }
        clock.current.t = nt
        if (now - lastUi > 66) { setT(nt); lastUi = now }
      }
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [scen, playing, speed, active])

  const seek = useCallback((nt: number) => { clock.current.t = nt; setT(nt) }, [])
  const onLayout = useCallback((l: Layout) => setLayout(l), [])
  const pick = (fam: string) => {
    const f = MENU.find(m => m.id === fam)!
    setFamily(fam)
    setVariant(f.variants[0].id)
    setPlaying(!reduced)
  }

  const d = scen ? duration(scen) : 0
  const kp = scen ? frame(t, scen.pack_dt ?? 0.01) : 0
  const km = frame(t, 0.02)
  const stoppedAfter = !!scen && scen.kind === 'stop' && relayState(scen, t) === 'open'
  const fam = MENU.find(m => m.id === family)!
  const c = index.counts

  // The few hardest-working motors now, for the summary under the 3D view.
  const busiest = scen && !stoppedAfter ? Object.entries(scen.motors)
    .map(([m, s]) => ({ m, i: at(s.i, km), r: index.motors[m].rated_a }))
    .filter(x => x.i !== null).sort((a, b) => (b.i! / b.r) - (a.i! / a.r)).slice(0, 3) : []

  return (
    <div ref={box} className="flex flex-col gap-5">
      {/* Scenario picker */}
      <div className="flex flex-col gap-3">
        <div role="group" aria-label="Scenario" className="flex flex-wrap gap-2">
          {MENU.map(m => (
            <button key={m.id} type="button" aria-pressed={family === m.id} onClick={() => pick(m.id)}
              className={cn('rounded-full border px-3.5 py-1.5 text-sm transition', family === m.id ? 'border-teal bg-teal/15 text-teal' : 'border-line text-muted-foreground hover:text-foreground')}>{m.label}</button>
          ))}
        </div>
        {fam.variants.length > 1 && (
          <div role="group" aria-label={`${fam.label}: case`} className="flex flex-wrap gap-2">
            {fam.variants.map(v => (
              <button key={v.id} type="button" aria-pressed={variant === v.id} onClick={() => { setVariant(v.id); setPlaying(!reduced) }}
                className={cn('rounded-lg border px-3 py-1 text-xs transition', variant === v.id ? 'border-teal/70 bg-teal/10 text-teal' : 'border-line text-muted-foreground hover:text-foreground')}>{v.label}</button>
            ))}
          </div>
        )}
      </div>

      <div className="grid gap-5 lg:grid-cols-[1.35fr_1fr] [&>*]:min-w-0">
        {/* 3D view */}
        <div className="flex flex-col gap-3">
          <div className="relative h-[420px] overflow-hidden rounded-xl border border-line bg-ink sm:h-[520px] lg:h-[600px]"
            role="img" aria-label={`3D view of the streamlined humanoid with the power paths${scen ? `, scenario: ${scen.label}` : ''}. Drag to turn it. Tap a motor or a dot for its details; the part list below gives the same.`}>
            <GlBoundary>
              <Suspense fallback={<div className="grid h-full place-items-center text-sm text-muted-foreground">Loading the 3D model…</div>}>
                <PowerScene scen={scen} index={index} findingsByPart={byPart} clock={clock} colorBy={colorBy} reduced={reduced} selected={selected}
                  onSelect={setSelected} showMarkers={markers} active={active} onLayout={onLayout} />
              </Suspense>
            </GlBoundary>
            <span className="pointer-events-none absolute left-3 top-3 rounded-full border border-warn/40 bg-black/60 px-2.5 py-1 font-display text-[10.5px] font-semibold uppercase tracking-[0.14em] text-warn">Simulation, not measured</span>
            {reduced && <span className="pointer-events-none absolute bottom-3 left-3 rounded-full bg-black/60 px-2.5 py-1 text-[11px] text-muted-foreground">Reduced motion: still arrows</span>}
          </div>
          {/* Playback */}
          <div className="flex flex-wrap items-center gap-3">
            <button type="button" onClick={() => { if (!playing && scen && clock.current.t >= d - 1e-6) seek(0); setPlaying(p => !p) }} disabled={!scen}
              className="inline-flex items-center gap-1.5 rounded-full border border-teal bg-teal/15 px-3.5 py-1.5 text-sm text-teal disabled:opacity-50" aria-label={playing ? 'Pause' : 'Play'}>
              {playing ? <Pause className="size-4" /> : <Play className="size-4" />}{playing ? 'Pause' : 'Play'}
            </button>
            <button type="button" onClick={() => seek(0)} className="inline-flex items-center gap-1 rounded-full border border-line px-3 py-1.5 text-sm text-muted-foreground hover:text-foreground"><RotateCcw className="size-3.5" />Start</button>
            <label className="flex min-w-[180px] flex-1 items-center gap-2 text-xs text-muted-foreground">
              <span className="sr-only">Time in the scenario</span>
              <input type="range" min={0} max={d || 1} step={scen?.pack_dt ?? 0.01} value={Math.min(t, d)} onChange={e => seek(Number(e.target.value))} disabled={!scen}
                aria-valuetext={`${t.toFixed(2)} of ${d.toFixed(2)} seconds`} className="w-full accent-[var(--color-teal)]" />
              <span className="w-24 shrink-0 text-right font-mono tabular-nums" data-p3d="time">{t.toFixed(2)} / {d.toFixed(2)} s</span>
            </label>
            <label className="flex items-center gap-1.5 text-xs text-muted-foreground">Speed
              <select value={speed} onChange={e => setSpeed(Number(e.target.value))} className="rounded-md border border-line bg-panel px-1.5 py-1 text-foreground">
                {[1, 0.25, 0.1, 0.02].map(s => <option key={s} value={s}>{s}×</option>)}
              </select>
            </label>
          </div>
          {scen && scen.events.length > 0 && (
            <div className="flex flex-wrap gap-2" aria-label="Events">
              {scen.events.map(e => (
                <button key={e.label} type="button" onClick={() => { const dt = scen.pack_dt ?? 0.01; setPlaying(false); seek(Math.min(d, Math.ceil(e.t / dt - 1e-9) * dt + 1e-6)) }} title={e.detail}
                  className="rounded-lg border border-warn/40 bg-warn/5 px-2.5 py-1 text-xs text-warn hover:bg-warn/10">{e.label} · {e.t.toFixed(3)} s</button>
              ))}
            </div>
          )}
          {/* View options and legend */}
          <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-muted-foreground">
            <label className="flex items-center gap-1.5">Colour motors by
              <select value={colorBy} onChange={e => setColorBy(e.target.value as ColorBy)} className="rounded-md border border-line bg-panel px-1.5 py-1 text-foreground">
                <option value="load">load (current ÷ rated)</option>
                <option value="room">torque margin</option>
                <option value="status">check status</option>
              </select>
            </label>
            <label className="flex items-center gap-1.5"><input type="checkbox" checked={markers} onChange={e => setMarkers(e.target.checked)} className="accent-[var(--color-teal)]" />Check markers</label>
          </div>
          <Legend colorBy={colorBy} reduced={reduced} />
        </div>

        {/* Readouts */}
        <div className="flex flex-col gap-4">
          {scen ? (
            <>
              <div>
                <p className="font-display text-sm font-semibold">{scen.label}</p>
                <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{scen.note}</p>
                <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground/80">Source: {scen.source}. Pack: {scen.case.about}.</p>
              </div>
              <BusGauge scen={scen} index={index} kp={kp} stoppedAfter={stoppedAfter} />
              <BusPlot scen={scen} index={index} t={t} />
              <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
                <dt className="text-muted-foreground">Pack current (10 ms high)</dt>
                <dd className="text-right font-mono tabular-nums" data-p3d="pack-i">{stoppedAfter ? '0 A (relay open)' : fmt(at(scen.pack.i_max, kp), 1, 'A')}</dd>
                <dt className="text-muted-foreground">Brake resistor</dt>
                <dd className="text-right font-mono tabular-nums" data-p3d="brake-i">{stoppedAfter ? fmt(scen.after?.brake_a, 1, 'A') : fmt(at(scen.pack.brake_a, kp), 1, 'A')}</dd>
                <dt className="text-muted-foreground">12 V servo line</dt>
                <dd className="text-right font-mono tabular-nums" data-p3d="i12">{stoppedAfter ? '0 A (motor side off)' : fmt(at(scen.pack.i12, kp), 2, 'A')}</dd>
                <dt className="text-muted-foreground">Motor relay</dt>
                <dd className="text-right font-mono" data-p3d="relay">{relayState(scen, t)}</dd>
              </dl>
              {stoppedAfter && scen.after?.note && <p className="rounded-lg border border-warn/30 bg-warn/5 p-3 text-xs text-warn">{scen.after.note}</p>}
              {scen.kind === 'switch_on' && scen.after && (
                <p className="text-xs text-muted-foreground">Main relay inrush when it closes: {fmt(scen.after.inrush_a, 1, 'A')}; pre-charge current at the start {fmt(scen.after.i_start_a, 2, 'A')}; {fmt(scen.after.energy_j, 2, 'J')} into the bus; tau {fmt(scen.after.tau_ms, 0, 'ms')}.</p>
              )}
              {busiest.length > 0 && (
                <p className="text-xs text-muted-foreground">Working hardest now: {busiest.map(b => (
                  <button key={b.m} type="button" onClick={() => setSelected(`motor:${b.m}`)} className="mr-2 text-teal hover:underline">{b.m.replace(/_/g, ' ')} {b.i!.toFixed(1)} A ({((b.i! / b.r) * 100).toFixed(0)} % of rated)</button>
                ))}</p>
              )}
            </>
          ) : <p className="text-sm text-muted-foreground">Loading the scenario…</p>}
          {selected && <DetailCard k={selected} index={index} scen={scen} byPart={byPart} t={t} onClose={() => setSelected(null)} layout={layout} />}
          {!selected && <p className="text-xs text-muted-foreground">Tap a motor or a coloured dot in the 3D view, or pick a part from the list below, for its current, speed, torque margin and its checks.</p>}
        </div>
      </div>

      <div className="flex flex-col gap-3">
        <p className="text-sm" data-p3d="counts">
          <span className="text-muted-foreground">Checks in the electrical model (findings.json): </span>
          {STATUSES.map((s, i) => <Fragment key={s}><span className="whitespace-nowrap"><Dot status={s} className="mr-1 align-middle" /><span className="font-mono tabular-nums">{c[s]}</span> {STATUS_LABEL[s].toLowerCase()}{i < 3 ? ' ·' : ''}</span>{i < 3 ? ' ' : ''}</Fragment>)}
        </p>
        <PartList index={index} byPart={byPart} selected={selected} onSelect={setSelected} layout={layout} />
        <p className="text-[11px] leading-relaxed text-muted-foreground">
          Every number here is the electrical model’s ({index.generated_by}); nothing was measured. Routes follow the joints each cable crosses in the CAD, drawn between part centres; paths with no CAD route (battery to board, converters, brake resistor) are approximate. {index.b3_note}
          {layout && layout.approximate.length > 0 && ` Approximate routes: ${layout.approximate.length}.`}
        </p>
      </div>
    </div>
  )
}

function Legend({ colorBy, reduced }: { colorBy: ColorBy; reduced: boolean }) {
  const sw = (bg: string) => <span aria-hidden className="inline-block h-2.5 w-5 rounded-sm align-middle" style={{ background: bg }} />
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1.5 text-[11px] text-muted-foreground" aria-label="Legend">
      <li>{sw(palette.tealPale)} battery to power board</li>
      <li>{sw(palette.teal)} 48 V feeds; thicker: the two leg-board supply pairs</li>
      <li>{sw(palette.warn)} 12 V servo line; amber {reduced ? 'arrows' : 'pulses'}: power going back (regen)</li>
      <li>{sw(palette.bad)} brake resistor</li>
      <li>{sw('#5c6b73')} not in the time series</li>
      <li>{reduced ? 'Arrow size' : 'Pulse speed and size'}: simulated current</li>
      {colorBy === 'load' && <li>Motors: {sw(`linear-gradient(90deg, ${loadColor(0)}, ${loadColor(0.5)}, ${loadColor(1)}, ${loadColor(2)})`)} 0 → rated → 2× rated</li>}
      {colorBy === 'room' && <li>Motors: torque margin {sw(palette.bad)} under 1.2 {sw(palette.warn)} under 2 {sw(palette.done)} 2 or more</li>}
      <li>Dots: worst check on the part {STATUSES.map(s => <span key={s} className="ml-1.5 whitespace-nowrap"><Dot status={s} className="mr-0.5 align-middle" />{STATUS_LABEL[s].toLowerCase()}</span>)}</li>
    </ul>
  )
}

