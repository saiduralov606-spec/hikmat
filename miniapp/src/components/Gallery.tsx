import { useRef, useState } from 'react'
import { cn } from '../lib/cn'
import { Photo } from './Photo'

/**
 * Paket rasmlari: barmoq bilan suriladigan galereya (scroll-snap), pastda nuqtalar.
 * Bitta rasm bo'lsa — oddiy rasm.
 */
export function Gallery({ photos, alt, className }: { photos: string[]; alt: string; className?: string }) {
  const ref = useRef<HTMLDivElement>(null)
  const [index, setIndex] = useState(0)

  if (photos.length <= 1) return <Photo src={photos[0]} alt={alt} className={className} />

  return (
    <div className="relative">
      <div
        ref={ref}
        onScroll={(e) => {
          const el = e.currentTarget
          setIndex(Math.round(el.scrollLeft / Math.max(1, el.clientWidth)))
        }}
        className="no-scrollbar relative flex snap-x snap-mandatory overflow-x-auto"
        aria-roledescription="galereya"
        aria-label={`${alt}: ${photos.length} ta rasm`}
      >
        {photos.map((p, i) => (
          <div key={p + i} className="w-full shrink-0 snap-center">
            <Photo src={p} alt={`${alt} — ${i + 1}-rasm`} className={className} />
          </div>
        ))}
      </div>
      <div className="pointer-events-none absolute inset-x-0 bottom-9 flex justify-center gap-1.5" aria-hidden>
        {photos.map((p, i) => (
          <span key={p + i} className={cn('h-1.5 rounded-full bg-white transition-all', i === index ? 'w-5' : 'w-1.5 opacity-60')} />
        ))}
      </div>
    </div>
  )
}
