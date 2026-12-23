import { Suspense, lazy, useEffect, useRef, useState } from 'react'
import { Zap } from 'lucide-react'
import { GlowPill, Panel, PanelTitle } from '@/components/kit'

// The section itself (three.js, the model, the electrical model's time series) loads only once it is near the screen
// or "Open" is pressed.
const Power3D = lazy(() => import('./Power3D'))

export default function PowerSection() {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const el = ref.current
    if (!el || open) return
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) setOpen(true) }, { rootMargin: '200px' })
    io.observe(el)
    return () => io.disconnect()
  }, [open])
  return (
    <Panel className="p-5 md:p-6">
      <div ref={ref}>
        <PanelTitle hint={<GlowPill tone="warn">Simulation, not measured</GlowPill>}>
          <span className="inline-flex items-center gap-2"><Zap className="size-4 text-teal" />Power in 3D</span>
        </PanelTitle>
        <p className="-mt-2 mb-4 max-w-3xl text-sm text-muted-foreground">
          The electrical model played on the robot: where the current goes, how hard each motor works, and how the battery voltage
          moves in a walk, a switch-on, a fall, a stop and with a weak battery. Cold and aged cell figures are assumptions until
          bench test B3.
        </p>
        {open ? (
          <Suspense fallback={<p className="py-10 text-center text-sm text-muted-foreground">Loading the power view…</p>}>
            <Power3D />
          </Suspense>
        ) : (
          <button type="button" onClick={() => setOpen(true)}
            className="rounded-full border border-teal bg-teal/15 px-4 py-2 text-sm font-medium text-teal transition hover:bg-teal/25">Open</button>
        )}
      </div>
    </Panel>
  )
}
