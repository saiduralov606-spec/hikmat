import { ChevronDown, ChevronRight, FileText, Phone, Send } from 'lucide-react'
import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { AlertRow } from '../components/AlertRow'
import { buttonClass } from '../components/Button'
import { Card, CardTitle } from '../components/Card'
import { FilterChip } from '../components/Chip'
import { MainAction } from '../components/MainAction'
import { PaymentInfoCard } from '../components/PaymentInfoCard'
import { ProgressBar } from '../components/ProgressBar'
import { QuoteCard } from '../components/QuoteCard'
import { EmptyState, ErrorState, Skeleton } from '../components/States'
import { QUOTE_LONGING } from '../lib/quotes'
import { Timeline } from '../components/Timeline'
import { ApiError, useApi } from '../lib/api'
import { authApi, useSession } from '../lib/auth'
import { cn } from '../lib/cn'
import { dateTime, day, money } from '../lib/format'
import { prepayment } from '../lib/packages'
import { DOC_LABEL, daysUntil, docsCount, isFinished, pickBooking, rejectedDocs, splitFlight, tripSteps } from '../lib/trip'
import type { BookingListItem, BookingRules, ClientPayment, Trip } from '../lib/types'

/** Mening safarim — docs/design/screens/Safar.png */

export function TripPage() {
  const session = useSession()
  return (
    <div className="mx-auto max-w-[480px]">
      {session.state.kind === 'ready' ? (
        <TripLoader />
      ) : (
        <>
          <Header />
          <div className="flex flex-col gap-[14px] px-screen pb-4">
            {session.state.kind === 'loading' ? (
              <TripSkeleton />
            ) : session.state.kind === 'error' ? (
              <ErrorState message={session.state.message} onRetry={session.retry} />
            ) : session.state.kind === 'no_telegram' ? (
              <Gate icon={<Send size={22} strokeWidth={2} aria-hidden />} title="Safaringiz Telegram ichida ko'rinadi">
                Ilovani botdagi «Ilova» tugmasi orqali oching.
              </Gate>
            ) : session.state.kind === 'linking' ? (
              <TripSkeleton />
            ) : (
              <>
                <Gate icon={<Phone size={22} strokeWidth={2} aria-hidden />} title="Telefon raqamingizni ulashing">
                  {session.state.kind === 'contact_unsupported'
                    ? 'Botga qayting, /start bosing va raqamingizni yuboring. Keyin ilovani qayta oching.'
                    : "Ofisda yoki agent orqali qilingan bronlaringiz ham shu raqam orqali shu yerda ko'rinadi."}
                </Gate>
                {session.state.kind === 'contact' && <MainAction text="Raqamni ulashish" onClick={session.shareContact} />}
              </>
            )}
          </div>
        </>
      )}
    </div>
  )
}

function Header({ code }: { code?: string | null }) {
  return (
    <header className="flex items-center justify-between gap-3 px-screen pb-3 pt-[18px]">
      <div className="flex min-w-0 flex-col gap-0.5">
        <h1 className="m-0 text-[22px] font-extrabold tracking-[-0.3px]">Mening safarim</h1>
        {code && <span className="text-[14px] text-ink-muted">Bron kodi: {code}</span>}
      </div>
      <img src="/logo.png" alt="Hikmat Travel logotipi" className="h-[52px] w-[52px] shrink-0 rounded-full object-cover shadow-card" />
    </header>
  )
}

function Gate({ icon, title, children }: { icon: ReactNode; title: string; children: ReactNode }) {
  return (
    <Card className="flex gap-3" role="status">
      <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-primary-tint text-primary">{icon}</span>
      <div className="flex min-w-0 flex-col gap-1">
        <p className="m-0 text-[15px] font-extrabold">{title}</p>
        <p className="m-0 text-[14px] leading-[1.45] text-ink-muted">{children}</p>
      </div>
    </Card>
  )
}

