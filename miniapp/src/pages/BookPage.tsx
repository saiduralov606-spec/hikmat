import { UzsHint } from '../components/UzsHint'
import { CalendarDays, Loader2, Phone, Send, Users } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ScreenHeader } from '../components/ScreenHeader'
import { Card } from '../components/Card'
import { Field, Input, RadioCard, Stepper, Textarea } from '../components/Form'
import { MainAction } from '../components/MainAction'
import { EmptyState, ErrorState, Skeleton } from '../components/States'
import { ApiError, cached, invalidate, useApi } from '../lib/api'
import { authApi, useSession, type SessionState } from '../lib/auth'
import { dateRange, money, phone } from '../lib/format'
import { ROOM_LABEL, ROOM_ORDER, bookable, groupMinPrice, prepayment } from '../lib/packages'
import { notify } from '../lib/telegram'
import { cn } from '../lib/cn'
import type { Booking, BookingRules, Me, PublicGroup, PublicPackage, RoomType } from '../lib/types'

/** Bron formasi — docs/design/screens/Bron.png (+ xona turi tanlash, rejadagi 4.1). */

export type DoneState = { booking: Booking; packageName: string; prepay: number | null }

export function BookPage() {
  const { id } = useParams()
  const [params] = useSearchParams()
  const pkgId = Number(id)
  const groupId = Number(params.get('group'))
  const fromCatalog = cached<PublicPackage[]>('/public/packages')?.find((p) => p.id === pkgId)
  const pkgQ = useApi<PublicPackage>(Number.isFinite(pkgId) ? `/public/packages/${pkgId}` : null, fromCatalog)
  const rulesQ = useApi<BookingRules>('/public/booking-rules')
  const session = useSession()

  const pkg = pkgQ.data
  const group = pkg?.groups.find((g) => g.id === groupId)

  let body
  if (!pkg) {
    body = pkgQ.error ? <ErrorState message={pkgQ.error.message} onRetry={pkgQ.reload} /> : <FormSkeleton />
  } else if (!group || !bookable(group)) {
    body = (
      <EmptyState title="Bu sanada joy qolmadi">
        <Link to={`/packages/${pkg.id}`} replace className="font-bold text-primary">
          Boshqa sanani tanlang
        </Link>
      </EmptyState>
    )
  } else if (session.state.kind !== 'ready') {
    body = <SessionGate state={session.state} onShare={session.shareContact} onRetry={session.retry} />
  } else {
    body = <BookingForm pkg={pkg} group={group} rules={rulesQ.data} onConflict={pkgQ.reload} />
  }

  return (
    <div className="mx-auto max-w-[480px]">
      <ScreenHeader title="Bron qilish" fallback={Number.isFinite(pkgId) ? `/packages/${pkgId}` : '/'} />
      <main className="flex flex-col gap-4 px-screen pb-5 pt-1.5">
        {pkg && group && <Summary pkg={pkg} group={group} />}
        {body}
      </main>
    </div>
  )
}

function Summary({ pkg, group }: { pkg: PublicPackage; group: PublicGroup }) {
  const price = groupMinPrice(group)
  return (
    <Card padding="none" className="flex items-center gap-3 px-4 py-[14px]">
      <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-input bg-primary-tint text-primary">
        <CalendarDays size={24} strokeWidth={2} aria-hidden />
      </span>
      <span className="flex min-w-0 flex-col gap-0.5">
        <span className="text-[15px] font-extrabold">{pkg.name}</span>
        <span className="text-[14px] text-ink-muted">
          {dateRange(group.departure_date, group.return_date, true)}
          {price !== null && ` · ${money(price, pkg.currency)} dan / kishi`}
        </span>
      </span>
    </Card>
  )
}

/** Mijoz tokeni tayyor bo'lguncha: Telegram'dan tashqarida, raqam bog'lanmagan, xato. */
function SessionGate({ state, onShare, onRetry }: { state: SessionState; onShare: () => void; onRetry: () => void }) {
  if (state.kind === 'loading') return <FormSkeleton />
  if (state.kind === 'error') return <ErrorState message={state.message} onRetry={onRetry} />
  if (state.kind === 'no_telegram') {
    return (
      <Notice icon={<Send size={22} strokeWidth={2} aria-hidden />} title="Bron qilish Telegram ichida ishlaydi">
        Ilovani botdagi «Ilova» tugmasi orqali oching — shunda sizni Telegram orqali taniymiz.
      </Notice>
    )
  }
  if (state.kind === 'contact_unsupported') {
    return (
      <Notice icon={<Phone size={22} strokeWidth={2} aria-hidden />} title="Telefon raqamingiz kerak">
        Botga qayting, /start bosing va «Raqamni yuborish» tugmasini bosing. Keyin ilovani qayta oching.
      </Notice>
    )
  }
  if (state.kind === 'linking') {
    return (
      <Notice icon={<Loader2 size={22} strokeWidth={2} className="animate-spin" aria-hidden />} title="Raqamingiz tekshirilmoqda…">
        Bir necha soniya kuting.
      </Notice>
    )
  }
  return (
    <>
      <Notice icon={<Phone size={22} strokeWidth={2} aria-hidden />} title="Telefon raqamingizni ulashing">
        Bron qilish uchun raqamingiz kerak: menejer siz bilan shu raqam orqali bog'lanadi. Raqam Telegram orqali tasdiqlanadi.
      </Notice>
      <MainAction text="Raqamni ulashish" onClick={onShare} />
    </>
  )
}

