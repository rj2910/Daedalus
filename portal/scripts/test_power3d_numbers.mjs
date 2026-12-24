// Every number the Power in 3D section shows matches the export (portal/src/data/power3d).
//
// Renders the section's own components (DetailCard for every motor, feed, leg-board supply and pack part, and
// BusGauge) with react-dom/server through Vite's SSR loader, at many times in every scenario,
// and compares each value tagged data-p3d with the value read straight from the JSON.
// Also checks every findings.json row's status, value, limit and margin on its part's card.
// No new packages: Vite, React and react-dom are already the portal's.
//
//   node portal/scripts/test_power3d_numbers.mjs      (exit 1 on any mismatch)
import { createServer } from 'vite'
import { readFileSync, readdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import path from 'node:path'
import { createRequire } from 'node:module'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const dataDir = path.join(root, 'src/data/power3d')
const load = f => JSON.parse(readFileSync(path.join(dataDir, f), 'utf8'))

const server = await createServer({ root, configFile: path.join(root, 'vite.config.ts'), logLevel: 'error', server: { middlewareMode: true, hmr: false }, appType: 'custom' })
let bad = 0, n = 0
try {
  const req = createRequire(path.join(root, 'package.json'))
  const React = req('react')
  const { renderToStaticMarkup } = req('react-dom/server')
  const { DetailCard } = await server.ssrLoadModule('/src/components/power3d/PartPanel.tsx')
  const { BusGauge } = await server.ssrLoadModule('/src/components/power3d/BusPlot.tsx')
  const h = React.createElement

  const index = load('index.json')
  const findings = load('findings.json')
  const byPart = new Map()
  for (const f of findings.rows ?? findings) byPart.set(f.part, [...(byPart.get(f.part) ?? []), f])

  // Independent of the component code: plain formatting rules written out again here.
  const f = (x, d, u) => (x === null || x === undefined ? 'not modelled' : `${x.toFixed(d)}${u ? ' ' + u : ''}`)
  const bin = (t, dt) => Math.floor(t / dt + 1e-6)
  const pick = (a, k) => (a && a.length ? a[Math.min(k, a.length - 1)] : null)
  const unesc = s => s.replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#x27;/g, "'")
  const tagged = html => {
    const out = {}
    // The tagged element is a dd, span or p with no element of its own kind inside it.
    for (const m of html.matchAll(/<(dd|span|p)\b[^>]*?data-p3d="([^"]+)"(?: data-id="(\d+)")?[^>]*>([\s\S]*?)<\/\1>/g)) {
      out[m[3] ? `${m[2]}#${m[3]}` : m[2]] = unesc(m[4].replace(/<[^>]+>/g, '')).trim()
    }
    return out
  }
  const expect = (where, got, want) => { n++; if (got !== want) { bad++; if (bad <= 20) console.log(`MISMATCH ${where}: shows "${got}", export says "${want}"`) } }

  const files = readdirSync(dataDir).filter(x => x.startsWith('scen_'))
  for (const file of files) {
    const sc = load(file)
    const dt = sc.pack_dt ?? 0.01
    const N = sc.pack.t.length
    const relayAt = t => { let s = sc.relay[0]?.state ?? 'closed'; for (const r of sc.relay) if (t >= r.t) s = r.state; return s }
    const times = new Set()
    for (let i = 0; i < 25; i++) times.add(Math.floor((i * (N - 1)) / 24))
    // The bins that matter most: highest and lowest voltage, highest current.
    const top = key => sc.pack[key].map((x, i) => [x ?? -1e9, i]).sort((a, b) => b[0] - a[0])[0][1]
    times.add(top('v_max')); times.add(top('i_max')); times.add(sc.pack.v_min.map((x, i) => [x ?? 1e9, i]).sort((a, b) => a[0] - b[0])[0][1])
    for (const kp0 of times) {
      const t = kp0 * dt + 1e-6
      const kp = bin(t, dt), km = bin(t, 0.02)
      const stopped = sc.kind === 'stop' && relayAt(t) === 'open'
      const card = k => tagged(renderToStaticMarkup(h(DetailCard, { k, index, scen: sc, byPart, t, onClose: () => {}, layout: null })))
      const where = k => `${sc.id} t=${t.toFixed(2)} ${k}`

      for (const m of Object.keys(index.motors)) {
        const s = sc.motors[m]
        if (!s || stopped) continue
        const v = card(`motor:${m}`), info = index.motors[m]
        const i = pick(s.i, km), tq = pick(s.tq, km), ta = pick(s.ta, km)
        expect(where(m + ' i'), v['m-i'], i === null ? 'not modelled' : `${i.toFixed(1)} A (${((i / info.rated_a) * 100).toFixed(0)} % of rated ${info.rated_a} A)`)
        expect(where(m + ' isup'), v['m-isup'], f(pick(s.isup, km), 2, 'A'))
        expect(where(m + ' w'), v['m-w'], f(pick(s.w, km), 2, 'rad/s'))
        expect(where(m + ' tq'), v['m-tq'], f(tq, 1, 'N m'))
        expect(where(m + ' ta'), v['m-ta'], f(ta, 1, 'N m'))
        const room = tq === null || ta === null || Math.abs(tq) < 1e-6 ? null : ta / Math.abs(tq)
        expect(where(m + ' room'), v['m-room'], room === null ? 'not modelled (no torque)' : room.toFixed(2))
        expect(where(m + ' v'), v['m-v'], f(pick(s.v, km), 1, 'V'))
      }
      if (!stopped) for (const fd of index.feeds) {
        const v = card(`feed:${fd.name}`), s = sc.feeds[fd.name]
        expect(where(fd.name + ' i'), v['f-i'], f(pick(s?.i, km), 2, 'A'))
        expect(where(fd.name + ' ip'), v['f-ip'], f(pick(s?.ip, km), 2, 'A'))
      }
      if (!stopped) for (const sp of index.supplies ?? []) {
        const v = card(`supply:${sp.name}`), s = sc.supplies?.[sp.name]
        expect(where(sp.name + ' i'), v['sp-i'], f(pick(s?.i, km), 2, 'A'))
        expect(where(sp.name + ' ip'), v['sp-ip'], f(pick(s?.ip, km), 2, 'A'))
        expect(where(sp.name + ' v'), v['sp-v'], f(pick(s?.v, km), 2, 'V'))
      }
      const b = card('battery')
      expect(where('pack imax'), b['p-imax'], stopped ? '0 A (relay open)' : f(pick(sc.pack.i_max, kp), 2, 'A'))
      expect(where('pack imean'), b['p-imean'], stopped ? '0 A (relay open)' : f(pick(sc.pack.i_mean, kp), 2, 'A'))
      expect(where('pack vmin'), b['p-vmin'], stopped && sc.after?.bus_v ? `${sc.after.bus_v[0]}-${sc.after.bus_v[1]} V` : f(pick(sc.pack.v_min, kp), 2, 'V'))
      expect(where('brake'), card('brake_resistor')['b-i'], stopped ? f(sc.after?.brake_a, 1, 'A') : f(pick(sc.pack.brake_a, kp), 2, 'A'))
      expect(where('i12'), card('converter_12v')['s-i12'], stopped ? '0 A (motor side off)' : f(pick(sc.pack.i12, kp), 2, 'A'))

      const g = tagged(renderToStaticMarkup(h(BusGauge, { scen: sc, index, kp, stoppedAfter: stopped })))
      const vmin = pick(sc.pack.v_min, kp), vmax = pick(sc.pack.v_max, kp), col = pick(sc.pack.collapse, kp)
      const rising = vmax !== null && vmax > index.limits.charge_v.v + 0.05
      const want = stopped && sc.after?.bus_v ? `${sc.after.bus_v[0]}-${sc.after.bus_v[1]} V` : col && vmin === null ? 'collapsed' : f(rising ? vmax : vmin, 1, 'V')
      expect(where('gauge'), g['bus-v'], want)
    }
  }

  // Every check row, on its part's card.
  const sc0 = load(files[0])
  for (const [part, rows] of byPart) {
    const v = tagged(renderToStaticMarkup(h(DetailCard, { k: part, index, scen: sc0, byPart, t: 0, onClose: () => {}, layout: null })))
    for (const r of rows) {
      const label = { pass: 'Pass', marginal: 'Marginal', fail: 'Fail', unknown: 'Unknown' }[r.status]
      expect(`finding ${r.id}`, v[`finding#${r.id}`], `${label} · value ${r.value ?? '—'} · limit ${r.limit ?? '—'} · margin ${r.margin ?? '—'} (needs ${r.target})`)
    }
  }
  // Each leg-board supply pair lists exactly the feeds that name it.
  for (const sp of index.supplies ?? [])
    expect(`supply ${sp.name} feeds`, [...sp.feeds].sort().join(','), index.feeds.filter(fd => fd.supply === sp.name).map(fd => fd.name).sort().join(','))
  const counted = { pass: 0, marginal: 0, fail: 0, unknown: 0 }
  for (const r of findings.rows ?? findings) counted[r.status]++
  for (const s of Object.keys(counted)) expect(`count ${s}`, String(index.counts[s]), String(counted[s]))
} finally {
  await server.close()
}
console.log(bad ? `${bad} of ${n} shown values differ from the export` : `all ${n} shown values match the export`)
process.exit(bad ? 1 : 0)
