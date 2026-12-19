import { Panel, PanelTitle } from '@/components/kit'
import { poseImage, type Finish } from '@/data/finish'
import { cn } from '@/lib/utils'

/** Pictures of the finished robot, one per pose. A click puts the 3D model in that pose. */
export function PosesPanel({ finish, active, onPick }: { finish: Finish; active: string | null; onPick: (id: string) => void }) {
  return (
    <Panel className="p-6">
      <PanelTitle hint={<span className="hidden sm:inline">Click a picture to see it in 3D</span>}>The finished robot</PanelTitle>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 xl:grid-cols-8">
        {finish.poses.map(p => (
          <button key={p.id} onClick={() => onPick(p.id)} aria-pressed={active === p.id}
            className={cn('group overflow-hidden rounded-xl border bg-ink text-left transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal',
              active === p.id ? 'border-teal' : 'border-line hover:border-teal/40')}>
            <img src={poseImage(finish, p)} alt={`Finished robot: ${p.name}`} loading="lazy" width={480} height={600} className="aspect-[4/5] w-full object-cover" />
            <span className="block px-3 py-2 text-xs font-medium">{p.name}</span>
          </button>
        ))}
      </div>
      <p className="mt-4 text-xs text-muted-foreground">
        Design preview: the covers show the intended look. They have not been engineered for manufacture yet, and the poses show reach, not balance.
      </p>
    </Panel>
  )
}
