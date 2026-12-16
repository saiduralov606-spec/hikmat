import { useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'
import { PassengersSection } from '../components/Passengers'
import { BookingStatusBadge, Dialog, ErrorText, PaymentRecordBadge, PaymentStatusBadge } from '../components/ui'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { dateTime, day, dayOf, money, num } from '../lib/format'
import { COMMISSION_STATUS, PAYMENT_METHOD, ROOM_TYPE } from '../lib/labels'
import type { BookingDetail, Payment, Settings } from '../lib/types'
import { errText, useApi } from '../lib/useApi'

type Action = 'payment' | 'prepay' | 'refund' | 'cancel' | null

export function BookingDetailPage() {
  const { id } = useParams()
  const { me } = useAuth()
  const { data: b, error, loading, reload } = useApi<BookingDetail>(`/bookings/${id}`)
  const [action, setAction] = useState<Action>(null)
  const [notice, setNotice] = useState<string | null>(null)

  if (!b) {
    return (
      <section className="page">
        <Link className="back" to="/bookings">← Bronlar</Link>
        {error ? <p className="form-error">{error}</p> : <p className="muted">Yuklanmoqda…</p>}
      </section>
    )
  }

  const role = me!.role
  const active = b.status !== 'cancelled'
  const canPay = active && ['director', 'cashier', 'agent'].includes(role)
  const canRefund = ['director', 'cashier'].includes(role) && Number(b.paid_amount) > 0
  const canCancel = ['director', 'manager'].includes(role) && !['cancelled', 'traveling', 'completed'].includes(b.status)
  const paidPct = Math.min(100, (Number(b.paid_amount) / Number(b.total_price)) * 100)
  // Tasdiqlanish uchun yana qancha kerak (backend hisoblaydi, sozlamalardagi qoida bo'yicha)
  const prepayLeft = b.prepayment_required !== null ? Math.max(0, Number(b.prepayment_required) - Number(b.paid_amount)).toFixed(2) : null

  async function done(message: string) {
    setAction(null)
    await reload() // avval yangi raqamlar, keyin xabar — eski summa bir lahza ham ko'rinmasin
    setNotice(message)
  }

  return (
    <section className={`page ${loading ? 'is-refreshing' : ''}`}>
      <Link className="back" to="/bookings">← Bronlar</Link>

      <div className="page-head">
        <div>
          <h1 className="page-title mono">{b.code}</h1>
          <div className="badges" style={{ marginTop: '0.4rem' }}>
            <BookingStatusBadge status={b.status} />
            {active && <PaymentStatusBadge status={b.payment_status} />}
          </div>
        </div>
        <div className="actions">
          {canPay && <button className="btn btn-primary" onClick={() => setAction('payment')}>To'lov kiritish</button>}
          {canRefund && <button className="btn" onClick={() => setAction('refund')}>Pul qaytarish</button>}
          {canCancel && <button className="btn btn-danger-ghost" onClick={() => setAction('cancel')}>Bekor qilish</button>}
        </div>
      </div>

      {notice && (
        <div className="card notice" role="status">
          {notice}
          <button className="btn btn-ghost" onClick={() => setNotice(null)}>Yopish</button>
        </div>
      )}
      {b.notes && (
        <div className="card"><span className="muted small">Izoh:</span> {b.notes}</div>
      )}
      {b.status === 'cancelled' && b.cancel_reason && (
        <div className="card muted">Bekor qilish sababi: {b.cancel_reason}</div>
      )}
      {b.status === 'new' && (
        <div className="card confirm-card" role="note">
          <div>
            <h2 className="card-title">Bron hali tasdiqlanmagan</h2>
            <p>
              Bron <strong>oldindan to'lov</strong> kiritilganda avtomatik tasdiqlanadi va mijozda keyingi bosqich ochiladi.
              {prepayLeft !== null && (
                <>
                  {' '}Kerak: <strong>{money(b.prepayment_required!, b.currency)}</strong>
                  {Number(b.paid_amount) > 0 && <>, to'langan {money(b.paid_amount, b.currency)}, yana <strong>{money(prepayLeft, b.currency)}</strong></>}.
                </>
              )}
            </p>
            {b.hold_until && (
              <p className="muted small">Joy {dateTime(b.hold_until)} gacha band. Shu vaqtgacha to'lov kelmasa bron avtomatik bekor bo'ladi.</p>
            )}
            {!canPay && <p className="muted small">To'lovni kassir yoki direktor kiritadi.</p>}
            {role === 'agent' && <p className="muted small">Siz kiritgan to'lov kassir tasdiqlagach hisobga olinadi va bron shundan keyin tasdiqlanadi.</p>}
          </div>
          {canPay && (
            <button className="btn btn-primary" onClick={() => setAction('prepay')}>
              Oldindan to'lovni kiritish
            </button>
          )}
        </div>
      )}

      <div className="grid-2">
        <div className="card">
          <h2 className="card-title">To'lov</h2>
          <dl className="kv">
            <dt>Jami</dt><dd className="strong">{money(b.total_price, b.currency)}</dd>
            <dt>To'langan</dt><dd>{money(b.paid_amount, b.currency)}</dd>
            <dt>Qoldiq</dt><dd className="strong">{active ? money(b.balance, b.currency) : '— (bron bekor qilingan)'}</dd>
            <dt>To'lov muddati</dt><dd>{day(b.payment_due_date)}</dd>
          </dl>
          <div className="meter" title={`${Math.round(paidPct)}% to'langan`} style={{ marginTop: '0.9rem' }}>
            <div className="meter-fill" style={{ width: `${paidPct}%` }} />
          </div>
          {b.commission && (
            <p className="muted small" style={{ marginTop: '0.75rem' }}>
              Agent komissiyasi: {money(b.commission.amount, b.currency)} ({COMMISSION_STATUS[b.commission.status] ?? b.commission.status})
            </p>
          )}
        </div>
        <div className="card">
          <h2 className="card-title">Safar</h2>
          <dl className="kv">
            <dt>Mijoz</dt>
            <dd>
              {b.client_name}
              {b.client_phone && <> · <a href={`tel:${b.client_phone}`}>{b.client_phone}</a></>}
            </dd>
            <dt>Paket</dt><dd>{b.package_name}</dd>
            <dt>Sanalar</dt><dd>{day(b.departure_date)} – {day(b.return_date)}</dd>
            <dt>Yo'lovchilar</dt><dd>{b.passengers_count} kishi · {ROOM_TYPE[b.room_type] ?? b.room_type} xona</dd>
            <dt>Agent</dt><dd>{b.agent_name ?? 'yo\'q (ofis)'}</dd>
          </dl>
        </div>
      </div>

      {role !== 'cashier' && <PassengersSection booking={b} onStatusChanged={async () => { await reload() }} />}

      <div className="card">
        <h2 className="card-title">To'lovlar tarixi</h2>
        {b.payments.length === 0 ? (
          <p className="muted">Hali to'lov yo'q</p>
        ) : (
          <div className="table-wrap">
            <table className="table table-history">
              <thead>
                <tr><th>Sana</th><th className="num">Summa</th><th>Usul</th><th>Kim kiritdi</th><th>Holat</th></tr>
              </thead>
              <tbody>
                {b.payments.map((p) => <PaymentRow key={p.id} p={p} />)}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Dialog open={action === 'payment' || action === 'prepay'} title={action === 'prepay' ? "Oldindan to'lov" : "To'lov kiritish"} onClose={() => setAction(null)}>
        <MoneyForm
          key={action ?? ''}
          booking={b}
          kind="payment"
          initialAmount={action === 'prepay' && prepayLeft && Number(prepayLeft) > 0 ? String(Number(prepayLeft)) : ''}
          note={role === 'agent' ? "Kassir tasdiqlaguncha to'lov hisobga olinmaydi." : undefined}
          onDone={(p) => done(p.status === 'pending' ? "To'lov kiritildi — kassir tasdiqlashini kutmoqda" : b.status === 'new' ? "To'lov kiritildi. Oldindan to'lov yetarli bo'lsa, bron tasdiqlandi" : "To'lov kiritildi va tasdiqlandi")}
        />
      </Dialog>
      <Dialog open={action === 'refund'} title="Pul qaytarish" onClose={() => setAction(null)}>
        <MoneyForm booking={b} kind="refund" onDone={() => done('Qaytarish yozildi')} />
      </Dialog>
      <Dialog open={action === 'cancel'} title="Bronni bekor qilish" onClose={() => setAction(null)}>
        <CancelForm booking={b} onDone={(w) => done(w.includes('commission_already_paid')
          ? "Bron bekor qilindi. Diqqat: agentga komissiya allaqachon to'langan edi."
          : 'Bron bekor qilindi, joylar bo\'shatildi')} />
      </Dialog>
    </section>
  )
}

function PaymentRow({ p }: { p: Payment }) {
  const refund = p.kind === 'refund'
  return (
    <tr className={p.status === 'rejected' ? 'is-struck' : ''}>
      <td className="c-date">{dayOf(p.created_at)}</td>
      <td className="num c-amount">
        <div>{refund ? '−' : ''}{money(p.amount, p.currency)}</div>
        {p.currency !== p.booking_currency && (
          <div className="muted small">= {money(p.booking_amount, p.booking_currency)} (kurs {num(p.usd_rate ?? 0)})</div>
        )}
      </td>
      <td className="c-method">
        {refund ? 'Qaytarish' : PAYMENT_METHOD[p.method] ?? p.method}
        {p.comment && <div className="muted small">{p.comment}</div>}
      </td>
      <td className="c-who muted small">{p.received_by_name ?? '—'}</td>
      <td className="c-state">
        <PaymentRecordBadge status={p.status} />
        {p.reject_reason && <div className="muted small">{p.reject_reason}</div>}
      </td>
    </tr>
  )
}

function MoneyForm(props: { booking: BookingDetail; kind: 'payment' | 'refund'; note?: string; initialAmount?: string; onDone: (p: Payment) => void }) {
  const b = props.booking
  const [amount, setAmount] = useState(props.initialAmount ?? '')
  const [currency, setCurrency] = useState(b.currency)
  const [rate, setRate] = useState<string | null>(null) // null — kassir hali o'zgartirmagan
  const settings = useApi<Settings>('/settings')
  // Kurs sozlamalardagi qiymat bilan to'ldiriladi, kassir o'zgartirishi mumkin
  const defaultRate = settings.data?.usd_rate ? String(Number(settings.data.usd_rate)) : ''
  const rateValue = rate ?? defaultRate
  const [method, setMethod] = useState('cash')
  const [comment, setComment] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const needRate = currency !== b.currency

  const preview =
    needRate && Number(amount) > 0 && Number(rateValue) > 0
      ? currency === 'UZS'
        ? money((Number(amount) / Number(rateValue)).toFixed(2), b.currency)
        : money((Number(amount) * Number(rateValue)).toFixed(2), b.currency)
      : null

  // Bron valyutasidagi summa. Backend ham tekshiradi (qoldiq + narxning 1%), bu yerda — darhol ogohlantirish uchun
  const n = Number(amount)
  const inBooking = !(n > 0) ? null : !needRate ? n : Number(rateValue) > 0 ? (currency === 'UZS' ? n / Number(rateValue) : n * Number(rateValue)) : null
  const limit = props.kind === 'refund' ? Number(b.paid_amount) : Math.max(Number(b.balance), 0) + Number(b.total_price) * 0.01
  const tooMuch = inBooking !== null && inBooking > limit + 0.005
  const tooMuchText =
    props.kind === 'refund'
      ? `Qaytarish to'langan summadan (${money(b.paid_amount, b.currency)}) ko'p.`
      : `Summa qoldiqdan (${money(b.balance, b.currency)}) ko'p.${!needRate ? " Pul so'mda bo'lsa, valyutani «so'm» qiling." : ''}`

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    setBusy(true)
    try {
      const body: Record<string, unknown> = { amount, currency, method, comment: comment || null }
      if (needRate) body.usd_rate = rateValue
      const p = await api<Payment>(`/bookings/${b.id}/${props.kind === 'refund' ? 'refunds' : 'payments'}`, {
        method: 'POST',
        body: JSON.stringify(body),
      })
      props.onDone(p)
    } catch (err) {
      setError(errText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <p className="muted small">
        {props.kind === 'refund'
          ? `To'langan: ${money(b.paid_amount, b.currency)}`
          : `Qoldiq: ${money(b.balance, b.currency)}`}
      </p>
      <div className="row-2">
        <label className="field">
          <span>Summa</span>
          <input className="input" inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value.replace(',', '.'))} required autoFocus />
        </label>
        <label className="field">
          <span>Valyuta</span>
          <select className="input" value={currency} onChange={(e) => setCurrency(e.target.value)}>
            <option value="USD">USD</option>
            <option value="UZS">so'm</option>
          </select>
        </label>
      </div>
      {needRate && (
        <label className="field">
          <span>Kurs: 1 USD = ? so'm</span>
          <input className="input" inputMode="decimal" value={rateValue} onChange={(e) => setRate(e.target.value.replace(',', '.'))} placeholder="12800" required />
          {preview && <span className="small">Bronga yoziladi: <strong>{preview}</strong></span>}
        </label>
      )}
      <label className="field">
        <span>Usul</span>
        <select className="input" value={method} onChange={(e) => setMethod(e.target.value)}>
          {Object.entries(PAYMENT_METHOD).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </label>
      <label className="field">
        <span>{props.kind === 'refund' ? 'Sabab (majburiy)' : 'Izoh'}</span>
        <input className="input" value={comment} onChange={(e) => setComment(e.target.value)} required={props.kind === 'refund'} minLength={props.kind === 'refund' ? 3 : undefined} />
      </label>
      {props.note && <p className="muted small">{props.note}</p>}
      {tooMuch && <ErrorText error={tooMuchText} />}
      <ErrorText error={error} />
      <button className="btn btn-primary" disabled={busy || tooMuch}>{busy ? 'Saqlanmoqda…' : 'Saqlash'}</button>
    </form>
  )
}

function CancelForm({ booking, onDone }: { booking: BookingDetail; onDone: (warnings: string[]) => void }) {
  const [reason, setReason] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const r = await api<{ warnings: string[] }>(`/bookings/${booking.id}/cancel`, {
        method: 'POST',
        body: JSON.stringify({ reason }),
      })
      onDone(r.warnings)
    } catch (err) {
      setError(errText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <p className="small">
        {booking.passengers_count} ta joy bo'shatiladi. Mijoz to'lagan {money(booking.paid_amount, booking.currency)} avtomatik qaytarilmaydi — kerak bo'lsa kassir "Pul qaytarish" orqali kiritadi.
      </p>
      <label className="field">
        <span>Sabab</span>
        <input className="input" value={reason} onChange={(e) => setReason(e.target.value)} required minLength={3} autoFocus />
      </label>
      <ErrorText error={error} />
      <button className="btn btn-danger" disabled={busy}>{busy ? 'Bekor qilinmoqda…' : 'Bronni bekor qilish'}</button>
    </form>
  )
}
