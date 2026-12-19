import { screwShape } from '@/data/assembly'

/** Dimensioned 2D drawing of a screw, side and end view, all types to one scale. */
export default function ScrewDrawing({ size, head, hex }: { size: string; head: string; hex: number }) {
  const s = screwShape(size, head)
  const u = 7                                             // drawing units per mm
  const x0 = 78, cy = 62                                  // underside of a cap head, or face of a countersunk one
  const headX = s.csk ? x0 : x0 - s.k * u, end = x0 + s.length * u
  const r = (s.d / 2) * u, R = (s.dk / 2) * u, shank = s.csk ? x0 + s.k * u : x0
  const body = s.csk
    ? `M${x0},${cy - R} L${shank},${cy - r} L${end - 3},${cy - r} L${end},${cy - r + 3} L${end},${cy + r - 3} L${end - 3},${cy + r} L${shank},${cy + r} L${x0},${cy + R} Z`
    : `M${headX + 2},${cy - R} L${x0},${cy - R} L${x0},${cy - r} L${end - 3},${cy - r} L${end},${cy - r + 3} L${end},${cy + r - 3} L${end - 3},${cy + r} L${x0},${cy + r} L${x0},${cy + R} L${headX + 2},${cy + R} L${headX},${cy + R - 2} L${headX},${cy - R + 2} Z`
  const ex = 312, hx = (hex / Math.sqrt(3)) * u
  const corners = [...Array(6)].map((_, i) => `${ex + hx * Math.cos((i * Math.PI) / 3)},${cy + hx * Math.sin((i * Math.PI) / 3)}`).join(' ')
  const dim = { stroke: 'currentColor', strokeWidth: 0.8, opacity: 0.55 }
  const text = { fill: 'currentColor', fontSize: 11, fontFamily: 'var(--font-mono, monospace)' }
  const arrow = (x: number, y: number, dx: number, dy: number) => <path d={`M${x},${y} l${dx * 5 + dy * 2},${dy * 5 + dx * 2} M${x},${y} l${dx * 5 - dy * 2},${dy * 5 - dx * 2}`} {...dim} />
  return (
    <svg viewBox="0 0 360 128" role="img" className="w-full text-foreground"
      aria-label={`Drawing of ${size.replace(' x ', '×')} ${head}: head ${s.dk} mm wide and ${s.k} mm high, length ${s.length} mm, ${hex} mm key`}>
      <path d={`M${headX - 8},${cy} L${end + 8},${cy} M${ex - R - 8},${cy} L${ex + R + 8},${cy} M${ex},${cy - R - 8} L${ex},${cy + R + 8}`} stroke="currentColor" strokeWidth={0.6} strokeDasharray="9 3 2 3" opacity={0.35} />
      <path d={body} fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinejoin="round" />
      <path d={`M${shank + 2},${cy - r + 2.2} L${end - 2},${cy - r + 2.2} M${shank + 2},${cy + r - 2.2} L${end - 2},${cy + r - 2.2}`} stroke="currentColor" strokeWidth={0.7} opacity={0.7} />
      <circle cx={ex} cy={cy} r={R} fill="none" stroke="currentColor" strokeWidth={1.5} />
      <polygon points={corners} fill="none" stroke="currentColor" strokeWidth={1.2} />
      {/* length */}
      <path d={`M${x0},${cy + R + 3} V${cy + 48} M${end},${cy + r + 3} V${cy + 48} M${x0},${cy + 44} H${end}`} fill="none" {...dim} />
      {arrow(x0, cy + 44, 1, 0)}{arrow(end, cy + 44, -1, 0)}
      <text x={(x0 + end) / 2} y={cy + 59} textAnchor="middle" {...text}>{s.length}</text>
      {/* head width */}
      <path d={`M${headX - 3},${cy - R} H${headX - 20} M${headX - 3},${cy + R} H${headX - 20} M${headX - 16},${cy - R} V${cy + R}`} fill="none" {...dim} />
      {arrow(headX - 16, cy - R, 0, 1)}{arrow(headX - 16, cy + R, 0, -1)}
      <text x={headX - 23} y={cy + 4} textAnchor="end" {...text}>⌀{s.dk}</text>
      <text x={Math.max(end - 4, shank + 46)} y={cy - r - 7} textAnchor="end" {...text}>M{s.d}×{s.pitch}</text>
      <text x={ex} y={cy + 59} textAnchor="middle" {...text}>key {hex}</text>
    </svg>
  )
}
