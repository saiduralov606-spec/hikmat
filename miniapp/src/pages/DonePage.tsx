import { Check } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { buttonClass } from '../components/Button'
import { Card } from '../components/Card'
import { MainAction } from '../components/MainAction'
import { PaymentInfoCard } from '../components/PaymentInfoCard'
import { ErrorState, Skeleton } from '../components/States'
import { ApiError } from '../lib/api'
import { authApi } from '../lib/auth'
import { cn } from '../lib/cn'
import { dateTime, money } from '../lib/format'
import { ROOM_LABEL } from '../lib/packages'
import { QUOTE_GUEST } from '../lib/quotes'
import type { Booking } from '../lib/types'
import type { DoneState } from './BookPage'

/** Bron qabul qilindi: bron kodi va keyingi qadamlar (rejadagi 11-bo'lim, Mini App 4-ekran). */
export function DonePage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const passed = useLocation().state as DoneState | null
  const [booking, setBooking] = useState<Booking | null>(passed?.booking ?? null)
  const [error, setError] = useState<string | null>(null)

  const load = () => {
    setError(null)
    authApi<Booking>(`/me/bookings/${id}`)
      .then(setBooking)
      .catch((e) => setError(e instanceof ApiError ? e.message : 'Xatolik yuz berdi'))
  }
  // Sahifa qayta yuklansa (state yo'qoladi) — bron backenddan olinadi
  useEffect(() => {
    if (!booking) load()
    window.scrollTo(0, 0)
  }, [])

  if (error) {
    return (
      <div className="mx-auto max-w-[480px] px-screen pt-6">
        <ErrorState message={error} onRetry={load} />
      </div>
    )
  }
  if (!booking) {
    return (
      <div className="mx-auto flex max-w-[480px] flex-col items-center gap-4 px-screen pt-10" aria-hidden>
        <Skeleton className="h-16 w-16 rounded-full" />
        <Skeleton className="h-7 w-2/3" />
        <Skeleton className="h-40 w-full rounded-card" />
      </div>
    )
  }

  const cur = booking.currency
  const steps = [
    "Menejer siz bilan bog'lanib, to'lov tartibini tushuntiradi.",
    booking.hold_until
      ? `${dateTime(booking.hold_until)} gacha oldindan to'lov qiling${passed?.prepay ? ` (${money(passed.prepay, cur)})` : ''}. Aks holda joy bo'shatiladi.`
      : "Oldindan to'lovni menejer aytgan muddatda qiling.",
    "Har bir yo'lovchining pasporti va fotosuratini «Mening safarim» bo'limida yuklaysiz.",
  ]

  return (
    <div className="mx-auto flex max-w-[480px] flex-col gap-5 px-screen pb-5 pt-8">
      <div className="flex flex-col items-center gap-2 text-center">
        <span className="flex h-16 w-16 items-center justify-center rounded-full bg-primary-tint text-primary">
          <Check size={32} strokeWidth={2.6} aria-hidden />
        </span>
        <h1 className="m-0 mt-1 text-2xl font-extrabold tracking-[-0.4px]">Bron qabul qilindi</h1>
        <p className="m-0 max-w-[300px] text-[15px] font-bold italic leading-[1.4] text-primary-dark">
          <span aria-hidden className="not-italic text-sand">“</span>
          {QUOTE_GUEST}
          <span aria-hidden className="not-italic text-sand">”</span>
        </p>
        {booking.code && (
          <p className="m-0 text-[15px] text-ink-muted">
            Bron kodi: <span className="rounded-chip bg-surface px-2 py-1 text-[15px] font-extrabold text-ink">{booking.code}</span>
          </p>
        )}
      </div>

      <Card className="flex flex-col">
        {passed?.packageName && <p className="m-0 pb-2 text-base font-extrabold">{passed.packageName}</p>}
        <Row label="Yo'lovchilar">{booking.passengers_count} kishi</Row>
        <Row label="Xona">{ROOM_LABEL[booking.room_type]}</Row>
        <Row label="Jami">
          <span className="font-extrabold">{money(booking.total_price, cur)}</span>
        </Row>
      </Card>

      <PaymentInfoCard amountText={passed?.prepay ? `${money(passed.prepay, cur)} (oldindan to'lov)` : undefined} />

      <section className="flex flex-col gap-2.5" aria-labelledby="next-title">
        <h2 id="next-title" className="m-0 text-base font-extrabold">
          Keyingi qadamlar
        </h2>
        <ol className="m-0 flex list-none flex-col gap-3 rounded-card bg-surface p-4">
          {steps.map((s, i) => (
            <li key={i} className="flex gap-3 text-[15px] leading-[1.45]">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-primary-tint text-[13px] font-extrabold text-primary-dark">{i + 1}</span>
              <span>{s}</span>
            </li>
          ))}
        </ol>
      </section>

      <Link to="/" replace className={buttonClass('tonal', 'md', true)}>
        Bosh sahifaga
      </Link>

      <MainAction text="Mening safarim" onClick={() => navigate(`/trip?b=${booking.id}`, { replace: true })} />
    </div>
  )
}

function Row({ label, children, className }: { label: string; children: ReactNode; className?: string }) {
  return (
    <div className={cn('flex items-center justify-between gap-3 border-t border-line-soft py-2.5 text-[15px] first:border-t-0', className)}>
      <span className="text-ink-muted">{label}</span>
      <span className="text-right">{children}</span>
    </div>
  )
}
