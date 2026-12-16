import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Dialog, ErrorText, PaymentRecordBadge } from '../components/ui'
import { api } from '../lib/api'
import { dateTime, dayOf, money } from '../lib/format'
import { PAYMENT_METHOD } from '../lib/labels'
import type { Payment } from '../lib/types'
import { errText, useApi } from '../lib/useApi'

export function PaymentsPage() {
  const [tab, setTab] = useState<'pending' | 'all'>('pending')
  const pending = useApi<Payment[]>('/payments?status=pending')
  const all = useApi<Payment[]>(tab === 'all' ? '/payments?limit=200' : null)
  const [rejecting, setRejecting] = useState<Payment | null>(null)
  const [busyId, setBusyId] = useState<number | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function confirm(p: Payment) {
    setBusyId(p.id)
    setError(null)
    try {
      await api(`/payments/${p.id}/confirm`, { method: 'POST' })
      await pending.reload()
      setMessage(`${p.client_name}: ${money(p.amount, p.currency)} tasdiqlandi`)
    } catch (e) {
      setError(errText(e))
    } finally {
      setBusyId(null)
    }
  }

  const count = pending.data?.length ?? 0

  return (
    <section className="page">
      <h1 className="page-title">To'lovlar</h1>

      <div className="segmented" role="tablist">
        <button role="tab" aria-selected={tab === 'pending'} onClick={() => setTab('pending')}>
          Tasdiq kutayotganlar{count > 0 && <span className="count">{count}</span>}
        </button>
        <button role="tab" aria-selected={tab === 'all'} onClick={() => setTab('all')}>Barcha to'lovlar</button>
      </div>

      {message && <div className="card notice" role="status">{message}<button className="btn btn-ghost" onClick={() => setMessage(null)}>Yopish</button></div>}
      <ErrorText error={error} />

      {tab === 'pending' && (
        <div className={pending.loading ? 'is-refreshing' : ''}>
          {pending.error && <p className="form-error">{pending.error}</p>}
          {pending.data?.length === 0 && <div className="card muted">Tasdiq kutayotgan to'lov yo'q</div>}
          <div className="pending-list">
            {pending.data?.map((p) => (
              <div key={p.id} className="card pending-card">
                <div className="pending-main">
                  <div className="pending-amount">{money(p.amount, p.currency)}</div>
                  {p.currency !== p.booking_currency && (
                    <div className="muted small">= {money(p.booking_amount, p.booking_currency)}</div>
                  )}
                  <div>{p.client_name} · <Link className="mono" to={`/bookings/${p.booking_id}`}>{p.booking_code}</Link></div>
                  <div className="muted small">
                    {p.received_by_name} kiritdi · {PAYMENT_METHOD[p.method] ?? p.method} · {dateTime(p.created_at)}
                  </div>
                  {p.comment && <div className="muted small">“{p.comment}”</div>}
                </div>
                <div className="pending-actions">
                  <button className="btn btn-primary" disabled={busyId === p.id} onClick={() => confirm(p)}>
                    Pul keldi — tasdiqlash
                  </button>
                  <button className="btn btn-ghost" disabled={busyId === p.id} onClick={() => setRejecting(p)}>Rad etish</button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'all' && (
        <div className={`card ${all.loading ? 'is-refreshing' : ''}`}>
          {all.error && <p className="form-error">{all.error}</p>}
          {all.data && (
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr><th>Sana</th><th>Mijoz</th><th className="num">Summa</th><th>Usul</th><th>Kiritdi</th><th>Holat</th></tr>
                </thead>
                <tbody>
                  {all.data.map((p) => (
                    <tr key={p.id} className={p.status === 'rejected' ? 'is-struck' : ''}>
                      <td>{dayOf(p.created_at)}</td>
                      <td>
                        <div>{p.client_name}</div>
                        <Link className="mono small" to={`/bookings/${p.booking_id}`}>{p.booking_code}</Link>
                      </td>
                      <td className="num">{p.kind === 'refund' ? '−' : ''}{money(p.amount, p.currency)}</td>
                      <td>{p.kind === 'refund' ? 'Qaytarish' : PAYMENT_METHOD[p.method] ?? p.method}</td>
                      <td>{p.received_by_name ?? '—'}</td>
                      <td><PaymentRecordBadge status={p.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      <Dialog open={!!rejecting} title="To'lovni rad etish" onClose={() => setRejecting(null)}>
        {rejecting && (
          <RejectForm
            payment={rejecting}
            onDone={async () => {
              const name = rejecting.client_name
              setRejecting(null)
              await pending.reload()
              setMessage(`${name}: to'lov rad etildi`)
            }}
          />
        )}
      </Dialog>
    </section>
  )
}

function RejectForm({ payment, onDone }: { payment: Payment; onDone: () => void }) {
  const [reason, setReason] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api(`/payments/${payment.id}/reject`, { method: 'POST', body: JSON.stringify({ reason }) })
      onDone()
    } catch (err) {
      setError(errText(err))
    } finally {
      setBusy(false)
    }
  }
  return (
    <form className="form" onSubmit={submit}>
      <p className="small">{payment.received_by_name} kiritgan {money(payment.amount, payment.currency)} ({payment.client_name})</p>
      <label className="field">
        <span>Sabab</span>
        <input className="input" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Masalan: pul kassaga kelmadi" required minLength={3} autoFocus />
      </label>
      <ErrorText error={error} />
      <button className="btn btn-danger" disabled={busy}>{busy ? 'Saqlanmoqda…' : 'Rad etish'}</button>
    </form>
  )
}
