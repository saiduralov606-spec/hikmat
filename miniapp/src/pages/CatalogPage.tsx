import { ScriptToggle } from '../components/ScriptToggle'
import { UzsHint } from '../components/UzsHint'
import { CalendarDays, Check, ChevronRight, MapPin, Phone } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { buttonClass } from '../components/Button'
import { Card } from '../components/Card'
import { FeaturedCarousel } from '../components/FeaturedCarousel'
import { Chip, FilterChip, type ChipTone } from '../components/Chip'
import { ContactBlock } from '../components/ContactBlock'
import { Photo } from '../components/Photo'
import { QuoteCard } from '../components/QuoteCard'
import { StoryLogo } from '../components/StoryLogo'
import { EmptyState, ErrorState, Skeleton } from '../components/States'
import { useApi } from '../lib/api'
import { dateRange, isRamadan, monthName, money } from '../lib/format'
import { bookable, haramDistance, nearestGroup, nightsText, packagePrice, pickFeatured, priceVaries } from '../lib/packages'
import { quoteOfDay } from '../lib/quotes'
import { haptic } from '../lib/telegram'
import type { Contacts, PublicGroup, PublicPackage } from '../lib/types'

/** Paketlar katalogi — docs/design/screens/Main.png */

type Filter = { key: string; label: string; match: (g: PublicGroup) => boolean }

const ALL: Filter = { key: 'all', label: 'Barchasi', match: () => true }

/** Filtrlar guruhlarning ketish oylaridan yig'iladi; Ramazonga to'g'ri kelsa — "Ramazon" ham. */
function buildFilters(packages: PublicPackage[]): Filter[] {
  const groups = packages.flatMap((p) => p.groups)
  const months = [...new Set(groups.map((g) => g.departure_date.slice(0, 7)))].sort()
  const names = months.map((ym) => monthName(Number(ym.slice(5, 7))))
  const filters = months.map((ym, i) => ({
    key: ym,
    // Ikki yilning bir oyi bo'lsa ("Yanvar" ikki marta) — yil qo'shiladi
    label: names.indexOf(names[i]) !== names.lastIndexOf(names[i]) ? `${names[i]} ${ym.slice(0, 4)}` : names[i],
    match: (g: PublicGroup) => g.departure_date.startsWith(ym),
  }))
  if (groups.some((g) => isRamadan(g.departure_date))) {
    filters.push({ key: 'ramadan', label: 'Ramazon', match: (g) => isRamadan(g.departure_date) })
  }
  return [ALL, ...filters]
}

