import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { BookingStatusBadge, Dialog, PaymentStatusBadge } from '../components/ui'
import { useAuth } from '../lib/auth'
import { day, dayOf, money } from '../lib/format'
import { CLIENT_SOURCE } from '../lib/labels'
import type { Booking, Client } from '../lib/types'
import { useApi } from '../lib/useApi'
import { ClientForm } from './ClientsPage'

export function ClientDetailPage() {
  const { id } = useParams()
  const { me } = useAuth()
  const client = useApi<Client>(`/clients/${id}`)
  const bookings = useApi<Booking[]>(`/bookings?client_id=${id}&limit=100`)
  const [editing, setEditing] = useState(false)
  const c = client.data
  const canEdit = me && ['director', 'manager', 'agent'].includes(me.role)

  if (!c) {
    return (
      <section className="page">
        <Link className="back" to="/clients">← Mijozlar</Link>
        {client.error ? <p className="form-error">{client.error}</p> : <p className="muted">Yuklanmoqda…</p>}
      </section>
    )
  }

  return (
    <section className="page">
      <Link className="back" to="/clients">← Mijozlar</Link>
      <div className="page-head">
        <div>
          <h1 className="page-title">{c.full_name}</h1>
          {c.phone && <a href={`tel:${c.phone}`}>{c.phone}</a>}
        </div>
        <div className="actions">
          {canEdit && <button className="btn" onClick={() => setEditing(true)}>Tahrirlash</button>}
          {canEdit && <Link className="btn btn-primary" to={`/bookings/new?client_id=${c.id}`}>+ Bron</Link>}
        </div>
      </div>

      <div className="card">
        <dl className="kv">
          <dt>Manba</dt><dd>{CLIENT_SOURCE[c.source] ?? c.source}</dd>
          <dt>Telegram</dt><dd>{c.telegram_linked ? 'Ulangan' : 'Ulanmagan'}</dd>
          <dt>Rozilik</dt><dd>{c.consent_at ? dayOf(c.consent_at, true) : "Berilmagan"}</dd>
          <dt>Qo'shilgan</dt><dd>{dayOf(c.created_at, true)}</dd>
          {c.notes && <><dt>Izoh</dt><dd>{c.notes}</dd></>}
        </dl>
      </div>

      <div className="card">
        <h2 className="card-title">Bronlar</h2>
        {bookings.data?.length === 0 && <p className="muted">Bron yo'q</p>}
        {bookings.data && bookings.data.length > 0 && (
          <ul className="booking-mini">
            {bookings.data.map((b) => (
              <li key={b.id}>
                <Link to={`/bookings/${b.id}`}>
                  <span>
                    <span className="mono strong">{b.code}</span>
                    <span className="muted small"> · {b.package_name}, {day(b.departure_date)} · {b.passengers_count} kishi</span>
                  </span>
                  <span className="booking-mini-side">
                    <span>{money(b.total_price, b.currency)}</span>
                    <span className="badges">
                      <BookingStatusBadge status={b.status} />
                      {b.status !== 'cancelled' && <PaymentStatusBadge status={b.payment_status} />}
                    </span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>

      <Dialog open={editing} title="Mijozni tahrirlash" onClose={() => setEditing(false)}>
        <ClientForm client={c} onSaved={async () => { setEditing(false); await client.reload() }} />
      </Dialog>
    </section>
  )
}
