// The "Ask the site" button on every page and the dialog it opens. The panel, the passages and the search load only
// when it is first opened. Free: no model, no key, no server (see AssistantPanel).
import { lazy, Suspense, useState } from 'react'
import { Dialog } from 'radix-ui'
import { MessageCircleQuestion, X } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useProject } from '@/data/ProjectContext'
import { entryFor } from '@/data/robotEntries'
import type { Turn } from './AssistantPanel'
import { stopSpeaking } from './speech'

const AssistantPanel = lazy(() => import('./AssistantPanel'))

/** Scroll to a section once its page has drawn it (pages load lazily, so it may take a moment). */
function scrollToSection(id: string, tries = 40) {
  const el = document.getElementById(id)
  if (el) {
    el.scrollIntoView({ block: 'start' })
    // Pictures above it may still be loading and push it down: look again once they have.
    setTimeout(() => { if (Math.abs(el.getBoundingClientRect().top - parseFloat(getComputedStyle(el).scrollMarginTop || '0')) > 40) el.scrollIntoView({ block: 'start' }) }, 900)
    return
  }
  if (tries > 0) setTimeout(() => scrollToSection(id, tries - 1), 100)
}

export function SiteAssistant() {
  const [open, setOpen] = useState(false)
  const [turns, setTurns] = useState<Turn[]>([])
  const { robot, setRobot } = useProject()
  const navigate = useNavigate()
  const label = entryFor(robot).label

  const onOpenChange = (o: boolean) => { setOpen(o); if (!o) stopSpeaking() }

  // Open a passage's place on the site. The passage's robot becomes the picked robot, as if picked on Design, so the
  // page shows that robot (Build would otherwise keep showing the last robot picked).
  const go = (href: string, about?: string) => {
    onOpenChange(false)
    if (about && about !== robot) setRobot(about)
    const [path, hash] = href.split('#')
    navigate(hash ? `${path}#${hash}` : path)
    if (hash) scrollToSection(hash)
    else window.scrollTo({ top: 0 })
  }

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Trigger asChild>
        <button type="button" aria-label="Ask the site"
          className="fixed bottom-4 right-4 z-40 inline-flex size-12 items-center justify-center gap-2 rounded-full border border-teal/40 bg-[color-mix(in_oklch,var(--color-panel),transparent_10%)] text-sm font-medium text-teal shadow-[0_0_24px_rgba(63,180,198,0.25)] backdrop-blur hover:border-teal sm:h-11 sm:w-auto sm:px-4 md:bottom-6 md:right-6">
          <MessageCircleQuestion className="size-5 sm:size-4" /><span className="hidden sm:inline">Ask the site</span>
        </button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/50 backdrop-blur-[2px]" />
        <Dialog.Content aria-describedby="assistant-about"
          className="fixed inset-x-0 bottom-0 z-50 flex h-[min(85dvh,44rem)] flex-col rounded-t-2xl border border-line bg-popover text-popover-foreground shadow-2xl outline-none sm:inset-x-auto sm:bottom-6 sm:right-6 sm:h-[min(80dvh,44rem)] sm:w-[28rem] sm:rounded-2xl">
          <div className="flex items-start justify-between gap-3 border-b border-line px-4 pb-3 pt-4 sm:px-5">
            <div>
              <Dialog.Title className="font-display text-base font-semibold">Ask the site</Dialog.Title>
              <Dialog.Description id="assistant-about" className="text-xs text-muted-foreground">
                A search that answers with this site’s own passages, linked. Free: no AI model, no account.
              </Dialog.Description>
            </div>
            <Dialog.Close aria-label="Close" className="grid size-9 shrink-0 place-items-center rounded-lg text-muted-foreground hover:bg-white/5 hover:text-foreground">
              <X className="size-4" />
            </Dialog.Close>
          </div>
          <Suspense fallback={<p className="p-5 text-sm text-muted-foreground">Loading the site’s passages…</p>}>
            <AssistantPanel turns={turns} setTurns={setTurns} robot={robot} robotLabel={label} onGo={go} />
          </Suspense>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
