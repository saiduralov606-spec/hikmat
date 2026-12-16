import { useState } from 'react'
import { Link } from 'react-router-dom'
import { StatTile } from '../components/ui'
import { moneyOf, num } from '../lib/format'
import type { AgentHome } from '../lib/types'
import { useApi } from '../lib/useApi'

const MONTHS = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']

/**
 * Agent bosh sahifasi (dizayndagi Agent.png): referal havola va shu oy natijalari.
 * Ma'lumot faqat shu agentniki — backend `GET /agents/me` agent_id bo'yicha oladi.
 */
export function AgentHomePage() {
  const { data, error, reload } = useApi<AgentHome>('/agents/me')

  if (!data) {
    return (
      <section className="page">
        <h1 className="page-title">Bosh sahifa</h1>
        {error ? (
          <div className="card error-box" role="alert">
            <span>{error}</span>
            <button className="btn btn-ghost" onClick={() => reload()}>
              Qayta urinish
            </button>
          </div>
        ) : (
          <p className="muted">Yuklanmoqda…</p>
        )}
      </section>
    )
  }

  const a = data.agent
  const firstName = a.full_name.split(' ')[0]
  const month = MONTHS[new Date().getMonth()]
  // Belgilangan komissiya bron valyutasida hisoblanadi — bu yerda valyuta belgisiz
  const rate = a.commission_type === 'percent' ? `${num(a.commission_value)}%` : `${num(a.commission_value)} har yo'lovchiga`

  return (
    <section className="page">
      <div className="page-head">
        <div>
          <h1 className="page-title">Salom, {firstName}!</h1>
          <p className="muted">
            {month[0].toUpperCase() + month.slice(1)} natijalaringiz · komissiya {rate}
          </p>
        </div>
        <div className="head-actions">
          <Link to="/clients?new=1" className="btn btn-ghost">
            + Yangi mijoz
          </Link>
          <Link to="/bookings/new" className="btn btn-primary">
            Bron yaratish
          </Link>
        </div>
      </div>

      <ReferralCard link={a.referral_link} code={a.referral_code} newClients={data.new_clients_month} />

      <div className="kpis">
        <StatTile label="Shu oy sotuvlar" value={num(data.month_bookings)} note={`${data.month_passengers} ta yo'lovchi`} />
        <StatTile
          label="Sotuv summasi"
          value={moneyOf(data.month_sales)}
          note={data.month_bookings ? `shundan to'langan ${moneyOf(data.month_paid)}` : 'shu oy hali bron yo\'q'}
        />
        <StatTile label="Komissiya hisoblandi" value={moneyOf(a.commission_due)} note="to'lanmagan, to'liq to'langan bronlardan" />
        <StatTile label="Komissiya to'landi" value={moneyOf(a.commission_paid)} note="jami" />
      </div>

      <p className="muted small">
        Komissiya bron to'liq to'langanda hisoblanadi va direktor tasdiqlagach to'lanadi. Batafsil:{' '}
        <Link to="/commissions">Komissiyalar</Link>.
      </p>
    </section>
  )
}

function ReferralCard({ link, code, newClients }: { link: string | null; code: string; newClients: number }) {
  const [copied, setCopied] = useState(false)
  const text = link ?? `ag_${code}`
  const canShare = Boolean(link && typeof navigator.share === 'function')

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      window.prompt('Havolani nusxalang:', text)
    }
  }

  return (
    <div className="card ref-card">
      <div className="ref-body">
        <div className="tile-label">Sizning referal havolangiz</div>
        <div className="ref-link mono">{link ? link.replace(/^https:\/\//, '') : `Kod: ag_${code}`}</div>
        <p className="muted small">
          Shu havola orqali botga kirgan yangi mijoz avtomatik sizga yoziladi. Bu oy sizga {newClients} ta yangi mijoz yozildi.
          {!link && ' Havola hali sozlanmagan (bot nomi berilmagan) — direktorga ayting.'}
        </p>
      </div>
      <div className="ref-actions">
        <button className="btn btn-primary" onClick={copy} aria-live="polite">
          {copied ? 'Nusxa olindi ✓' : 'Nusxa olish'}
        </button>
        {canShare && (
          <button
            className="btn btn-ghost"
            onClick={() => navigator.share({ title: 'Hikmat Travel', text: 'Umra paketlari — Hikmat Travel', url: link! }).catch(() => {})}
          >
            Ulashish
          </button>
        )}
      </div>
    </div>
  )
}
