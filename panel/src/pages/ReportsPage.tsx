import { useState } from 'react'
import { ErrorText } from '../components/ui'
import { download } from '../lib/api'
import { useAuth } from '../lib/auth'
import { day, todayIso } from '../lib/format'
import { GROUP_STATUS } from '../lib/labels'
import type { Group } from '../lib/types'
import { errText, useApi } from '../lib/useApi'

function monthStart(): string {
  return todayIso().slice(0, 8) + '01'
}

/** Bitta yuklab olish tugmasi: o'z holati va xatosi bilan. */
function DownloadButton({ path, label, primary, disabled }: { path: string; label: string; primary?: boolean; disabled?: boolean }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  async function run() {
    setBusy(true)
    setError(null)
    try {
      await download(path)
    } catch (err) {
      setError(errText(err))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="dl">
      <button className={`btn ${primary ? 'btn-primary' : ''}`} disabled={busy || disabled} onClick={run}>
        {busy ? 'Tayyorlanmoqda…' : label}
      </button>
      <ErrorText error={error} />
    </div>
  )
}

function Period(props: { from: string; to: string; onChange: (from: string, to: string) => void }) {
  return (
    <div className="row-2">
      <label className="field"><span>Dan</span>
        <input className="input" type="date" value={props.from} max={props.to} onChange={(e) => props.onChange(e.target.value, props.to)} />
      </label>
      <label className="field"><span>Gacha</span>
        <input className="input" type="date" value={props.to} min={props.from} onChange={(e) => props.onChange(props.from, e.target.value)} />
      </label>
    </div>
  )
}

export function ReportsPage() {
  const { me } = useAuth()
  const role = me!.role
  const canGroups = role === 'director' || role === 'manager'
  const canPayments = role === 'director' || role === 'cashier'
  const canCommissions = role === 'director'

  const groups = useApi<Group[]>(canGroups ? '/groups' : null)
  const [groupId, setGroupId] = useState('')
  const [pay, setPay] = useState({ from: monthStart(), to: todayIso() })
  const [com, setCom] = useState({ from: monthStart(), to: todayIso() })

  // Yaqin guruh birinchi tanlanadi
  const today = todayIso()
  const list = groups.data ?? []
  const selected = groupId || String(list.find((g) => g.return_date >= today)?.id ?? list[0]?.id ?? '')

  return (
    <section className="page page-narrow">
      <h1 className="page-title">Hisobotlar</h1>
      <p className="muted small">Excel fayl yuklab olinadi. Har bir yuklab olish qayd etiladi: kim, qachon, qaysi hisobot.</p>

      {canGroups && (
        <div className="card form">
          <h2 className="card-title">Guruh bo'yicha</h2>
          {groups.error && <p className="form-error">{groups.error}</p>}
          <label className="field"><span>Guruh</span>
            <select className="input" value={selected} onChange={(e) => setGroupId(e.target.value)}>
              {list.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.package_name} — {day(g.departure_date, true)} ({GROUP_STATUS[g.status] ?? g.status}, {g.reserved_seats}/{g.total_seats})
                </option>
              ))}
            </select>
          </label>
          <div className="report-list">
            <div className="report">
              <div>
                <div className="strong">Guruh ro'yxati</div>
                <div className="muted small">Bronlar, mijozlar, telefonlar, to'lov holati va qoldiq</div>
              </div>
              <DownloadButton path={`/reports/group.xlsx?group_id=${selected}`} label="Yuklab olish" disabled={!selected} />
            </div>
            <div className="report">
              <div>
                <div className="strong">Viza ro'yxati</div>
                <div className="muted small">Pasportdagidek ism, jinsi, tug'ilgan sana, pasport raqami va muddati. Shaxsiy ma'lumot — faqat viza topshirish uchun.</div>
              </div>
              <DownloadButton path={`/reports/visa.xlsx?group_id=${selected}`} label="Yuklab olish" disabled={!selected} />
            </div>
            <div className="report">
              <div>
                <div className="strong">Rooming list</div>
                <div className="muted small">Mehmonxona uchun: xona turi, oila (bron), yo'lovchilar</div>
              </div>
              <DownloadButton path={`/reports/rooming.xlsx?group_id=${selected}`} label="Yuklab olish" disabled={!selected} />
            </div>
          </div>
        </div>
      )}

      {canPayments && (
        <div className="card form">
          <h2 className="card-title">To'lovlar</h2>
          <p className="muted small">Tasdiqlangan kirim va qaytarishlar, valyutalar bo'yicha jami bilan</p>
          <Period from={pay.from} to={pay.to} onChange={(from, to) => setPay({ from, to })} />
          <DownloadButton path={`/reports/payments.xlsx?date_from=${pay.from}&date_to=${pay.to}`} label="Yuklab olish" primary disabled={!pay.from || !pay.to} />
        </div>
      )}

      {canCommissions && (
        <div className="card form">
          <h2 className="card-title">Agentlar komissiyasi</h2>
          <p className="muted small">Har bir bron bo'yicha va agentlar kesimida jami (hisoblangan, to'lash kerak, to'langan)</p>
          <Period from={com.from} to={com.to} onChange={(from, to) => setCom({ from, to })} />
          <DownloadButton path={`/reports/commissions.xlsx?date_from=${com.from}&date_to=${com.to}`} label="Yuklab olish" primary disabled={!com.from || !com.to} />
        </div>
      )}
    </section>
  )
}
