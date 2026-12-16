import { useEffect, useState } from 'react'
import { cn } from '../lib/cn'
import { fetchStories, firstUnseen, seenIds, type StoryWithLike } from '../lib/stories'
import { haptic } from '../lib/telegram'
import { StoryViewer } from './StoryViewer'

/**
 * Katalog tepasidagi logotip. Istoriya bor bo'lsa — atrofida halqa:
 * ko'rilmagani bor — rangli (qum → yashil), hammasi ko'rilgan — kulrang. Bosilsa istoriyalar ochiladi.
 */
export function StoryLogo() {
  const [stories, setStories] = useState<StoryWithLike[]>([])
  const [open, setOpen] = useState<number | null>(null)
  const [, rerender] = useState(0)

  useEffect(() => {
    fetchStories().then(setStories, () => {})
  }, [])

  const logo = <img src="/logo.png" alt="Hikmat Travel logotipi" className="h-full w-full rounded-full object-cover" />
  if (stories.length === 0) return <div className="h-[60px] w-[60px] shrink-0 rounded-full shadow-card">{logo}</div>

  const seen = seenIds()
  const unseen = stories.some((s) => !seen.has(s.id))

  return (
    <>
      <button
        type="button"
        aria-label={unseen ? 'Yangi istoriyalarni ko\'rish' : "Istoriyalarni ko'rish"}
        onClick={() => {
          haptic('light')
          setOpen(firstUnseen(stories))
        }}
        className="relative h-[66px] w-[66px] shrink-0 rounded-full p-[3px] transition-transform active:scale-95"
      >
        {/* Halqa alohida qatlamda aylanadi — logotipning o'zi qimirlamaydi */}
        <span
          aria-hidden
          className={cn(
            'absolute inset-0 rounded-full',
            unseen
              ? 'animate-[spin_3.5s_linear_infinite] bg-[conic-gradient(theme(colors.sand.DEFAULT),theme(colors.warn.border),theme(colors.primary.DEFAULT),theme(colors.sand.DEFAULT))] motion-reduce:animate-none'
              : 'bg-line',
          )}
        />
        <span className="relative block h-full w-full rounded-full bg-bg p-[2px]">{logo}</span>
        {unseen && <span className="sr-only">Yangi istoriya bor</span>}
      </button>
      {open !== null && (
        <StoryViewer
          stories={stories}
          start={open}
          onLiked={(id, liked) => setStories((list) => list.map((s) => (s.id === id ? { ...s, liked } : s)))}
          onClose={() => {
            setOpen(null)
            rerender((n) => n + 1) // halqa rangi yangilansin (ko'rildi)
          }}
        />
      )}
    </>
  )
}