/** Bronlar ro'yxati → tanlangan bronning to'liq ma'lumoti. */
function TripLoader() {
  const [params, setParams] = useSearchParams()
  const [items, setItems] = useState<BookingListItem[] | null>(null)
  const [trip, setTrip] = useState<Trip | null>(null)
  const [error, setError] = useState<string | null>(null)
  const rules = useApi<BookingRules>('/public/booking-rules')

  const load = useCallback(async () => {
    setError(null)
    try {
      const list = await authApi<BookingListItem[]>('/me/bookings')
      setItems(list)
      const wanted = list.find((b) => String(b.id) === params.get('b')) ?? pickBooking(list)
      setTrip(wanted ? await authApi<Trip>(`/me/bookings/${wanted.id}`) : null)
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Xatolik yuz berdi')
    }
  }, [params])

  useEffect(() => {
    void load()
  }, [load])

  if (error) {
    return (
      <>
        <Header />
        <div className="px-screen">
          <ErrorState message={error} onRetry={load} />
        </div>
      </>
    )
  }
  if (!items || (items.length > 0 && !trip)) {
    return (
      <>
        <Header />
        <div className="flex flex-col gap-[14px] px-screen">
          <TripSkeleton />
        </div>
      </>
    )
  }
  if (!trip) {
    return (
      <>
        <Header />
        <div className="flex flex-col gap-4 px-screen">
          <QuoteCard text={QUOTE_LONGING} />
          <EmptyState title="Sizda hali bron yo'q">Paketni tanlab, bir necha daqiqada bron qilishingiz mumkin.</EmptyState>
          <Link to="/" className={buttonClass('primary', 'md', true)}>
            Paketlarni ko'rish
          </Link>
        </div>
      </>
    )
  }

  // Bir nechta bron bo'lsa — kod bo'yicha almashtirish (faol bronlar oldinda)
  const others = items.length > 1 ? [...items].sort((a, b) => Number(isFinished(a.status)) - Number(isFinished(b.status))) : []
  return (
    <>
      <Header code={trip.code} />
      {others.length > 0 && (
        <div className="no-scrollbar relative flex gap-2 overflow-x-auto px-screen pb-[14px]" role="group" aria-label="Bronlarim">
          {others.map((b) => (
            <FilterChip
              key={b.id}
              active={b.id === trip.id}
              onClick={() => {
                setTrip(null)
                setParams({ b: String(b.id) }, { replace: true })
              }}
            >
              {b.code ?? `#${b.id}`}
              {isFinished(b.status) && <span className="sr-only"> (yakunlangan)</span>}
            </FilterChip>
          ))}
        </div>
      )}
      <TripView trip={trip} rules={rules.data} />
    </>
  )
}

