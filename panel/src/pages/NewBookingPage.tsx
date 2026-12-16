import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ErrorText } from '../components/ui'
import { api } from '../lib/api'
import { day, money } from '../lib/format'
import { ROOM_ORDER, ROOM_TYPE } from '../lib/labels'
import type { Booking, Client, Group } from '../lib/types'
import { errText, useApi } from '../lib/useApi'

export function NewBookingPage() {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const groups = useApi<Group[]>('/groups?status=open')

  const [clientMode, setClientMode] = useState<'existing' | 'new'>('existing')
  const [clientQuery, setClientQuery] = useState('')
  const [clients, setClients] = useState<Client[]>([])
  const [client, setClient] = useState<Client | null>(null)
  const [newName, setNewName] = useState('')
  const [newPhone, setNewPhone] = useState('')

  const [groupId, setGroupId] = useState<number | null>(null)
  const [room, setRoom] = useState('')
  const [pax, setPax] = useState(1)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  // Mijoz kartasidan kelinsa (?client_id=) mijoz oldindan tanlanadi
  useEffect(() => {
    const id = params.get('client_id')
    if (id) api<Client>(`/clients/${id}`).then(setClient).catch(() => {})
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Mijoz qidiruvi
  useEffect(() => {
    if (clientMode !== 'existing' || clientQuery.trim().length < 2) {
      setClients([])
      return
    }
    const t = setTimeout(() => {
      api<Client[]>(`/clients?q=${encodeURIComponent(clientQuery.trim())}&limit=8`).then(setClients).catch(() => setClients([]))
    }, 250)
    return () => clearTimeout(t)
  }, [clientQuery, clientMode])

  const group = groups.data?.find((g) => g.id === groupId) ?? null
  const rooms = group ? ROOM_ORDER.filter((r) => r in group.prices) : []
  const price = group && room ? Number(group.prices[room]) : 0
  useEffect(() => {
    if (group && !rooms.includes(room)) setRoom(rooms[0] ?? '')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [groupId])

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    setBusy(true)
    try {
      let clientId = client?.id
      if (clientMode === 'new') {
        const c = await api<Client>('/clients', {
          method: 'POST',
          body: JSON.stringify({ full_name: newName, phone: newPhone }),
        })
        clientId = c.id
      }
      if (!clientId) throw new Error('Mijozni tanlang')
      const b = await api<Booking>('/bookings', {
        method: 'POST',
        body: JSON.stringify({ client_id: clientId, group_id: groupId, room_type: room, passengers_count: pax }),
      })
      navigate(`/bookings/${b.id}`, { replace: true })
    } catch (err) {
      setError(err instanceof Error && !('status' in err) ? err.message : errText(err))
    } finally {
      setBusy(false)
    }
  }

  const ready = (clientMode === 'existing' ? !!client : newName.trim().length >= 2 && newPhone.trim().length >= 9) && group && room && pax >= 1

  return (
    <section className="page page-narrow">
      <Link className="back" to="/bookings">← Bronlar</Link>
      <h1 className="page-title">Yangi bron</h1>

      <form className="form" onSubmit={submit}>
        <fieldset className="card">
          <legend className="card-title">1. Mijoz</legend>
          <div className="segmented" role="tablist">
            <button type="button" role="tab" aria-selected={clientMode === 'existing'} onClick={() => setClientMode('existing')}>Bazadan tanlash</button>
            <button type="button" role="tab" aria-selected={clientMode === 'new'} onClick={() => { setClientMode('new'); setClient(null) }}>Yangi mijoz</button>
          </div>
          {clientMode === 'existing' ? (
            client ? (
              <div className="picked">
                <div>
                  <div className="strong">{client.full_name}</div>
                  <div className="muted small">{client.phone}</div>
                </div>
                <button type="button" className="btn btn-ghost" onClick={() => setClient(null)}>O'zgartirish</button>
              </div>
            ) : (
              <>
                <input className="input" type="search" placeholder="Ism yoki telefon (kamida 2 belgi)" value={clientQuery} onChange={(e) => setClientQuery(e.target.value)} aria-label="Mijoz qidiruvi" />
                {clients.length > 0 && (
                  <ul className="pick-list">
                    {clients.map((c) => (
                      <li key={c.id}>
                        <button type="button" onClick={() => setClient(c)}>
                          <span>{c.full_name}</span>
                          <span className="muted small">{c.phone}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
                {clientQuery.trim().length >= 2 && clients.length === 0 && (
                  <p className="muted small">Topilmadi. "Yangi mijoz" orqali qo'shing.</p>
                )}
              </>
            )
          ) : (
            <div className="row-2">
              <label className="field"><span>Ism familiya</span>
                <input className="input" value={newName} onChange={(e) => setNewName(e.target.value)} required />
              </label>
              <label className="field"><span>Telefon</span>
                <input className="input" type="tel" inputMode="tel" placeholder="90 123 45 67" value={newPhone} onChange={(e) => setNewPhone(e.target.value)} required />
              </label>
            </div>
          )}
        </fieldset>

        <fieldset className="card">
          <legend className="card-title">2. Guruh va xona</legend>
          {groups.error && <p className="form-error">{groups.error}</p>}
          {groups.data && groups.data.length === 0 && <p className="muted">Ochiq guruh yo'q</p>}
          <div className="choice-list">
            {groups.data?.map((g) => (
              <label key={g.id} className={`choice ${groupId === g.id ? 'is-on' : ''}`}>
                <input type="radio" name="group" checked={groupId === g.id} onChange={() => setGroupId(g.id)} />
                <span className="choice-main">
                  <span className="strong">{g.package_name}</span>
                  <span className="muted small">{day(g.departure_date)} – {day(g.return_date)}</span>
                </span>
                <span className="choice-side small">{g.free_seats} bo'sh joy</span>
              </label>
            ))}
          </div>

          {group && (
            <div className="row-2" style={{ marginTop: '1rem' }}>
              <label className="field"><span>Xona turi</span>
                <select className="input" value={room} onChange={(e) => setRoom(e.target.value)}>
                  {rooms.map((r) => (
                    <option key={r} value={r}>{ROOM_TYPE[r]} — {money(group.prices[r], group.currency)} / kishi</option>
                  ))}
                </select>
              </label>
              <label className="field"><span>Yo'lovchilar soni</span>
                <input className="input" type="number" min={1} max={Math.min(20, group.free_seats)} value={pax} onChange={(e) => setPax(Math.max(1, Number(e.target.value)))} />
              </label>
            </div>
          )}
        </fieldset>

        {group && room && (
          <div className="card total-card">
            <span className="muted">Jami</span>
            <span className="total">{money(price * pax, group.currency)}</span>
            <span className="muted small">Joy oldindan to'lov uchun vaqtincha band qilinadi</span>
          </div>
        )}

        <ErrorText error={error} />
        <button className="btn btn-primary" disabled={!ready || busy}>{busy ? 'Saqlanmoqda…' : 'Bron qilish'}</button>
      </form>
    </section>
  )
}
