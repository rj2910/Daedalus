import { X } from 'lucide-react'
import { cn } from '@/lib/utils'
import type { Layout } from './Scene'
import {
  PARTS, STATUSES, STATUS_COLOR, STATUS_LABEL, at, fmt, frame, relayState, torqueRoom, worst,
  type Finding, type Index, type Scenario, type Status,
} from './data'

export function Dot({ status, className }: { status: Status | null; className?: string }) {
  return <span aria-hidden className={cn('inline-block size-2.5 shrink-0 rounded-full', className)} style={{ background: status ? STATUS_COLOR[status] : '#3a454b' }} />
}

export const partLabel = (key: string, index: Index) => {
  if (key.startsWith('motor:')) { const m = key.slice(6); return `${m.replace(/_/g, ' ')} motor (${index.motors[m]?.model.split(' ')[0] ?? ''})` }
  if (key.startsWith('feed:')) return `Feed ${key.slice(5).replace(/_/g, ' ')}`
  if (key.startsWith('supply:')) return `Leg-board supply ${key.slice(7).replace(/^leg_board_/, '').toUpperCase()}`
  return PARTS.find(p => p.key === key)?.label ?? key
}

/** Collapsible list of every part with its checks: the touch- and keyboard-friendly way in (no hover needed). */
export function PartList({ index, byPart, selected, onSelect, layout }: { index: Index; byPart: Map<string, Finding[]>; selected: string | null; onSelect: (k: string) => void; layout: Layout | null }) {
  const groups: { title: string; keys: string[] }[] = [
    { title: 'Battery, boards and converters', keys: PARTS.filter(p => !p.optional || layout?.placed[p.key]?.node).map(p => p.key) },
    { title: 'Motors', keys: Object.keys(index.motors).map(m => `motor:${m}`) },
    { title: 'Fused feeds', keys: [...(index.supplies ?? []).map(s => `supply:${s.name}`), ...index.feeds.map(f => `feed:${f.name}`)] },
  ]
  return (
    <details className="group rounded-xl border border-line bg-white/[0.02]">
      <summary className="cursor-pointer select-none px-4 py-3 text-sm font-medium text-teal hover:underline">All parts and their checks</summary>
      <div className="grid gap-4 px-4 pb-4 md:grid-cols-3">
        {groups.map(g => (
          <div key={g.title}>
            <p className="mb-1 font-display text-[11px] uppercase tracking-[0.12em] text-muted-foreground">{g.title}</p>
            <ul className="space-y-0.5">
              {g.keys.map(k => {
                const fs = byPart.get(k) ?? []
                const pl = layout?.placed[k]
                return (
                  <li key={k}>
                    <button type="button" onClick={() => onSelect(k)} aria-pressed={selected === k}
                      className={cn('flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-sm transition hover:bg-white/[0.05]', selected === k && 'bg-teal/10 text-teal')}>
                      <Dot status={worst(fs)} />
                      <span className="min-w-0 flex-1 truncate">{partLabel(k, index)}</span>
                      <span className="shrink-0 font-mono text-[11px] text-muted-foreground">{fs.length ? `${fs.length} check${fs.length > 1 ? 's' : ''}` : 'no checks'}</span>
                    </button>
                    {pl?.on && <p className="pl-6 text-[11px] text-muted-foreground">drawn at the {partLabel(pl.on, index).toLowerCase()}: not placed in the 3D model</p>}
                  </li>
                )
              })}
            </ul>
          </div>
        ))}
      </div>
    </details>
  )
}

function Row({ k, v, test }: { k: string; v: string; test?: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-line/70 py-1.5 text-sm last:border-0">
      <dt className="text-muted-foreground">{k}</dt>
      <dd className="text-right font-mono tabular-nums" data-p3d={test}>{v}</dd>
    </div>
  )
}

