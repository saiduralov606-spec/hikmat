import { Check, MessageCircle, Phone, Share2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { BackAction } from '../components/BackAction'
import { RadioCard } from '../components/Form'
import { MainAction } from '../components/MainAction'
import { Gallery } from '../components/Gallery'
import { UzsHint } from '../components/UzsHint'
import { EmptyState, ErrorState, Skeleton } from '../components/States'
import { cached, useApi } from '../lib/api'
import { cn } from '../lib/cn'
import { dateRange, day, money, seatsText } from '../lib/format'
import { ROOM_LABEL, ROOM_ORDER, bookable, nearestGroup, packagePrice, packageSummary, priceVaries } from '../lib/packages'
import { haptic, openTelegram } from '../lib/telegram'
import { tr } from '../lib/translit'
import type { Contacts, PublicGroup, PublicPackage } from '../lib/types'

/** Paket sahifasi — docs/design/screens/Paket.png */

export function PackagePage() {
  const { id } = useParams()
  // Boshqa paketga o'tilganda holat (tanlangan sana) yangidan boshlanadi
  return <PackageView key={id} id={Number(id)} />
}

function PackageView({ id }: { id: number }) {
  // Katalogdan kelinsa ma'lumot keshda bor — sahifa darhol chiziladi, fonda yangilanadi
  const fromCatalog = cached<PublicPackage[]>('/public/packages')?.find((p) => p.id === id)
  const { data: pkg, error, reload } = useApi<PublicPackage>(Number.isFinite(id) ? `/public/packages/${id}` : null, fromCatalog)

  useEffect(() => {
    window.scrollTo(0, 0)
  }, [])

  if (!pkg) {
    return (
      <div className="mx-auto max-w-[480px]">
        <div className="relative">
          <Skeleton className="h-[230px] rounded-none" />
          <BackAction floating className="absolute left-4 top-[14px]" />
        </div>
        <div className="flex flex-col gap-3 px-screen pt-[22px]">
          {error ? (
            error.status === 404 || !Number.isFinite(id) ? (
              <EmptyState title="Paket topilmadi">
                Bu paket endi sotuvda emas.{' '}
                <Link to="/" replace className="font-bold text-primary">
                  Boshqa paketlarni ko'rish
                </Link>
              </EmptyState>
            ) : (
              <ErrorState message={error.message} onRetry={reload} />
            )
          ) : (
            <>
              <Skeleton className="h-7 w-2/3" />
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-8 w-1/3" />
            </>
          )}
        </div>
      </div>
    )
  }
  return <PackageDetails pkg={pkg} />
}

function PackageDetails({ pkg }: { pkg: PublicPackage }) {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const wanted = pkg.groups.find((g) => String(g.id) === params.get('group') && bookable(g))
  const [pickedId, setPickedId] = useState<number | undefined>(() => (wanted ?? nearestGroup(pkg.groups.filter(bookable)))?.id)

  // Tanlangan sana yangilangan ma'lumotda to'lib qolgan bo'lsa — tanlov olib tashlanadi
  const picked = pkg.groups.find((g) => g.id === pickedId && bookable(g))
  const price = packagePrice(pkg, picked)
  const summary = packageSummary(pkg)
  const hasBookable = pkg.groups.some(bookable)
  const rooms = picked ? ROOM_ORDER.filter((r) => picked.room_prices[r] !== undefined) : []

  return (
    <div className="mx-auto max-w-[480px]">
      <div className="relative">
        <Gallery photos={pkg.photos} alt={pkg.name} className="h-[260px]" />
        <BackAction floating className="absolute left-4 top-[14px]" />
        <ShareButton pkg={pkg} price={price} />
      </div>

      <div className="relative -mt-6 flex flex-col gap-[22px] rounded-t-[24px] bg-bg px-screen pb-6 pt-[22px]">
        <div className="flex flex-col gap-1.5">
          <h1 className="m-0 text-2xl font-extrabold tracking-[-0.4px]">{pkg.name}</h1>
          {summary && <p className="m-0 whitespace-pre-line text-[15px] leading-[1.45] text-ink-muted">{summary}</p>}
          {price !== null && (
            <div className="mt-1 flex flex-col gap-0.5">
              <div className="flex items-baseline gap-1">
                <span className="text-[26px] font-extrabold text-primary">{money(price, pkg.currency)}</span>
                <span className="text-[15px] text-ink-muted">{priceVaries(pkg, picked) ? 'dan / bir kishi uchun' : '/ bir kishi uchun'}</span>
              </div>
              <UzsHint amount={price} currency={pkg.currency} />
            </div>
          )}
        </div>

        <section className="flex flex-col gap-2.5" aria-labelledby="dates-title">
          <h2 id="dates-title" className="m-0 text-base font-extrabold">
            Ketish sanasini tanlang
          </h2>
          {pkg.groups.length === 0 ? (
            <EmptyState title="Hozircha ochiq sana yo'q">Yangi sanalar e'lon qilinganda botga xabar keladi.</EmptyState>
          ) : (
            <div role="radiogroup" aria-labelledby="dates-title" className="flex flex-col gap-2.5">
              {pkg.groups.map((g) => (
                <DateOption key={g.id} group={g} checked={g.id === picked?.id} onPick={() => setPickedId(g.id)} />
              ))}
            </div>
          )}
          {pkg.groups.length > 0 && !hasBookable && (
            <p className="m-0 text-[14px] text-ink-muted">Hamma sanalarda joy tugagan. Menejer sizga boshqa sana taklif qiladi.</p>
          )}
        </section>

        {rooms.length > 0 && picked && (
          <section className="flex flex-col gap-2.5" aria-labelledby="rooms-title">
            <h2 id="rooms-title" className="m-0 text-base font-extrabold">
              Xona turi bo'yicha narx
            </h2>
            <div className="rounded-card bg-surface px-4 py-1">
              {rooms.map((r, i) => (
                <div key={r} className={cn('flex items-center justify-between py-3', i > 0 && 'border-t border-line-soft')}>
                  <span className="text-[15px] font-semibold">{ROOM_LABEL[r]}</span>
                  <span className="text-[15px] font-extrabold">{money(picked.room_prices[r]!, pkg.currency)}</span>
                </div>
              ))}
            </div>
            <p className="m-0 text-[14px] text-ink-muted">Bir kishi uchun. Xona turini bron qilishda tanlaysiz.</p>
          </section>
        )}

        {pkg.includes.length > 0 && (
          <section className="flex flex-col gap-2.5" aria-labelledby="includes-title">
            <h2 id="includes-title" className="m-0 text-base font-extrabold">
              Narxga kiradi
            </h2>
            <ul className="m-0 grid list-none grid-cols-2 gap-x-3 gap-y-2.5 rounded-card bg-surface px-4 py-[14px]">
              {pkg.includes.map((inc) => (
                <li key={inc} className="flex min-w-0 items-center gap-2 text-[15px]">
                  <span className="flex h-[22px] w-[22px] shrink-0 items-center justify-center rounded-full bg-primary-tint text-primary">
                    <Check size={13} strokeWidth={3} aria-hidden />
                  </span>
                  <span className="min-w-0 break-words">{inc}</span>
                </li>
              ))}
            </ul>
          </section>
        )}

        {(pkg.hotel_makkah || pkg.hotel_madinah) && (
          <section className="flex flex-col gap-2.5" aria-labelledby="hotels-title">
            <h2 id="hotels-title" className="m-0 text-base font-extrabold">
              Mehmonxonalar
            </h2>
            <div className="rounded-card bg-surface px-4 py-1">
              {[
                { city: 'Makka', nights: pkg.nights_makkah, hotel: pkg.hotel_makkah },
                { city: 'Madina', nights: pkg.nights_madinah, hotel: pkg.hotel_madinah },
              ]
                .filter((h) => h.hotel)
                .map((h, i) => (
                  <div key={h.city} className={cn('flex flex-col gap-0.5 py-3', i > 0 && 'border-t border-line-soft')}>
                    <span className="text-[14px] text-ink-muted">
                      {h.city}
                      {h.nights > 0 && ` · ${h.nights} kecha`}
                    </span>
                    <span className="text-[15px] font-bold">{h.hotel}</span>
                  </div>
                ))}
            </div>
          </section>
        )}
        <AskManager pkg={pkg} />
      </div>

      <MainAction
        text={picked ? `Bron qilish · ${day(picked.departure_date)}` : hasBookable ? 'Sanani tanlang' : 'Joy qolmadi'}
        disabled={!picked}
        onClick={() => picked && navigate(`/packages/${pkg.id}/book?group=${picked.id}`)}
      />
    </div>
  )
}

/**
 * Paketni ulashish: Telegram'ning "kimga yuborish" oynasi ochiladi. Havola botga olib boradi
 * (/start pk_<id>), bot paket kartasini va "Ilovani ochish" tugmasini ko'rsatadi.
 */
function ShareButton({ pkg, price }: { pkg: PublicPackage; price: number | null }) {
  const { data } = useApi<Contacts>('/public/contacts')
  const bot = data?.bot_username
  if (!bot) return null
  const share = () => {
    haptic('light')
    const link = `https://t.me/${bot}?start=pk_${pkg.id}`
    const text = `${tr(pkg.name)}${price !== null ? ` — ${money(price, pkg.currency)}${tr(' dan')}` : ''}`
    openTelegram(`https://t.me/share/url?url=${encodeURIComponent(link)}&text=${encodeURIComponent(text)}`)
  }
  return (
    <button
      type="button"
      onClick={share}
      className="absolute right-4 top-[14px] inline-flex h-11 items-center gap-1.5 rounded-full bg-surface px-4 text-[15px] font-extrabold text-primary-dark shadow-[0_2px_8px_rgba(30,36,22,0.15)]"
    >
      <Share2 size={18} strokeWidth={2.4} aria-hidden />
      Ulashish
    </button>
  )
}

/** Bron qilishdan oldin savol: qo'ng'iroq yoki botga yozish (Umra — katta qaror, ko'pchilik avval gaplashadi). */
function AskManager({ pkg }: { pkg: PublicPackage }) {
  const { data } = useApi<Contacts>('/public/contacts')
  const phone = data?.phones?.[0] ?? data?.phone
  const bot = data?.bot_username
  if (!phone && !bot) return null
  return (
    <section className="flex flex-col gap-3 rounded-card-lg bg-primary-tint p-4" aria-labelledby="ask-title">
      <div className="flex flex-col gap-0.5">
        <h2 id="ask-title" className="m-0 text-base font-extrabold text-primary-dark">
          Savolingiz bormi?
        </h2>
        <p className="m-0 text-[14px] leading-[1.45] text-ink-2">Menejer «{pkg.name}» paketi bo'yicha hamma narsani tushuntirib beradi.</p>
      </div>
      <div className={cn('grid gap-2.5', phone && bot ? 'grid-cols-2' : 'grid-cols-1')}>
        {phone && (
          <a
            href={`tel:${phone.replace(/[^\d+]/g, '')}`}
            onClick={() => haptic('light')}
            className="inline-flex h-12 items-center justify-center gap-2 rounded-btn bg-primary text-[15px] font-extrabold text-white"
          >
            <Phone size={18} strokeWidth={2.2} aria-hidden />
            Qo'ng'iroq
          </a>
        )}
        {bot && (
          <button
            type="button"
            onClick={() => {
              haptic('light')
              openTelegram(`https://t.me/${bot}`)
            }}
            className="inline-flex h-12 items-center justify-center gap-2 rounded-btn bg-surface text-[15px] font-extrabold text-primary-dark"
          >
            <MessageCircle size={18} strokeWidth={2.2} aria-hidden />
            Yozish
          </button>
        )}
      </div>
    </section>
  )
}

function DateOption({ group: g, checked, onPick }: { group: PublicGroup; checked: boolean; onPick: () => void }) {
  const ok = bookable(g)
  return (
    <RadioCard
      checked={checked}
      disabled={!ok}
      onPick={onPick}
      title={dateRange(g.departure_date, g.return_date)}
      sub={seatsText(g.free_seats, ok)}
    />
  )
}
