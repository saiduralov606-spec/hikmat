import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Badge, Dialog, ErrorText } from '../components/ui'
import { api } from '../lib/api'
import { moneyOf, num } from '../lib/format'
import type { Agent } from '../lib/types'
import { errText, useApi } from '../lib/useApi'

export function commissionRule(a: Pick<Agent, 'commission_type' | 'commission_value'>): string {
  return a.commission_type === 'percent'
    ? `${num(a.commission_value, 2)}% bron narxidan`
    : `${num(a.commission_value, 2)} har yo'lovchiga (bron valyutasida)`
}

export function AgentsPage() {
  const { data, error, reload } = useApi<Agent[]>('/agents')
  const [editing, setEditing] = useState<Agent | 'new' | null>(null)
  const [copied, setCopied] = useState<number | null>(null)

  async function copy(a: Agent) {
    await navigator.clipboard?.writeText(a.referral_link ?? a.referral_code).catch(() => {})
    setCopied(a.id)
    setTimeout(() => setCopied(null), 1500)
  }

  return (
    <section className="page">
      <div className="page-head">
        <h1 className="page-title">Agentlar</h1>
        <button className="btn btn-primary" onClick={() => setEditing('new')}>+ Yangi agent</button>
      </div>
      {error && <p className="form-error">{error}</p>}
      {data?.length === 0 && <div className="card"><p className="muted">Hali agent yo'q</p></div>}

      <div className="agent-grid">
        {data?.map((a) => (
          <div key={a.id} className={`card agent ${a.is_active ? '' : 'is-inactive'}`}>
            <div className="pkg-head">
              <div>
                <h2 className="pkg-name">
                  {a.full_name}
                  {!a.is_active && <Badge tone="muted">O'chirilgan</Badge>}
                </h2>
                <div className="muted small"><a href={`tel:${a.phone}`}>{a.phone}</a> · {commissionRule(a)}</div>
              </div>
              <button className="btn btn-sm" onClick={() => setEditing(a)}>Tahrirlash</button>
            </div>

            <dl className="agent-stats">
              <div><dt>Mijozlar</dt><dd>{a.clients_count}</dd></div>
              <div><dt>Bronlar</dt><dd>{a.bookings_count}</dd></div>
              <div><dt>Sotuv</dt><dd>{moneyOf(a.sales)}</dd></div>
              <div><dt>To'lanishi kerak</dt><dd className="strong">{moneyOf(a.commission_due)}</dd></div>
              <div><dt>To'langan</dt><dd>{moneyOf(a.commission_paid)}</dd></div>
            </dl>

            <div className="agent-foot">
              <span className="small">
                Referal: <span className="mono">{a.referral_link ?? a.referral_code}</span>{' '}
                <button className="link-btn small" onClick={() => copy(a)}>{copied === a.id ? 'Nusxa olindi' : 'Nusxa olish'}</button>
              </span>
              <Link className="small" to={`/commissions?agent_id=${a.id}`}>Komissiyalari →</Link>
            </div>
          </div>
        ))}
      </div>

      <Dialog open={editing !== null} title={editing === 'new' ? 'Yangi agent' : 'Agentni tahrirlash'} onClose={() => setEditing(null)}>
        {editing !== null && (
          <AgentForm agent={editing === 'new' ? undefined : editing} onSaved={async () => { setEditing(null); await reload() }} />
        )}
      </Dialog>
    </section>
  )
}

function AgentForm({ agent, onSaved }: { agent?: Agent; onSaved: () => void }) {
  const [f, setF] = useState({
    full_name: agent?.full_name ?? '',
    phone: agent?.phone ?? '',
    password: '',
    commission_type: agent?.commission_type ?? 'percent',
    commission_value: agent ? String(Number(agent.commission_value)) : '5',
    referral_code: '',
    is_active: agent?.is_active ?? true,
  })
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    const body: Record<string, unknown> = {
      full_name: f.full_name,
      phone: f.phone,
      commission_type: f.commission_type,
      commission_value: f.commission_value,
    }
    if (f.password) body.password = f.password
    if (agent) body.is_active = f.is_active
    else if (f.referral_code) body.referral_code = f.referral_code
    try {
      await api(agent ? `/agents/${agent.id}` : '/agents', { method: agent ? 'PATCH' : 'POST', body: JSON.stringify(body) })
      onSaved()
    } catch (err) {
      setError(errText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <label className="field"><span>Ism familiya</span>
        <input className="input" value={f.full_name} onChange={set('full_name')} required minLength={2} autoFocus />
      </label>
      <label className="field"><span>Telefon (panelga kirish logini)</span>
        <input className="input" type="tel" inputMode="tel" value={f.phone} onChange={set('phone')} placeholder="90 123 45 67" required />
      </label>
      <label className="field"><span>{agent ? "Yangi parol (o'zgartirmasangiz bo'sh qoldiring)" : 'Parol'}</span>
        <input className="input" type="text" autoComplete="new-password" value={f.password} onChange={set('password')} minLength={8} required={!agent} placeholder="kamida 8 belgi" />
      </label>
      <fieldset className="plain">
        <legend className="small muted">Komissiya</legend>
        <div className="segmented" role="radiogroup" aria-label="Komissiya turi">
          {(['percent', 'fixed'] as const).map((t) => (
            <button key={t} type="button" role="radio" aria-checked={f.commission_type === t} aria-selected={f.commission_type === t}
              onClick={() => setF({ ...f, commission_type: t })}>
              {t === 'percent' ? 'Foiz' : "Har yo'lovchiga summa"}
            </button>
          ))}
        </div>
        <label className="field"><span>{f.commission_type === 'percent' ? 'Bron narxidan foiz (%)' : "Bir yo'lovchi uchun summa (bron valyutasida)"}</span>
          <input className="input" inputMode="decimal" value={f.commission_value} onChange={(e) => setF({ ...f, commission_value: e.target.value.replace(',', '.') })} required />
        </label>
        {agent && <p className="muted small">O'zgarish faqat bundan keyin hisoblanadigan komissiyalarga ta'sir qiladi.</p>}
      </fieldset>
      {!agent && (
        <label className="field"><span>Referal kod (ixtiyoriy, bo'sh qolsa avtomatik)</span>
          <input className="input" value={f.referral_code} onChange={set('referral_code')} placeholder="anvar" pattern="[A-Za-z0-9_]{3,32}" />
        </label>
      )}
      {agent && (
        <label className="check">
          <input type="checkbox" checked={f.is_active} onChange={(e) => setF({ ...f, is_active: e.target.checked })} />
          <span>Faol (o'chirilsa panelga kira olmaydi, mijozlari va bronlari saqlanadi)</span>
        </label>
      )}
      <ErrorText error={error} />
      <button className="btn btn-primary" disabled={busy}>{busy ? 'Saqlanmoqda…' : 'Saqlash'}</button>
    </form>
  )
}