export function CatalogPage() {
  const { data, error, reload } = useApi<PublicPackage[]>('/public/packages')
  const [filterKey, setFilterKey] = useState('all')

  const filters = useMemo(() => buildFilters(data ?? []), [data])
  // Paket 3 tadan kam bo'lsa karusel ro'yxatni takrorlab qo'yadi — ko'rsatilmaydi
  const featured = useMemo(() => ((data?.length ?? 0) >= 3 ? pickFeatured(data ?? [], isRamadan) : []), [data])
  const filter = filters.find((f) => f.key === filterKey) ?? ALL

  const items = useMemo(
    () =>
      (data ?? [])
        .map((p) => ({ p, groups: p.groups.filter(filter.match) }))
        // Oy tanlanganda shu oyda sanasi yo'q paket ko'rinmaydi
        .filter(({ groups }) => filter === ALL || groups.length > 0),
    [data, filter],
  )

  return (
    <div className="mx-auto max-w-[480px]">
      <header className="flex items-center gap-3.5 px-screen pb-3 pt-[18px]">
        <StoryLogo />
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <span data-latin className="whitespace-nowrap text-[min(23px,6.1vw)] font-extrabold leading-tight tracking-[-0.4px]">Hikmat Travel</span>
          <span className="text-[15px] font-semibold text-sand-dark">Umra ziyoratlari</span>
        </div>
        <HeaderCall />
      </header>

      <div className="flex items-start justify-between gap-2.5 px-screen pb-[14px] pt-1.5">
        <div className="flex min-w-0 flex-col gap-1">
          <h1 className="m-0 whitespace-nowrap text-[min(24px,6.3vw)] font-extrabold tracking-[-0.4px]">Assalomu alaykum!</h1>
          <p className="m-0 text-[15px] text-ink-muted">Sizga mos Umra paketini tanlang</p>
        </div>
        <ScriptToggle compact className="mt-0.5" />
      </div>

      {!data && !error ? (
        <div className="px-screen pb-[14px]" aria-hidden>
          <Skeleton className="h-[212px] w-full rounded-card-lg" />
        </div>
      ) : (
        <FeaturedCarousel items={featured} />
      )}

      {filters.length > 1 && (
        <div className="no-scrollbar relative flex gap-2 overflow-x-auto px-screen pb-[14px]" role="group" aria-label="Oy bo'yicha saralash">
          {filters.map((f) => (
            <FilterChip key={f.key} active={f.key === filter.key} onClick={() => setFilterKey(f.key)}>
              {f.label}
            </FilterChip>
          ))}
        </div>
      )}

      <main className="flex flex-col gap-4 px-screen pb-4">
        {error && !data ? (
          <ErrorState message={error.message} onRetry={reload} />
        ) : !data ? (
          <>
            <CardSkeleton />
            <CardSkeleton />
          </>
        ) : items.length === 0 ? (
          <EmptyState title="Hozircha ochiq paket yo'q">Yangi sanalar tez orada e'lon qilinadi.</EmptyState>
        ) : (
          items.map(({ p, groups }, i) => <PackageCard key={p.id} pkg={p} groups={groups} index={i} filtered={filter !== ALL} />)
        )}
        {data && <QuoteCard text={quoteOfDay()} className="mt-2" />}
        {data && <ContactBlock className="mt-6" />}
      </main>
    </div>
  )
}

/** Sarlavhadagi tugma: bitta bosishda ofisga qo'ng'iroq (raqam bo'lmasa — Yordam sahifasi). */
function HeaderCall() {
  const { data } = useApi<Contacts>('/public/contacts')
  const phone = data?.phones?.[0] ?? data?.phone
  const cls = 'inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-primary text-white shadow-card active:scale-95 transition-transform'
  if (!phone)
    return (
      <Link to="/help" aria-label="Yordam" onClick={() => haptic('light')} className={cls}>
        <Phone size={19} strokeWidth={2.2} aria-hidden />
      </Link>
    )
  return (
    <a href={`tel:${phone.replace(/[^\d+]/g, '')}`} aria-label={`Qo'ng'iroq qilish: ${phone}`} onClick={() => haptic('light')} className={cls}>
      <Phone size={19} strokeWidth={2.2} className="fill-white/20" aria-hidden />
    </a>
  )
}

function seatsChip(g: PublicGroup): [string, ChipTone] | null {
  if (!bookable(g)) return ['Joy qolmadi', 'muted']
  if (g.free_seats <= 3) return [`Oxirgi ${g.free_seats} joy`, 'warn']
  if (g.free_seats <= 15) return [`${g.free_seats} ta joy qoldi`, 'white']
  return null
}