function Notice({ icon, title, children }: { icon: ReactNode; title: string; children: ReactNode }) {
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

function BookingForm({ pkg, group, rules, onConflict }: { pkg: PublicPackage; group: PublicGroup; rules?: BookingRules; onConflict: () => void }) {
  const navigate = useNavigate()
  const [me, setMe] = useState<Me | null>(null)
  const [meError, setMeError] = useState<string | null>(null)

  const rooms = ROOM_ORDER.filter((r) => group.room_prices[r] !== undefined)
  const [room, setRoom] = useState<RoomType | undefined>(rooms[0])
  const [count, setCount] = useState(1)
  const [name, setName] = useState('')
  const [notes, setNotes] = useState('')
  const [agreed, setAgreed] = useState(false)
  const [showConsent, setShowConsent] = useState(false)
  const [consentNudge, setConsentNudge] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadMe = () => {
    setMeError(null)
    authApi<Me>('/me')
      .then((m) => {
        setMe(m)
        setName((n) => n || m.full_name)
      })
      .catch((e) => setMeError(e instanceof ApiError ? e.message : 'Xatolik yuz berdi'))
  }
  useEffect(loadMe, [])

  if (meError) return <ErrorState message={meError} onRetry={loadMe} />
  if (!me) return <FormSkeleton />

  const maxSeats = Math.min(group.free_seats, 20)
  const seats = Math.min(count, maxSeats)
  const unit = room ? Number(group.room_prices[room]) : 0
  const total = unit * seats
  const prepay = rules ? prepayment(rules, total, seats) : null
  const consentOk = !me.consent_required || agreed
  const nameOk = name.trim().length >= 2
  // Rozilik belgilanmagan bo'lsa ham tugma faol: bosilganda belgiga olib boradi (aks holda nega ishlamayotgani tushunarsiz)
  const canSubmit = Boolean(room) && nameOk && seats > 0

  async function submit() {
    if (!canSubmit || busy) return
    if (!consentOk) {
      notify('warning')
      setConsentNudge(true)
      document.getElementById('consent')?.scrollIntoView({ behavior: 'smooth', block: 'center' })
      return
    }
    setBusy(true)
    setError(null)
    try {
      if (me!.consent_required) {
        await authApi('/me/consent', { method: 'POST', body: JSON.stringify({ version: me!.consent_version }) })
        setMe({ ...me!, consent_required: false })
      }
      const booking = await authApi<Booking>('/me/bookings', {
        method: 'POST',
        body: JSON.stringify({
          group_id: group.id,
          room_type: room,
          passengers_count: seats,
          full_name: name.trim(),
          notes: notes.trim() || null,
        }),
      })
      notify('success')
      invalidate('/public/packages') // bo'sh joylar o'zgardi
      const state: DoneState = { booking, packageName: pkg.name, prepay }
      navigate(`/bookings/${booking.id}/done`, { replace: true, state })
    } catch (e) {
      notify('error')
      const err = e instanceof ApiError ? e : new ApiError(0, 'Xatolik yuz berdi')
      setError(err.message)
      // Joy tugagan yoki guruh yopilgan bo'lsa — yangi bo'sh joylar soni ko'rinsin
      if (err.status === 409) onConflict()
      // Rozilik matni yangilangan — yangi matnni olamiz
      if (/rozilik/i.test(err.message)) loadMe()
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <Field label="Ism va familiya" hint="Pasportdagidek, lotin harflarida">
        {(id) => (
          <Input id={id} value={name} onChange={(e) => setName(e.target.value)} placeholder="Pasportdagidek yozing" autoComplete="name" maxLength={200} required />
        )}
      </Field>

      <Field label="Telefon raqam" hint="Telegram orqali tasdiqlangan. Boshqa raqam bo'lsa, menejerga ayting.">
        {(id) => <Input id={id} value={me.phone ? phone(me.phone) : ''} disabled readOnly />}
      </Field>

      {rooms.length > 0 && (
        <section className="flex flex-col gap-1.5" aria-labelledby="room-title">
          <h2 id="room-title" className="m-0 text-[14px] font-bold text-ink-2">
            Xona turi
          </h2>
          <div role="radiogroup" aria-labelledby="room-title" className="flex flex-col gap-2.5">
            {rooms.map((r) => (
              <RadioCard
                key={r}
                checked={room === r}
                onPick={() => setRoom(r)}
                title={ROOM_LABEL[r]}
                sub={`${money(group.room_prices[r]!, pkg.currency)} / kishi`}
              />
            ))}
          </div>
        </section>
      )}

      {room && ROOM_CAPACITY[room] > seats && (
        <p className="m-0 -mt-1 flex gap-2 rounded-input bg-info-bg px-3 py-2.5 text-[14px] leading-[1.45] text-info">
          <Users size={16} strokeWidth={2.2} className="mt-0.5 shrink-0" aria-hidden />
          <span>
            {ROOM_CAPACITY[room]} kishilik xonada siz bilan birga yana {ROOM_CAPACITY[room] - seats} nafar ziyoratchi joylashadi.
            {room !== 'double' && ' Alohida yashashni xohlasangiz, kichikroq xonani tanlang.'}
          </span>
        </p>
      )}

      <Card padding="none" className="flex items-center justify-between gap-3 rounded-btn py-2.5 pl-4 pr-3">
        <div className="flex min-w-0 flex-col gap-0.5">
          <span className="text-[15px] font-bold">Yo'lovchilar soni</span>
          <span className="text-[14px] text-ink-muted">{seats >= maxSeats ? `Bo'sh joy: ${maxSeats} ta` : "Oila a'zolari bilan"}</span>
        </div>
        <Stepper value={seats} min={1} max={maxSeats} onChange={setCount} label="Yo'lovchilar soni" />
      </Card>

      <Field
        label={
          <>
            Izoh <span className="font-medium text-ink-muted">(ixtiyoriy)</span>
          </>
        }
      >
        {(id) => <Textarea id={id} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Masalan: nogironlar aravachasi kerak" maxLength={500} />}
      </Field>

      <Card variant="tint" padding="none" className="flex flex-col gap-2 px-4 py-[14px]" aria-live="polite">
        <div className="flex items-baseline justify-between gap-3 text-[15px]">
          <span className="text-ink-2">
            {seats} × {money(unit, pkg.currency)}
          </span>
          <span className="flex flex-col items-end">
            <span className="text-lg font-extrabold text-primary-dark">{money(total, pkg.currency)}</span>
            <UzsHint amount={total} currency={pkg.currency} className="text-[14px]" />
          </span>
        </div>
        {prepay !== null && (
          <div className="flex items-baseline justify-between gap-3 text-[15px]">
            <span className="text-ink-2">Oldindan to'lov</span>
            <span className="font-bold text-ink">{money(prepay, pkg.currency)}</span>
          </div>
        )}
        <p className="m-0 mt-1 text-[14px] leading-[1.45] text-ink-2">
          {rules ? `Joylar ${rules.hold_hours} soatga band qilinadi.` : 'Joylar vaqtincha band qilinadi.'} Menejer siz bilan bog'lanadi.
        </p>
      </Card>

      {me.consent_required && (
        <div
          id="consent"
          className={cn(
            'flex flex-col gap-2 rounded-input border p-3 transition-colors',
            consentNudge && !agreed ? 'border-warn-border bg-warn-bg' : 'border-transparent',
          )}
        >
          {consentNudge && !agreed && <p className="m-0 text-[14px] font-bold text-warn">Bron qilish uchun roziligingizni belgilang</p>}
          <label className="flex cursor-pointer items-start gap-2.5 text-[14px] leading-[1.45] text-ink-2">
            <input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} className="mt-px h-5 w-5 shrink-0 accent-primary" />
            <span>Shaxsiy ma'lumotlarimni bron uchun qayta ishlashga roziman</span>
          </label>
          <button
            type="button"
            aria-expanded={showConsent}
            onClick={() => setShowConsent((v) => !v)}
            className="min-h-11 self-start pl-[30px] text-left text-[14px] font-bold text-primary"
          >
            {showConsent ? 'Matnni yopish' : "Rozilik matnini o'qish"}
          </button>
          {showConsent && <p className="m-0 whitespace-pre-line rounded-input bg-surface p-3 text-[14px] leading-[1.5] text-ink-2">{me.consent_text}</p>}
        </div>
      )}

      {error && (
        <p role="alert" className="m-0 rounded-input border border-warn-border bg-warn-bg px-3 py-2.5 text-[15px] font-semibold text-warn">
          {error}
        </p>
      )}

      <MainAction text="Tasdiqlash" onClick={submit} disabled={!canSubmit} loading={busy} />
    </>
  )
}

const ROOM_CAPACITY: Record<RoomType, number> = { quad: 4, triple: 3, double: 2 }

function FormSkeleton() {
  return (
    <div className="flex flex-col gap-4" aria-hidden>
      <Skeleton className="h-[76px] rounded-card" />
      <Skeleton className="h-12 rounded-input" />
      <Skeleton className="h-12 rounded-input" />
      <Skeleton className="h-16 rounded-btn" />
    </div>
  )
}
