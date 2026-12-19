import { Suspense, lazy, useEffect, useState } from 'react'
import { Image, Rotate3d } from 'lucide-react'
import { screwShape } from '@/data/assembly'

const Screw3D = lazy(() => import('@/components/Screw3D'))

// Browsers allow only a few 3D views on a page, so opening one closes the last.
let closeLast: (() => void) | null = null

/** Picture of a screw, and on request the same screw in 3D to turn by hand. */
export default function ScrewPicture({ size, head, hex }: { size: string; head: string; hex: number }) {
  const [turn, setTurn] = useState(false), [ready, setReady] = useState(false)
  useEffect(() => {
    if (!turn) return
    const close = () => { setTurn(false); setReady(false) }
    closeLast?.(); closeLast = close
    return () => { if (closeLast === close) closeLast = null }
  }, [turn])
  const name = `${size.replace(' x ', '×')} ${head}`
  const picture = <img src={screwShape(size, head).img} alt={`3D picture of the ${name} screw`} loading="lazy" width={960} height={432} className="size-full object-cover" />
  return (
    <div className="relative aspect-[960/432]">
      {turn && <Suspense fallback={null}><Screw3D size={size} head={head} hex={hex} onReady={() => setReady(true)} /></Suspense>}
      {!(turn && ready) && <div className="absolute inset-0">{picture}</div>}
      <button type="button" onClick={() => { setReady(false); setTurn(t => !t) }} aria-label={turn ? `Show the picture of the ${name} screw` : `Turn the ${name} screw in 3D`}
        className="absolute bottom-2 right-2 flex items-center gap-1.5 rounded-full bg-black/70 px-3 py-1.5 text-xs text-white transition hover:bg-teal-deep">
        {turn ? <><Image className="size-4" />Picture</> : <><Rotate3d className="size-4" />Turn in 3D</>}
      </button>
    </div>
  )
}
