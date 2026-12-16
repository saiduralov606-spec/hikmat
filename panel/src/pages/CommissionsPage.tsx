import { useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Badge, Dialog, ErrorText } from '../components/ui'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { day, dayOf, moneyList } from '../lib/format'
import { COMMISSION_TITLE } from '../lib/labels'
import type { Commission } from '../lib/types'
import { errText, useApi } from '../lib/useApi'

type Tab = 'calculated' | 'approved' | 'paid' | 'cancelled' | 'all'

function totals(items: Commission[]): string {
  const sums: Record<string, string> = {}
  for (const c of items) sums[c.currency] = String(Number(sums[c.currency] ?? 0) + Number(c.amount))
  return moneyList(sums).join(' + ')
}

export function CommissionsPage() {
  const { me } = useAuth()
  const role = me!.role
  const isAgent = role === 'agent'
  const [params, setParams] = useSearchParams()
  const defaultTab: Tab = isAgent ? 'all' : role === 'cashier' ? 'approved' : 'calculated'
  const tab = (params.get('tab') as Tab) ?? defaultTab
  const agentId = params.get('agent_id') ?? ''
  const { data, error, reload } = useApi<Commission[]>('/commissions')
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [confirm, setConfirm] = useState<'approve' | 'pay' | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const all = useMemo(() => data ?? [], [data])
  const agents = useMemo(() => [...new Map(all.map((c) => [c.agent_id, c.agent_name])).entries()], [all])
  const byAgent = all.filter((c) => !agentId || String(c.agent_id) === agentId)
  const items = byAgent.filter((c) => tab === 'all' || c.status === tab)
  const count = (s: Tab) => byAgent.filter((c) => s === 'all' || c.status === s).length

  // Qaysi qatorda harakat bor: direktor tasdiqlaydi, kassir/direktor to'laydi
  const action: 'approve' | 'pay' | null =
    tab === 'calculated' && role === 'director' ? 'approve'
      : tab === 'approved' && (role === 'director' || role === 'cashier') ? 'pay'
        : null
  const selectable = (c: Commission) => action === 'approve' ? c.booking_payment_status === 'paid' && c.booking_status !== 'cancelled' : !!action
  const chosen = items.filter((c) => selected.has(c.id))

  function update(patch: Record<string, string>) {
    const next = new URLSearchParams(params)
    for (const [k, v] of Object.entries(patch)) {
      if (v) next.set(k, v)
      else next.delete(k)
    }
    setParams(next, { replace: true })
    setSelected(new Set())
  }

  function toggle(id: number) {
    const next = new Set(selected)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    setSelected(next)
  }

  const tabs: Tab[] = isAgent ? ['all', 'calculated', 'approved', 'paid'] : ['calculated', 'approved', 'paid', 'cancelled']

  return (
    <section className="page">
      <div className="page-head">
        <h1 className="page-title">{isAgent ? 'Mening komissiyam' : 'Komissiyalar'}</h1>
        {!isAgent && agents.length > 0 && (
          <select className="input select-inline" value={agentId} onChange={(e) => update({ agent_id: e.target.value })} aria-label="Agent">
            <option value="">Barcha agentlar</option>
            {agents.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
          </select>
        )}
      </div>

      {isAgent && data && (
        <div className="kpis kpis-3">
          <div className="card tile">
            <div className="tile-label">To'lanishi kutilmoqda</div>
            <div className="tile-value">{totals(all.filter((c) => c.status === 'calculated' || c.status === 'approved'))}</div>
            <div className="tile-note">Direktor tasdiqlagach kassir to'laydi</div>
          </div>
          <div className="card tile">
            <div className="tile-label">To'langan</div>
            <div className="tile-value">{totals(all.filter((c) => c.status === 'paid'))}</div>
          </div>
          <div className="card tile">
            <div className="tile-label">Komissiya qanday hisoblanadi</div>
            <div className="tile-note">Mijoz bronni to'liq to'lagach hisoblanadi. Bron bekor qilinsa, komissiya ham bekor bo'ladi.</div>
          </div>
        </div>
      )}

      <div className="segmented" role="tablist">
        {tabs.map((t) => (
          <button key={t} role="tab" aria-selected={tab === t} onClick={() => update({ tab: t === defaultTab ? '' : t })}>
            {t === 'all' ? 'Hammasi' : COMMISSION_TITLE[t]} <span className="tab-n">{count(t)}</span>
          </button>
        ))}
      </div>

      {notice && (
        <div className="card notice" role="status">
          {notice}
          <button className="btn btn-ghost" onClick={() => setNotice(null)}>Yopish</button>
        </div>
      )}

      <div className="card">
        {error && <p className="form-error">{error}</p>}
        {data && items.length === 0 && <p className="muted">Bu bo'limda komissiya yo'q</p>}
        {items.length > 0 && (
          <>
            <div className="list-head">
              <span className="small">
                {items.length} ta · jami <strong>{totals(items)}</strong>
              </span>
              {action && (
                <span className="actions">
                  <button className="btn btn-ghost btn-sm" onClick={() => setSelected(new Set(items.filter(selectable).map((c) => c.id)))}>Hammasini tanlash</button>
                  <button className="btn btn-primary btn-sm" disabled={chosen.length === 0} onClick={() => setConfirm(action)}>
                    {action === 'approve' ? 'Tasdiqlash' : "To'landi deb belgilash"}{chosen.length ? ` (${chosen.length})` : ''}
                  </button>
                </span>
              )}
            </div>
            <div className="table-wrap">
              <table className="table table-commissions">
                <thead>
                  <tr>
                    {action && <th aria-label="Tanlash" />}
                    <th>Bron</th>
                    {!isAgent && <th>Agent</th>}
                    <th className="num">Komissiya</th>
                    <th>Holat</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((c) => (
                    <tr key={c.id} className={selected.has(c.id) ? 'is-selected' : ''}>
                      {action && (
                        <td className="c-check">
                          <input type="checkbox" checked={selected.has(c.id)} disabled={!selectable(c)} onChange={() => toggle(c.id)} aria-label={`${c.booking_code} tanlash`} />
                        </td>
                      )}
                      <td className="c-booking">
                        {isAgent ? <span className="mono strong">{c.booking_code}</span> : <Link className="mono strong" to={`/bookings/${c.booking_id}`}>{c.booking_code}</Link>}
                        <div className="muted small">{c.client_name} · {c.package_name}, {day(c.departure_date)}</div>
                      </td>
                      {!isAgent && <td className="c-agent">{c.agent_name}</td>}
                      <td className="num c-amount strong">{moneyList({ [c.currency]: c.amount }).join('')}</td>
                      <td className="c-state">
                        <div className="badges">
                          <Badge tone={c.status === 'paid' ? 'good' : c.status === 'cancelled' ? 'muted' : c.status === 'approved' ? 'accent' : 'neutral'}>{COMMISSION_TITLE[c.status]}</Badge>
                          {c.status === 'calculated' && c.booking_payment_status !== 'paid' && <Badge tone="critical">Bron to'liq to'lanmagan</Badge>}
                        </div>
                        <div className="muted small">
                          {c.paid_at ? `to'landi ${dayOf(c.paid_at)}` : c.approved_at ? `tasdiqlandi ${dayOf(c.approved_at)}` : `hisoblandi ${dayOf(c.created_at)}`}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>

      <Dialog open={confirm !== null} title={confirm === 'approve' ? 'Komissiyalarni tasdiqlash' : "Komissiya to'landi"} onClose={() => setConfirm(null)}>
        {confirm && (
          <ConfirmForm
            kind={confirm}
            items={chosen}
            onDone={async (n) => {
              setConfirm(null)
              setSelected(new Set())
              await reload()
              setNotice(confirm === 'approve' ? `${n} ta komissiya tasdiqlandi — endi kassir to'laydi` : `${n} ta komissiya to'langan deb belgilandi`)
            }}
          />
        )}
      </Dialog>
    </section>
  )
}

function ConfirmForm({ kind, items, onDone }: { kind: 'approve' | 'pay'; items: Commission[]; onDone: (n: number) => Promise<void> }) {
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const byAgent = [...new Set(items.map((c) => c.agent_name))].map((name) => ({
    name,
    total: totals(items.filter((c) => c.agent_name === name)),
    n: items.filter((c) => c.agent_name === name).length,
  }))

  async function submit() {
    setBusy(true)
    setError(null)
    try {
      await api(`/commissions/${kind}`, { method: 'POST', body: JSON.stringify({ ids: items.map((c) => c.id) }) })
      await onDone(items.length)
    } catch (err) {
      setError(errText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="form">
      <p className="small">
        {kind === 'approve'
          ? "Tasdiqlangan komissiyani kassir agentga to'laydi."
          : "Pulni agentga berganingizdan keyin belgilang. Bu qaytarib bo'lmaydigan yozuv."}
      </p>
      <ul className="confirm-list">
        {byAgent.map((a) => (
          <li key={a.name}><span>{a.name} <span className="muted small">({a.n} ta bron)</span></span><strong>{a.total}</strong></li>
        ))}
      </ul>
      <ErrorText error={error} />
      <button className="btn btn-primary" disabled={busy} onClick={submit}>
        {busy ? 'Saqlanmoqda…' : kind === 'approve' ? 'Tasdiqlash' : "To'landi"}
      </button>
    </div>
  )
}