function TripView({ trip: t, rules }: { trip: Trip; rules?: BookingRules }) {
  const cur = t.currency
  const total = Number(t.total_price)
  const paid = Number(t.paid_amount)
  const balance = Number(t.balance)
  const days = daysUntil(t.departure_date)
  const rejected = rejectedDocs(t)
  const cancelled = t.status === 'cancelled'
  const prepayLeft = rules && t.status === 'new' ? Math.max(0, prepayment(rules, total, t.passengers_count) - paid) : null
  const flight = splitFlight(t.flight_info)
  const nights = [t.nights_makkah > 0 && `Makka ${t.nights_makkah}`, t.nights_madinah > 0 && `Madina ${t.nights_madinah}`].filter(Boolean).join(' · ')

  return (
    <main className="flex flex-col gap-[14px] px-screen pb-4">
      <Card variant="hero" padding="none" className="flex flex-col gap-3 p-[18px]">
        <div className="flex items-start justify-between gap-3">
          <div className="flex min-w-0 flex-col gap-1">
            <span className="text-lg font-extrabold">{t.package_name}</span>
            <span className="text-[14px] text-primary-onDark">
              {day(t.departure_date)}
              {flight.route ? ` · ${flight.route}` : ` – ${day(t.return_date)}`}
            </span>
          </div>
          {!cancelled && t.status !== 'completed' && (
            <div className="flex shrink-0 flex-col items-center rounded-input bg-sand px-2.5 py-2 text-sand-on">
              {t.status === 'traveling' || days <= 0 ? (
                <span className="text-[14px] font-extrabold leading-none">Safarda</span>
              ) : (
                <>
                  <span className="text-xl font-extrabold leading-none">{days}</span>
                  <span className="text-[12px] font-bold">kun qoldi</span>
                </>
              )}
            </div>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          <span className="rounded-[10px] bg-white/[0.14] px-2.5 py-1.5 text-[13px] font-semibold">{t.passengers_count} yo'lovchi</span>
          {nights && <span className="rounded-[10px] bg-white/[0.14] px-2.5 py-1.5 text-[13px] font-semibold">{nights}</span>}
          {flight.extra && <span className="rounded-[10px] bg-white/[0.14] px-2.5 py-1.5 text-[13px] font-semibold">{flight.extra}</span>}
        </div>
      </Card>

      {cancelled && <AlertRow tone="danger" title="Bron bekor qilingan" sub={t.cancel_reason ?? undefined} />}
      {!cancelled && t.status === 'new' && t.hold_until && (
        <AlertRow
          title={prepayLeft ? `Oldindan to'lov: ${money(prepayLeft, cur)}` : "Oldindan to'lov kutilmoqda"}
          sub={`${dateTime(t.hold_until)} gacha. Aks holda joy bo'shatiladi.`}
        />
      )}
      {!cancelled && rejected.length > 0 && (
        <AlertRow
          title={`${rejected.length} ta hujjatni qayta yuklang`}
          sub={rejected
            .slice(0, 2)
            .map((r) => `${r.name} — ${DOC_LABEL[r.type]}${r.reason ? `: ${r.reason}` : ''}`)
            .join('; ')}
          action={
            <Link to={`/trip/${t.id}/documents`} className="inline-flex h-10 shrink-0 items-center rounded-input bg-warn px-[14px] text-[14px] font-bold text-white">
              Yuklash
            </Link>
          }
        />
      )}

      {!(cancelled && paid <= 0) && (
        <PaymentCard total={total} paid={paid} balance={balance} currency={cur} due={t.payment_due_date} payments={t.payments} cancelled={cancelled} />
      )}

      {!cancelled && balance > 0 && (
        <PaymentInfoCard amountText={money(prepayLeft ? prepayLeft : balance, cur) + (prepayLeft ? " (oldindan to'lov)" : '')} />
      )}

      {!isFinished(t.status) && <DocsLink trip={t} />}

      {!cancelled && (
        <Card className="flex flex-col rounded-[18px]">
          <CardTitle className="mb-3">Safar holati</CardTitle>
          <Timeline steps={tripSteps(t)} />
        </Card>
      )}
    </main>
  )
}

function PaymentCard(props: {
  total: number
  paid: number
  balance: number
  currency: string
  due: string
  payments: ClientPayment[]
  cancelled: boolean
}) {
  const { total, paid, balance, currency: cur, due, payments, cancelled } = props
  const [open, setOpen] = useState(false)
  const full = balance <= 0
  return (
    <Card className="flex flex-col gap-3 rounded-[18px]">
      <div className="flex items-baseline justify-between gap-3">
        <CardTitle>To'lov</CardTitle>
        <span className="text-[14px] text-ink-muted">Jami {money(total, cur)}</span>
      </div>
      {!cancelled && <ProgressBar value={paid} max={total} size="lg" label={`To'langan: ${total > 0 ? Math.round((paid / total) * 100) : 0}%`} />}
      <div className="grid grid-cols-2 gap-2.5">
        <div className="flex flex-col gap-0.5">
          <span className="text-[13px] text-ink-muted">To'langan</span>
          <span className="text-lg font-extrabold text-primary">{money(paid, cur)}</span>
        </div>
        {!cancelled && <div className="flex flex-col gap-0.5">
          <span className="text-[13px] text-ink-muted">Qoldiq</span>
          <span className={cn('text-lg font-extrabold', full ? 'text-primary-dark' : 'text-ink')}>{money(Math.max(0, balance), cur)}</span>
        </div>}
      </div>
      {cancelled ? (
        <span className="text-[14px] text-ink-muted">Bron bekor qilingan. Pulni qaytarish bo'yicha ofis bilan bog'laning.</span>
      ) : (
        <span className="text-[14px] text-ink-muted">{full ? "To'liq to'langan. Rahmat!" : `To'liq to'lov muddati: ${day(due)}`}</span>
      )}
      {payments.length > 0 && (
        <>
          <button
            type="button"
            aria-expanded={open}
            onClick={() => setOpen((v) => !v)}
            className="-mb-2 flex min-h-11 items-center justify-between border-t border-line-soft text-left text-[14px] font-bold text-primary"
          >
            To'lovlar tarixi ({payments.length})
            <ChevronDown size={18} strokeWidth={2.4} aria-hidden className={cn('transition', open && 'rotate-180')} />
          </button>
          {open && (
            <ul className="m-0 flex list-none flex-col p-0">
              {payments.map((p) => (
                <li key={p.id} className="flex items-center justify-between gap-3 border-t border-line-soft py-2.5 text-[15px] first:border-t-0">
                  <span className="flex min-w-0 flex-col">
                    <span className="font-semibold">{p.kind === 'refund' ? 'Qaytarildi' : METHOD[p.method]}</span>
                    <span className="text-[13px] text-ink-muted">{dateTime(p.confirmed_at ?? p.created_at)}</span>
                  </span>
                  <span className={cn('shrink-0 font-bold', p.kind === 'refund' && 'text-warn')}>
                    {money(p.kind === 'refund' ? -Number(p.booking_amount) : p.booking_amount, cur)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </Card>
  )
}

/** "Yo'lovchilar va hujjatlar — 2 / 6 qabul qilindi" → hujjatlar sahifasi. */
function DocsLink({ trip }: { trip: Trip }) {
  const { accepted, pending, needed } = docsCount(trip)
  return (
    <Link
      to={`/trip/${trip.id}/documents`}
      className="flex min-h-[60px] items-center gap-3 rounded-[18px] bg-surface px-4 py-3 transition active:bg-surface-muted"
    >
      <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-input bg-primary-tint text-primary">
        <FileText size={20} strokeWidth={2} aria-hidden />
      </span>
      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="text-[15px] font-extrabold">Yo'lovchilar va hujjatlar</span>
        <span className="text-[14px] text-ink-muted">
          {accepted >= needed
            ? 'Hamma hujjatlar qabul qilindi'
            : `${needed} ta hujjatdan ${accepted} tasi qabul qilindi${pending ? `, ${pending} tasi tekshirilmoqda` : ''}`}
        </span>
      </span>
      <ChevronRight size={20} strokeWidth={2.4} aria-hidden className="shrink-0 text-ink-muted" />
    </Link>
  )
}

const METHOD: Record<ClientPayment['method'], string> = {
  cash: 'Naqd',
  card: 'Karta',
  transfer: "O'tkazma",
  click: 'Click',
  payme: 'Payme',
}

function TripSkeleton() {
  return (
    <div className="flex flex-col gap-[14px]" aria-hidden>
      <Skeleton className="h-[122px] rounded-card-lg" />
      <Skeleton className="h-[148px] rounded-[18px]" />
      <Skeleton className="h-[260px] rounded-[18px]" />
    </div>
  )
}
