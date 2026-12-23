import { useMemo } from 'react'
import { palette } from '@/lib/palette'
import { at, duration, fmt, type Index, type Scenario } from './data'

const W = 600, VT = 18, VH = 118, IT = 160, IH = 52

/** Limits drawn on the voltage scales: label and where the text goes. */
function marks(index: Index) {
  const L = index.limits
  return [
    { v: L.motor_max_v.v, text: '55 V motor limit', side: 'end', color: palette.bad },
    { v: L.brake_on_v.v, text: '52 brake on', side: 'start', color: '#8e9aa3' },
    { v: L.charge_v.v, text: '48.0 V charge limit', side: 'end', color: palette.tealPale },
    { v: L.floor_v.v, text: '42 V floor', side: 'end', color: palette.warn },
    { v: L.bel_off_v.v, text: '33 V 12 V stop', side: 'end', color: '#8e9aa3' },
    { v: L.motor_min_v.v, text: '20 V motor min', side: 'end', color: '#8e9aa3' },
  ] as const
}

export function BusPlot({ scen, index, t }: { scen: Scenario; index: Index; t: number }) {
  const d = duration(scen)
  const x = (tt: number) => (tt / d) * W
  const p = scen.pack
  // Voltage scale: from just under the lowest bus voltage of this scenario to just over the 55 V limit.
  const lows = p.v_min.filter((v): v is number => v !== null)
  const V0 = Math.max(0, Math.floor((lows.length ? Math.min(...lows) : 40) - 3)), V1 = Math.max(56, Math.ceil(Math.max(...p.v_max.map(v => v ?? 0)) + 1))
  const yv = (v: number) => VT + VH - ((Math.min(V1, Math.max(V0, v)) - V0) / (V1 - V0)) * VH
  const imax = Math.max(1, ...p.i_max.map(v => (v === null ? 0 : Math.abs(v))), ...p.i_min.map(v => (v === null ? 0 : Math.abs(v))), ...p.brake_a.map(v => v ?? 0))
  const imin = Math.min(0, ...p.i_min.map(v => v ?? 0))
  const yi = (a: number) => IT + IH - ((a - imin) / (imax - imin)) * IH
  const line = (vals: (number | null)[], y: (v: number) => number) => {
    let s = '', pen = false
    vals.forEach((v, k) => {
      if (v === null) { pen = false; return }
      s += `${pen ? 'L' : 'M'}${x(p.t[k]).toFixed(1)},${y(v).toFixed(1)}`
      pen = true
    })
    return s
  }
  const paths = useMemo(() => ({
    vmin: line(p.v_min, yv), vmax: line(p.v_max, yv), imax: line(p.i_max, yi), imean: line(p.i_mean, yi), imin: line(p.i_min, yi), brake: line(p.brake_a, yi),
  }), [scen, V0, V1]) // eslint-disable-line react-hooks/exhaustive-deps
  const collapses = p.collapse.map((c, k) => (c ? k : -1)).filter(k => k >= 0)
  const hasPack = p.i_max.some(v => v !== null)
  const hasBrake = p.brake_a.some(v => (v ?? 0) > 0)
  const vmin = p.v_min.filter((v): v is number => v !== null), vmaxs = p.v_max.filter((v): v is number => v !== null)
  const summary = `Bus voltage over ${d.toFixed(2)} s: lowest ${vmin.length ? Math.min(...vmin).toFixed(1) : 'not modelled'} V, highest ${vmaxs.length ? Math.max(...vmaxs).toFixed(1) : 'not modelled'} V` +
    (collapses.length ? `, collapsed in ${collapses.length} of ${p.t.length} 10 ms bins` : '') + (hasPack ? `; pack current up to ${Math.max(...p.i_max.map(v => v ?? -Infinity)).toFixed(1)} A` : '; pack current not modelled')
  return (
    <figure className="m-0">
      <svg viewBox={`0 0 ${W} ${IT + IH + 16}`} role="img" aria-label={summary} className="w-full">
        <rect x={0} y={VT} width={W} height={VH} fill="#0b1317" rx={6} />
        {marks(index).filter(m => m.v >= V0 && m.v <= V1).map(m => (
          <g key={m.text}>
            <line x1={0} x2={W} y1={yv(m.v)} y2={yv(m.v)} stroke={m.color} strokeOpacity={0.55} strokeDasharray="4 4" />
            <text x={m.side === 'end' ? W - 4 : 4} y={yv(m.v) - 2} textAnchor={m.side} fontSize={10.5} fill={m.color}>{m.text}</text>
          </g>
        ))}
        {collapses.map(k => <rect key={k} x={x(p.t[k])} y={VT} width={Math.max(1.2, x(scen.pack_dt ?? 0.01))} height={VH} fill={palette.bad} opacity={0.28} />)}
        <path d={paths.vmax} fill="none" stroke={palette.teal} strokeOpacity={0.45} strokeWidth={1.2} />
        <path d={paths.vmin} fill="none" stroke={palette.tealPale} strokeWidth={1.6} />
        <text x={0} y={VT - 5} fontSize={10.5} fill="#8e9aa3">Bus (board) voltage, {V0} to {V1} V</text>
        <rect x={0} y={IT} width={W} height={IH} fill="#0b1317" rx={6} />
        {imin < 0 && <line x1={0} x2={W} y1={yi(0)} y2={yi(0)} stroke="#5c6b73" strokeWidth={0.8} />}
        {hasPack && <path d={paths.imax} fill="none" stroke={palette.teal} strokeWidth={1.2} />}
        {hasPack && <path d={paths.imin} fill="none" stroke={palette.warn} strokeWidth={1} strokeOpacity={0.8} />}
        {hasBrake && <path d={paths.brake} fill="none" stroke={palette.bad} strokeWidth={1.2} />}
        <text x={0} y={IT - 5} fontSize={10.5} fill="#8e9aa3">{hasPack ? `Pack current, A (${imin.toFixed(0)} to ${imax.toFixed(0)})` : 'Pack current: not modelled here'}{hasBrake ? ' · brake resistor (red)' : ''}</text>
        {scen.events.map(e => <line key={e.label} x1={x(e.t)} x2={x(e.t)} y1={VT} y2={IT + IH} stroke={palette.warn} strokeDasharray="2 3" />)}
        <line x1={x(Math.min(t, d))} x2={x(Math.min(t, d))} y1={VT - 4} y2={IT + IH + 4} stroke="#ffffff" strokeWidth={1.5} />
        <text x={0} y={IT + IH + 14} fontSize={10} fill="#8e9aa3">0 s</text>
        <text x={W} y={IT + IH + 14} fontSize={10} fill="#8e9aa3" textAnchor="end">{d.toFixed(2)} s</text>
      </svg>
      <figcaption className="sr-only">{summary}</figcaption>
    </figure>
  )
}

