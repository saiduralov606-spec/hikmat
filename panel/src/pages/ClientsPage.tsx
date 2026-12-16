import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Dialog, ErrorText } from '../components/ui'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { CLIENT_SOURCE } from '../lib/labels'
import type { Client } from '../lib/types'
import { errText, useApi } from '../lib/useApi'

export function ClientsPage() {
  const { me } = useAuth()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const [search, setSearch] = useState(q)
  const [adding, setAdding] = useState(params.get('new') === '1')

  useEffect(() => {
    const t = setTimeout(() => {
      if (search !== q) setParams(search ? { q: search } : {}, { replace: true })
    }, 300)
    return () => clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search])

  const { data, error, loading } = useApi<Client[]>(`/clients?limit=100${q ? `&q=${encodeURIComponent(q)}` : ''}`)
  const canAdd = me && ['director', 'manager', 'agent'].includes(me.role)

  return (
    <section className="page">
      <div className="page-head">
        <h1 className="page-title">{me?.role === 'agent' ? 'Mijozlarim' : 'Mijozlar'}</h1>
        {canAdd && <button className="btn btn-primary" onClick={() => setAdding(true)}>+ Yangi mijoz</button>}
      </div>
      <input className="input" type="search" placeholder="Ism yoki telefon" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Qidiruv" />

      <div className={`card ${loading ? 'is-refreshing' : ''}`}>
        {error && <p className="form-error">{error}</p>}
        {data?.length === 0 && <p className="muted">Mijoz topilmadi</p>}
        {data && data.length > 0 && (
          <div className="table-wrap">
            <table className="table table-click table-clients">
              <thead>
                <tr><th>Mijoz</th><th>Manba</th><th className="num">Bronlar</th></tr>
              </thead>
              <tbody>
                {data.map((c) => (
                  <tr key={c.id} onClick={() => navigate(`/clients/${c.id}`)}>
                    <td>
                      <div className="strong">{c.full_name}</div>
                      <div className="muted small">{c.phone}</div>
                    </td>
                    <td>
                      <div>{CLIENT_SOURCE[c.source] ?? c.source}</div>
                      {c.telegram_linked && <div className="muted small">Telegram'ga ulangan</div>}
                    </td>
                    <td className="num">{c.bookings_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Dialog open={adding} title="Yangi mijoz" onClose={() => setAdding(false)}>
        <ClientForm onSaved={(c) => navigate(`/clients/${c.id}`)} />
      </Dialog>
    </section>
  )
}

/** Yangi mijoz yoki mavjudini tahrirlash. */
export function ClientForm({ client, onSaved }: { client?: Client; onSaved: (c: Client) => void }) {
  const [name, setName] = useState(client?.full_name ?? '')
  const [phone, setPhone] = useState(client?.phone ?? '')
  const [notes, setNotes] = useState(client?.notes ?? '')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const body = JSON.stringify({ full_name: name, phone, notes: notes || null })
      const saved = client
        ? await api<Client>(`/clients/${client.id}`, { method: 'PATCH', body })
        : await api<Client>('/clients', { method: 'POST', body })
      onSaved(saved)
    } catch (err) {
      setError(errText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <label className="field"><span>Ism familiya</span>
        <input className="input" value={name} onChange={(e) => setName(e.target.value)} required minLength={2} autoFocus />
      </label>
      <label className="field"><span>Telefon</span>
        <input className="input" type="tel" inputMode="tel" placeholder="90 123 45 67" value={phone} onChange={(e) => setPhone(e.target.value)} required />
      </label>
      <label className="field"><span>Izoh</span>
        <textarea className="input" rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} />
      </label>
      <ErrorText error={error} />
      <button className="btn btn-primary" disabled={busy}>{busy ? 'Saqlanmoqda…' : 'Saqlash'}</button>
    </form>
  )
}
