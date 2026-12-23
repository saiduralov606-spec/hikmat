import { CalendarDays, ChevronRight, Crown, Flame, Moon, Plane, Tag, type LucideIcon } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { cn } from '../lib/cn'
import { dateRange, money } from '../lib/format'
import { nightsText, priceVaries, type Featured, type FeaturedKind } from '../lib/packages'
import { haptic } from '../lib/telegram'
import { photoUrl } from './Photo'

/**
 * Katalog tepasidagi karusel: eng qiziqarli takliflar (lib/packages.ts → pickFeatured).
 * Barmoq bilan suriladi (scroll-snap), o'zi ham 4 soniyada almashadi; bosilsa — paketning aynan shu sanasi ochiladi.
 */

const BADGE: Record<FeaturedKind, { label: (f: Featured) => string; icon: LucideIcon; className: string }> = {
  last_seats: { label: (f) => `Oxirgi ${f.group.free_seats} joy`, icon: Flame, className: 'bg-warn-bg text-warn-strong' },
  soon: { label: () => 'Tez orada uchadi', icon: Plane, className: 'bg-surface text-primary' },
  cheapest: { label: () => 'Eng qulay narx', icon: Tag, className: 'bg-primary-tint text-primary-dark' },
  ramadan: { label: () => 'Ramazon umrasi', icon: Moon, className: 'bg-surface text-primary' },
  premium: { label: () => 'Premium', icon: Crown, className: 'bg-sand text-sand-on' },
}

const AUTOPLAY_MS = 4000
const PAUSE_AFTER_TOUCH_MS = 6000

export function FeaturedCarousel({ items }: { items: Featured[] }) {
  const track = useRef<HTMLDivElement>(null)
  const [active, setActive] = useState(0)
  const activeRef = useRef(0)
  const pausedUntil = useRef(0)

  // Faol slaydni scroll holatidan aniqlaymiz
  const onScroll = () => {
    const el = track.current
    if (!el || !el.firstElementChild) return
    const step = (el.firstElementChild as HTMLElement).offsetWidth + 12
    activeRef.current = Math.min(items.length - 1, Math.round(el.scrollLeft / step))
    setActive(activeRef.current)
  }

  const goTo = (i: number) => {
    const el = track.current
    const first = el?.firstElementChild as HTMLElement | null
    if (!el || !first) return
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    // iOS'da scroll-snap dasturiy silliq surishni to'xtatib qo'yadi — surish vaqtida o'chirib turamiz
    el.style.scrollSnapType = 'none'
    el.scrollTo({ left: i * (first.offsetWidth + 12), behavior: reduced ? 'auto' : 'smooth' })
    window.setTimeout(() => (el.style.scrollSnapType = ''), 700)
  }

  useEffect(() => {
    if (items.length < 2) return
    const id = window.setInterval(() => {
      if (Date.now() < pausedUntil.current || document.hidden) return
      goTo((activeRef.current + 1) % items.length)
    }, AUTOPLAY_MS)
    return () => window.clearInterval(id)
  }, [items.length])

  if (items.length === 0) return null
  const pause = () => (pausedUntil.current = Date.now() + PAUSE_AFTER_TOUCH_MS)

  return (
    <section aria-label="Eng yaxshi takliflar" className="pb-[14px]">
      <div
        ref={track}
        onScroll={onScroll}
        onPointerDown={pause}
        onTouchStart={pause}
        className="no-scrollbar relative flex snap-x snap-mandatory scroll-px-screen gap-3 overflow-x-auto px-screen"
      >
        {items.map((f, i) => (
          <Slide key={f.pkg.id} item={f} index={i} total={items.length} single={items.length === 1} />
        ))}
      </div>
      {items.length > 1 && (
        <div className="mt-2.5 flex justify-center gap-1.5" aria-hidden>
          {items.map((f, i) => (
            <button
              key={f.pkg.id}
              type="button"
              tabIndex={-1}
              onClick={() => {
                pause()
                goTo(i)
              }}
              className={cn('h-1.5 rounded-full transition-all duration-300', i === active ? 'w-5 bg-primary' : 'w-1.5 bg-line')}
            />
          ))}
        </div>
      )}
    </section>
  )
}

function Slide({ item, index, total, single }: { item: Featured; index: number; total: number; single: boolean }) {
  const { pkg, group, price, kind } = item
  const badge = BADGE[kind]
  const Icon = badge.icon
  // Ro'yxatdagi kartochka bilan bir xil ko'rinmasligi uchun ikkinchi rasm (bo'lsa)
  const photo = pkg.photos[1] ?? pkg.photos[0]
  const nights = nightsText(pkg)

  return (
    <Link
      to={`/packages/${pkg.id}?group=${group.id}`}
      onClick={() => haptic('light')}
      aria-label={`${badge.label(item)}: ${pkg.name}, ${index + 1} / ${total}`}
      className={cn(
        'relative block h-[212px] shrink-0 snap-start overflow-hidden rounded-card-lg bg-primary shadow-card active:scale-[0.98] transition-transform',
        single ? 'w-full' : 'w-[86%]',
      )}
    >
      {photo ? (
        <img src={photoUrl(photo)} alt="" loading={index === 0 ? 'eager' : 'lazy'} className="absolute inset-0 h-full w-full object-cover" />
      ) : (
        <div className="absolute inset-0 bg-gradient-to-br from-primary to-primary-dark">
          <img src="/logo.png" alt="" className="absolute -right-6 -top-6 h-40 w-40 rounded-full opacity-15" />
        </div>
      )}
      <div className="absolute inset-0 bg-gradient-to-t from-ink/90 via-ink/45 to-ink/5" />

      <span className={cn('absolute left-3 top-3 inline-flex items-center gap-1.5 rounded-full px-2.5 py-1.5 text-[13px] font-extrabold', badge.className)}>
        <Icon size={14} strokeWidth={2.4} aria-hidden />
        {badge.label(item)}
      </span>

      <div className="absolute inset-x-0 bottom-0 flex flex-col gap-2 p-4 text-white">
        <div className="flex flex-col gap-1">
          <h2 className="m-0 text-[22px] font-extrabold leading-tight tracking-[-0.3px]">{pkg.name}</h2>
          <span className="inline-flex flex-wrap items-center gap-x-1.5 text-[14px] text-white/85">
            <CalendarDays size={15} strokeWidth={2} aria-hidden />
            {dateRange(group.departure_date, group.return_date, true)}
            {nights && (
              <>
                <span aria-hidden className="text-sand">•</span>
                {nights}
              </>
            )}
          </span>
        </div>
        <div className="flex items-end justify-between gap-3">
          {price !== null ? (
            <span className="flex items-baseline gap-1 whitespace-nowrap">
              <span className="text-[min(24px,6.4vw)] font-extrabold">{money(price, pkg.currency)}</span>
              {priceVaries(pkg, group) && <span className="text-[14px] text-white/75">dan</span>}
            </span>
          ) : (
            <span />
          )}
          <span className="inline-flex h-10 shrink-0 items-center gap-1 rounded-btn bg-surface px-3.5 text-[15px] font-extrabold text-primary-dark">
            Batafsil
            <ChevronRight size={16} strokeWidth={2.4} aria-hidden />
          </span>
        </div>
      </div>
    </Link>
  )
}