function PackageCard({ pkg, groups, index, filtered }: { pkg: PublicPackage; groups: PublicGroup[]; index: number; filtered: boolean }) {
  const g = nearestGroup(groups)
  const price = packagePrice(pkg, g)
  const chip = g ? seatsChip(g) : null
  const nights = nightsText(pkg)
  // Oy tanlangan bo'lsa paket sahifasida aynan shu sana tanlangan holda ochiladi
  const to = filtered && g ? `/packages/${pkg.id}?group=${g.id}` : `/packages/${pkg.id}`

  return (
    <Card as="article" variant="raised" padding="none">
      <div className="relative">
        <Photo src={pkg.photos[0]} alt={pkg.name} tone={index % 2 ? 'green' : 'sand'} className="aspect-[350/150]" />
        {chip && (
          <Chip tone={chip[1]} className="absolute left-3 top-3 rounded-input px-2.5 py-1.5">
            {chip[0]}
          </Chip>
        )}
      </div>
      <div className="flex flex-col gap-2.5 px-4 pb-4 pt-[14px]">
        <div className="flex flex-col gap-1">
          <h2 className="m-0 text-lg font-extrabold">{pkg.name}</h2>
          {/* Tor ekranda qator bo'laklar bo'yicha o'tadi: "•" doim kechalar bilan birga */}
          <div className="flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-[14px] text-ink-muted">
            <span className="inline-flex items-center gap-1.5 whitespace-nowrap">
              <CalendarDays size={16} strokeWidth={2} aria-hidden className="shrink-0" />
              {g ? dateRange(g.departure_date, g.return_date, true) : 'Sanalar tez orada'}
            </span>
            {nights && (
              <span className="inline-flex items-center gap-1.5 whitespace-nowrap">
                <span aria-hidden className="text-sand">•</span>
                {nights}
              </span>
            )}
          </div>
          <Highlights pkg={pkg} />
        </div>
        <div className="flex items-center justify-between gap-3">
          <div className="flex min-w-0 flex-col">
            {price !== null && (
              <>
                <span className="flex items-baseline gap-1">
                  <span className="text-xl font-extrabold text-primary">{money(price, pkg.currency)}</span>
                  <span className="text-[15px] text-ink-muted">{priceVaries(pkg, g) ? 'dan / kishi' : '/ kishi'}</span>
                </span>
                <UzsHint amount={price} currency={pkg.currency} className="text-[14px]" />
              </>
            )}
          </div>
          <Link to={to} onClick={() => haptic('light')} className={buttonClass('tonal')} aria-label={`${pkg.name} — batafsil`}>
            Batafsil
            <ChevronRight size={16} strokeWidth={2.4} aria-hidden />
          </Link>
        </div>
      </div>
    </Card>
  )
}

/** Tanlash uchun eng muhimi: Haramgacha masofa va narxga nima kiradi. */
function Highlights({ pkg }: { pkg: PublicPackage }) {
  const dist = haramDistance(pkg)
  const inc = pkg.includes.slice(0, 2)
  const more = pkg.includes.length - inc.length
  if (!dist && inc.length === 0) return null
  return (
    <div className="flex flex-wrap gap-1.5">
      {dist && (
        <span className="inline-flex items-center gap-1 rounded-chip bg-primary-tint px-2 py-1 text-[13px] font-bold text-primary-dark">
          <MapPin size={13} strokeWidth={2.4} aria-hidden />
          {dist}
        </span>
      )}
      {inc.length > 0 && (
        <span className="inline-flex items-center gap-1 rounded-chip bg-neutral-bg px-2 py-1 text-[13px] font-bold text-ink-2">
          <Check size={13} strokeWidth={2.8} className="text-primary" aria-hidden />
          {inc.join(' · ')}
          {more > 0 && <span className="text-ink-muted"> +{more}</span>}
        </span>
      )}
    </div>
  )
}

function CardSkeleton() {
  return (
    <Card as="article" variant="raised" padding="none" aria-hidden>
      <Skeleton className="aspect-[350/150] rounded-none" />
      <div className="flex flex-col gap-3 px-4 pb-4 pt-[14px]">
        <Skeleton className="h-5 w-1/2" />
        <Skeleton className="h-4 w-3/4" />
        <div className="flex items-center justify-between">
          <Skeleton className="h-6 w-24" />
          <Skeleton className="h-11 w-28 rounded-btn" />
        </div>
      </div>
    </Card>
  )
}