/** What the simulation says about the selected part right now, and every check on it. */
export function DetailCard({ k, index, scen, byPart, t, onClose, layout }: { k: string; index: Index; scen: Scenario | null; byPart: Map<string, Finding[]>; t: number; onClose: () => void; layout: Layout | null }) {
  const fs = [...(byPart.get(k) ?? [])].sort((a, b) => STATUSES.indexOf(a.status) - STATUSES.indexOf(b.status))
  const kp = scen ? frame(t, scen.pack_dt ?? 0.01) : 0, km = frame(t, 0.02)
  const stopped = !!scen && scen.kind === 'stop' && relayState(scen, t) === 'open'
  const rows: [string, string, string?][] = []
  if (k.startsWith('motor:') && scen) {
    const m = k.slice(6), info = index.motors[m], s = scen.motors[m]
    if (!s || stopped) rows.push(['Now', stopped ? 'damping after the stop: not modelled' : 'not modelled in this scenario'])
    else {
      const i = at(s.i, km), tq = at(s.tq, km), ta = at(s.ta, km), room = torqueRoom(tq, ta)
      rows.push(['Phase current', i === null ? 'not modelled' : `${i.toFixed(1)} A (${((i / info.rated_a) * 100).toFixed(0)} % of rated ${info.rated_a} A)`, 'm-i'])
      rows.push(['Supply current (from its feed)', fmt(at(s.isup, km), 2, 'A'), 'm-isup'])
      rows.push(['Speed', fmt(at(s.w, km), 2, 'rad/s'), 'm-w'])
      rows.push(['Torque given', fmt(tq, 1, 'N m'), 'm-tq'])
      rows.push(['Torque the driver allows (its line at this speed and voltage; peak when braking)', fmt(ta, 1, 'N m'), 'm-ta'])
      rows.push(['Torque margin (available ÷ given)', room === null ? 'not modelled (no torque)' : room.toFixed(2), 'm-room'])
      rows.push(['Voltage at the motor', fmt(at(s.v, km), 1, 'V'), 'm-v'])
    }
    rows.push(['Motor', info.model])
    rows.push(['Rated / peak torque (sheet)', `${info.rated_nm} / ${info.peak_nm} N m`])
  } else if (k.startsWith('feed:') && scen) {
    const f = index.feeds.find(x => x.name === k.slice(5))
    const s = scen.feeds[k.slice(5)]
    rows.push(['Current now (20 ms mean)', stopped ? 'not modelled after the stop' : fmt(at(s?.i, km), 2, 'A'), 'f-i'])
    rows.push(['Peak in this 20 ms', stopped ? 'not modelled after the stop' : fmt(at(s?.ip, km), 2, 'A'), 'f-ip'])
    if (f) { rows.push(['Fuse', `${f.fuse_a} A`]); rows.push(['Wire', f.wire]); rows.push(['Motors', f.motors.join(', ')]) }
    if (f?.supply) rows.push(['Fed from', `${partLabel(`supply:${f.supply}`, index).toLowerCase()}`])
  } else if (k.startsWith('supply:') && scen) {
    const sp = index.supplies?.find(x => x.name === k.slice(7))
    const s = scen.supplies?.[k.slice(7)]
    const no = stopped ? 'not modelled after the stop' : null
    rows.push(['Current now (20 ms mean, all its feeds)', no ?? fmt(at(s?.i, km), 2, 'A'), 'sp-i'])
    rows.push(['Peak in this 20 ms', no ?? fmt(at(s?.ip, km), 2, 'A'), 'sp-ip'])
    rows.push(['Voltage at the leg board, lowest in this 20 ms', no ?? fmt(at(s?.v, km), 2, 'V'), 'sp-v'])
    if (sp) { rows.push(['Fuse', `${sp.fuse_a} A`]); rows.push(['Wire', `${sp.wire}, ${sp.length_m} m with the drum loop`]); rows.push(['Feeds behind it', sp.feeds.join(', ')]) }
  } else if (scen) {
    if (k === 'battery' || k === 'main_fuse' || k === 'contactor' || k === 'power_board') {
      rows.push(['Pack current, highest in this 10 ms', stopped ? '0 A (relay open)' : fmt(at(scen.pack.i_max, kp), 2, 'A'), 'p-imax'])
      rows.push(['Pack current, mean in this 10 ms', stopped ? '0 A (relay open)' : fmt(at(scen.pack.i_mean, kp), 2, 'A'), 'p-imean'])
      rows.push(['Bus voltage, lowest in this 10 ms', stopped && scen.after?.bus_v ? `${scen.after.bus_v[0]}-${scen.after.bus_v[1]} V` : fmt(at(scen.pack.v_min, kp), 2, 'V'), 'p-vmin'])
      rows.push(['Relay', relayState(scen, t)])
      rows.push(['Pack case', `${scen.case.ocv} V open circuit, ${scen.case.cell} cells, ${scen.case.r_pack_mohm} mOhm with the path`])
    }
    if (k === 'brake_resistor') rows.push(['Brake current', stopped ? fmt(scen.after?.brake_a, 1, 'A') : fmt(at(scen.pack.brake_a, kp), 2, 'A'), 'b-i'])
    if (k === 'converter_12v') rows.push(['12 V servo line, all 8 servos', stopped ? '0 A (motor side off)' : fmt(at(scen.pack.i12, kp), 2, 'A'), 's-i12'])
    if (k === 'converter_6v') rows.push(['6 V finger line over time', 'not modelled'])
    if (k === 'computer') rows.push(['Computer draw over time', `not in the time series (top figure ${index.loads.computer_w.v} W, before the relay)`])
    if (k === 'coil_supply') rows.push(['Coil supply over time', 'not in the time series (battery side)'])
  }
  const pl = layout?.placed[k]
  return (
    <section aria-label={`Details: ${partLabel(k, index)}`} className="rounded-xl border border-teal/30 bg-teal/[0.04] p-4">
      <div className="flex items-start justify-between gap-3">
        <h4 className="font-display text-base font-semibold">{partLabel(k, index)}</h4>
        <button type="button" onClick={onClose} aria-label="Close details" className="rounded-md p-1 text-muted-foreground hover:text-foreground"><X className="size-4" /></button>
      </div>
      {pl?.on && <p className="mt-1 text-xs text-muted-foreground">Drawn at the {partLabel(pl.on, index).toLowerCase()}: this part is not placed in the 3D model yet.</p>}
      {rows.length > 0 && <dl className="mt-3">{rows.map(([a, b, c]) => <Row key={a} k={a} v={b} test={c} />)}</dl>}
      <p className="mt-4 font-display text-[11px] uppercase tracking-[0.12em] text-muted-foreground">Checks on this part ({fs.length})</p>
      {fs.length === 0 && <p className="mt-1 text-sm text-muted-foreground">No check in findings.json names this part.</p>}
      <ul className="mt-2 max-h-80 space-y-2 overflow-y-auto pr-1">
        {fs.map(f => (
          <li key={f.id} className="rounded-lg border border-line bg-black/20 p-2.5">
            <div className="flex items-start gap-2">
              <Dot status={f.status} className="mt-1.5" />
              <div className="min-w-0 flex-1">
                <p className="text-sm">{f.item}</p>
                <p className="mt-1 font-mono text-[12px] text-muted-foreground" data-p3d="finding" data-id={f.id}>
                  <span style={{ color: STATUS_COLOR[f.status] }}>{STATUS_LABEL[f.status]}</span>
                  {' · value '}{f.value ?? '—'}{' · limit '}{f.limit ?? '—'}{' · margin '}{f.margin ?? '—'}{` (needs ${f.target})`}
                </p>
                <details className="mt-1 text-xs text-muted-foreground">
                  <summary className="cursor-pointer text-teal">Note and source</summary>
                  <p className="mt-1">{f.note}</p>
                  <p className="mt-1 italic">{f.group} · {f.source} · confidence {f.confidence}</p>
                </details>
              </div>
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}