/** The bus voltage now, on a 0-60 V bar with the limits marked. */
export function BusGauge({ scen, index, kp, stoppedAfter }: { scen: Scenario; index: Index; kp: number; stoppedAfter: boolean }) {
  const vmin = at(scen.pack.v_min, kp), vmax = at(scen.pack.v_max, kp), col = at(scen.pack.collapse, kp)
  const after = stoppedAfter ? scen.after : undefined
  // Rising (regen): show the highest voltage in the bin; otherwise the lowest (sag).
  const rising = vmax !== null && vmax > index.limits.charge_v.v + 0.05
  const shown = after?.bus_v ? after.bus_v[1] : rising ? vmax : vmin
  const pos = (v: number) => (Math.min(60, Math.max(0, v)) / 60) * 100
  const L = index.limits
  const ticks = [L.motor_min_v, L.bel_off_v, L.floor_v, L.charge_v, L.motor_max_v]
  const tone = shown === null ? palette.bad : shown > L.motor_max_v.v ? palette.bad : shown < L.floor_v.v ? palette.warn : palette.tealPale
  return (
    <div>
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className="font-display text-3xl font-semibold tabular-nums" style={{ color: tone }} data-p3d="bus-v">
          {after?.bus_v ? `${after.bus_v[0]}-${after.bus_v[1]} V` : col && vmin === null ? 'collapsed' : fmt(rising ? vmax : vmin, 1, 'V')}
        </span>
        {!after && vmin !== null && vmax !== null && vmax - vmin >= 0.05 && <span className="text-sm text-muted-foreground tabular-nums" data-p3d="bus-v2">{rising ? `highest in this 10 ms; lowest ${vmin.toFixed(1)} V` : `lowest in this 10 ms; up to ${vmax.toFixed(1)} V`}</span>}
        {col === 1 && <span className="rounded-full border border-bad/50 bg-bad/10 px-2 py-0.5 text-xs text-bad">bus collapse: no stable voltage in part of this 10 ms</span>}
        {after && <span className="text-xs text-muted-foreground">relay open; the brake resistor holds the bus</span>}
      </div>
      <div className="relative mt-3 h-3 rounded-full bg-white/[0.06]" aria-hidden>
        <div className="absolute inset-y-0 left-0 rounded-full bg-gradient-to-r from-teal-deep/60 to-teal/70" style={{ width: `${shown === null ? 0 : pos(shown)}%` }} />
        {ticks.map(tk => <span key={tk.label} className="absolute -top-1 h-5 w-px bg-white/50" style={{ left: `${pos(tk.v)}%` }} />)}
      </div>
      <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-muted-foreground">
        {ticks.map(tk => <li key={tk.label} title={tk.source}>{tk.label}</li>)}
      </ul>
    </div>
  )
}
