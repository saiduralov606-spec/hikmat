import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { BookingStatusBadge, PaymentStatusBadge } from '../components/ui'
import { useAuth } from '../lib/auth'
import { day, money } from '../lib/format'
import { BOOKING_STATUS, PAYMENT_STATUS, ROOM_TYPE } from '../lib/labels'
import type { Booking } from '../lib/types'
import { useApi } from '../lib/useApi'

const PAGE = 50

export function BookingsPage() {
  const { me } = useAuth()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const status = params.get('status') ?? ''
  const pay = params.get('payment_status') ?? ''
  const page = Number(params.get('page') ?? '0')
  const groupId = params.get('group_id') ?? ''
  const [search, setSearch] = useState(q)

  // Qidiruv yozib bo'lingach (0.3 s) URL'ga tushadi — sahifani yangilasa ham filtr saqlanadi
  useEffect(() => {
    const t = setTimeout(() => {
      if (search !== q) update({ q: search, page: '' })
    }, 300)
    return () => clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search])

  function update(patch: Record<string, string>) {
    const next = new URLSearchParams(params)
    for (const [k, v] of Object.entries(patch)) {
      if (v) next.set(k, v)
      else next.delete(k)
    }
    setParams(next, { replace: true })
  }

  const qs = new URLSearchParams({ limit: String(PAGE), offset: String(page * PAGE) })
  if (q) qs.set('q', q)
  if (status) qs.set('status', status)
  if (pay) qs.set('payment_status', pay)
  if (groupId) qs.set('group_id', groupId)
  const { data, error, loading } = useApi<Booking[]>(`/bookings?${qs}`)

  const canCreate = me && ['director', 'manager', 'agent'].includes(me.role)

  return (
    <section className="page">
      <div className="page-head">
        <h1 className="page-title">{me?.role === 'agent' ? 'Mening bronlarim' : 'Bronlar'}</h1>
        {canCreate && (
          <Link className="btn btn-primary" to="/bookings/new">
            + Yangi bron
          </Link>
        )}
      </div>

      <div className="filters">
        <input
          className="input"
          type="search"
          placeholder="Kod, ism yoki telefon"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          aria-label="Qidiruv"
        />
        <select className="input" value={status} onChange={(e) => update({ status: e.target.value, page: '' })} aria-label="Bron holati">
          <option value="">Barcha holatlar</option>
          {Object.entries(BOOKING_STATUS).map(([k, v]) => (
            <option key={k} value={k}>{v}</option>
          ))}
        </select>
        <select className="input" value={pay} onChange={(e) => update({ payment_status: e.target.value, page: '' })} aria-label="To'lov holati">
          <option value="">Barcha to'lovlar</option>
          {Object.entries(PAYMENT_STATUS).map(([k, v]) => (
            <option key={k} value={k}>{v}</option>
          ))}
        </select>
      </div>

      {groupId && (
        <div className="filter-note">
          <span>Faqat bitta guruh bronlari ko'rsatilmoqda</span>
          <button className="btn btn-ghost btn-sm" onClick={() => update({ group_id: '', page: '' })}>Filtrni olib tashlash</button>
        </div>
      )}

      <div className={`card ${loading ? 'is-refreshing' : ''}`}>
        {error && <p className="form-error">{error}</p>}
        {data && data.length === 0 && <p className="muted">Bron topilmadi</p>}
        {data && data.length > 0 && (
          <div className="table-wrap">
            <table className="table table-click table-bookings">
              <thead>
                <tr>
                  <th>Bron</th>
                  <th>Mijoz</th>
                  <th>Guruh</th>
                  <th className="num">Summa</th>
                  <th>Holat</th>
                </tr>
              </thead>
              <tbody>
                {data.map((b) => (
                  <tr key={b.id} onClick={() => navigate(`/bookings/${b.id}`)}>
                    <td className="c-code">
                      <Link className="mono strong" to={`/bookings/${b.id}`} onClick={(e) => e.stopPropagation()}>
                        {b.code}
                      </Link>
                      <div className="muted small">
                        {b.passengers_count} kishi · {ROOM_TYPE[b.room_type] ?? b.room_type}
                      </div>
                    </td>
                    <td className="c-client">
                      <div>{b.client_name}</div>
                      <div className="muted small">{b.agent_name ? `agent: ${b.agent_name}` : b.client_phone}</div>
                    </td>
                    <td className="c-group">
                      <div>{b.package_name}</div>
                      <div className="muted small">{day(b.departure_date)}</div>
                    </td>
                    <td className="num c-sum">
                      <div>{money(b.total_price, b.currency)}</div>
                      {Number(b.balance) > 0 && b.status !== 'cancelled' && (
                        <div className="muted small">qoldiq {money(b.balance, b.currency)}</div>
                      )}
                    </td>
                    <td className="c-status">
                      <div className="badges">
                        <BookingStatusBadge status={b.status} />
                        {b.status !== 'cancelled' && <PaymentStatusBadge status={b.payment_status} />}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {data && (page > 0 || data.length === PAGE) && (
          <div className="pager">
            <button className="btn btn-ghost" disabled={page === 0} onClick={() => update({ page: page > 1 ? String(page - 1) : '' })}>
              ← Oldingi
            </button>
            <span className="muted small">{page + 1}-sahifa</span>
            <button className="btn btn-ghost" disabled={data.length < PAGE} onClick={() => update({ page: String(page + 1) })}>
              Keyingi →
            </button>
          </div>
        )}
      </div>
    </section>
  )
}
