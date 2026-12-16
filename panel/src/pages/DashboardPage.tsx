import { lazy, Suspense, useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, ApiError } from '../lib/api'
import { StatTile, StatusCritical } from '../components/ui'
import type { Granularity, SeriesPoint } from '../components/RevenueChart'
import { dateTime, day, dayOf, daysFrom, money, num, todayIso } from '../lib/format'
import { BOOKING_STATUS } from '../lib/labels'

/*
 * Dashboard — hamma raqam backenddan (GET /dashboard/overview), hisob-kitob
 * backend/app/services/dashboard_service.py da. Bu yerda faqat ko'rsatish.
 */

type Preset = 'today' | 'week' | 'month' | 'last_month' | 'year' | 'custom'

type Overview = {
  generated_at: string
  today: string
  currency: 'USD'
  usd_rate: string | null
  rate_missing: boolean
  preset: Preset
  start: string
  end: string
  prev_start: string
  prev_end: string
  granularity: Granularity
  hero: {
    revenue: string
    prev_revenue: string
    change_pct: string | null
    today_revenue: string
    expenses: string
    refunds: string
    commissions_paid: string
    net: string
  }
  kpis: {
    debt: string
    debtors: number
    overdue: number
    pending_count: number
    pending_amount: string
    docs_incomplete: number
    docs_stage: number
    new_bookings_today: number
    new_bookings_period: number
    clients_total: number
    clients_new_period: number
    active_bookings: number
    active_passengers: number
  }
  series: SeriesPoint[]
  statuses: { status: string; count: number }[]
  payment_split: { paid: number; partial: number; unpaid: number }
  groups: {
    id: number
    package_name: string
    departure_date: string
    total_seats: number
    reserved_seats: number
    free_seats: number
    fill_pct: string
    status: 'open' | 'full' | 'closed'
  }[]
  agents: {
    rank: number
    agent_id: number
    name: string
    clients: number
    bookings: number
    passengers: number
    sales: string
    commission: string
  }[]
  debtors: {
    booking_id: number
    code: string | null
    client_name: string
    client_phone: string | null
    departure_date: string
    payment_due_date: string
    balance: string
    currency: string
    overdue: boolean
  }[]
  audience: Audience
}

type Audience = {
  total: number
  new_today: number
  new_period: number
  active_now: number
  active_now_minutes: number
  active_today: number
  active_week: number
  registered: number
  miniapp_total: number
  miniapp_today: number
  recent: {
    telegram_id: number
    name: string
    username: string | null
    first_seen_at: string
    last_seen_at: string
    registered: boolean
    miniapp: boolean
  }[]
}

const PRESETS: { value: Preset; label: string }[] = [
  { value: 'today', label: 'Bugun' },
  { value: 'week', label: 'Shu hafta' },
  { value: 'month', label: 'Shu oy' },
  { value: 'last_month', label: "O'tgan oy" },
  { value: 'year', label: 'Shu yil' },
  { value: 'custom', label: 'Oraliq' },
]
const GRANULARITY: { value: Granularity; label: string }[] = [
  { value: 'day', label: 'Kun' },
  { value: 'week', label: 'Hafta' },
  { value: 'month', label: 'Oy' },
  { value: 'year', label: 'Yil' },
]
const REFRESH_MS = 45_000
// Grafik kutubxonasi og'ir — faqat dashboard ochilganda yuklanadi
const RevenueChart = lazy(() => import('../components/RevenueChart').then((m) => ({ default: m.RevenueChart })))

function range(a: string, b: string): string {
  return a === b ? day(a) : `${day(a)} – ${day(b)}`
}

const usd = (v: string | number) => money(v, 'USD')

export function DashboardPage() {
  const [params, setParams] = useSearchParams()
  const preset = (params.get('period') as Preset) || 'month'
  const start = params.get('start') ?? ''
  const end = params.get('end') ?? ''
  const gran = (params.get('g') as Granularity | null) ?? null

  const [data, setData] = useState<Overview | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const seq = useRef(0)

  const query = new URLSearchParams({ period: preset })
  if (preset === 'custom') {
    if (start) query.set('start', start)
    if (end) query.set('end', end)
  }
  if (gran) query.set('granularity', gran)
  const qs = query.toString()
  const ready = preset !== 'custom' || Boolean(start && end)

  const load = useCallback(async () => {
    if (!ready) return
    const id = ++seq.current
    setLoading(true)
    try {
      const d = await api<Overview>(`/dashboard/overview?${qs}`)
      if (id !== seq.current) return // filtr almashgan — eski javob kerak emas
      setData(d)
      setError(null)
    } catch (e) {
      if (id !== seq.current) return
      setError(e instanceof ApiError ? e.message : 'Kutilmagan xatolik')
    } finally {
      if (id === seq.current) setLoading(false)
    }
  }, [qs, ready])

  // Filtr o'zgarganda, har 45 soniyada va sahifaga qaytganda yangilanadi (yashirin tabda emas)
  useEffect(() => {
    void load()
    const tick = () => {
      if (document.visibilityState === 'visible') void load()
    }
    const t = window.setInterval(tick, REFRESH_MS)
    document.addEventListener('visibilitychange', tick)
    window.addEventListener('focus', tick)
    return () => {
      window.clearInterval(t)
      document.removeEventListener('visibilitychange', tick)
      window.removeEventListener('focus', tick)
    }
  }, [load])

  function setFilter(next: Record<string, string | null>) {
    // Funksional yangilash: ketma-ket tez bosishda oldingi tanlov yo'qolmaydi
    setParams(
      (prev) => {
        const p = new URLSearchParams(prev)
        for (const [k, v] of Object.entries(next)) {
          if (v) p.set(k, v)
          else p.delete(k)
        }
        return p
      },
      { replace: true },
    )
  }

  function choosePreset(p: Preset) {
    if (p === 'custom') {
      const t = todayIso()
      const from = new Date(Date.now() - 29 * 86_400_000).toLocaleDateString('en-CA')
      setFilter({ period: 'custom', start: start || from, end: end || t, g: null })
    } else {
      setFilter({ period: p, start: null, end: null, g: null })
    }
  }

  return (
    <section className={`page dashboard ${loading && data ? 'is-refreshing' : ''}`} aria-busy={loading}>
      <div className="page-head">
        <div>
          <h1 className="page-title">Dashboard</h1>
          <p className="muted">
            {data ? `Bugun, ${day(data.today, false)}` : 'Kompaniyaning moliyaviy va operatsion holati'}
          </p>
        </div>
        <div className="refresh">
          {data && (
            <span className="muted small" aria-live="polite">
              Yangilandi {new Date(data.generated_at).toLocaleTimeString('en-GB')}
            </span>
          )}
          <button className="btn btn-ghost" onClick={() => void load()} disabled={loading || !ready}>
            {loading ? 'Yangilanmoqda…' : 'Yangilash'}
          </button>
        </div>
      </div>

      {/* Filtr — bitta qator, hamma ko'rsatkichdan yuqorida */}
      <div className="filters-row">
        <div className="segmented" role="tablist" aria-label="Davr">
          {PRESETS.map((p) => (
            <button
              key={p.value}
              role="tab"
              aria-selected={preset === p.value}
              onClick={() => choosePreset(p.value)}
            >
              {p.label}
            </button>
          ))}
        </div>
        {preset === 'custom' && (
          <CustomRange start={start} end={end} onApply={(s, e) => setFilter({ start: s, end: e })} />
        )}
      </div>

      {error && <ErrorBox message={error} onRetry={() => void load()} />}

      {!data ? (
        !error && <p className="muted">Yuklanmoqda…</p>
      ) : (
        <>
          {data.rate_missing && (
            <div className="card warn-box" role="status">
              So&apos;mdagi ba&apos;zi summalar USD ga o&apos;tkazilmadi: dollar kursi kiritilmagan. Kursni
              «Sozlamalar» sahifasida kiriting.
            </div>
          )}
          <Hero data={data} />
          <Kpis data={data} />
          <AudienceCard data={data} />

          <div className="card">
            <div className="card-head">
              <div>
                <h2 className="card-title">Tushum, xarajat va sof foyda</h2>
                <p className="muted small card-sub">USD · {range(data.series[0].start, data.end)}</p>
              </div>
              <div className="segmented segmented-sm" role="tablist" aria-label="Grafik qadami">
                {GRANULARITY.map((g) => (
                  <button
                    key={g.value}
                    role="tab"
                    aria-selected={data.granularity === g.value}
                    onClick={() => setFilter({ g: g.value })}
                  >
                    {g.label}
                  </button>
                ))}
              </div>
            </div>
            <Suspense fallback={<div className="chart-box muted small">Grafik yuklanmoqda…</div>}>
              <RevenueChart series={data.series} granularity={data.granularity} />
            </Suspense>
            <p className="muted small chart-note">
              Tushum — tasdiqlangan to&apos;lovlar. Xarajat — mijozga qaytarilgan pul va agentlarga to&apos;langan
              komissiya (mehmonxona, aviachipta xarajatlari tizimda yuritilmaydi).
            </p>
          </div>

          <div className="grid-2">
            <StatusCard data={data} />
            <GroupsCard groups={data.groups} today={data.today} />
          </div>

          <AgentsCard data={data} />
          <DebtorsCard debtors={data.debtors} today={data.today} />
        </>
      )}
    </section>
  )
}

function CustomRange(props: { start: string; end: string; onApply: (s: string, e: string) => void }) {
  const [s, setS] = useState(props.start)
  const [e, setE] = useState(props.end)
  const bad = !s || !e || s > e
  function submit(ev: FormEvent) {
    ev.preventDefault()
    if (!bad) props.onApply(s, e)
  }
  return (
    <form className="custom-range" onSubmit={submit}>
      <label>
        <span className="sr-only">Boshlanish</span>
        <input type="date" value={s} max={e || undefined} onChange={(x) => setS(x.target.value)} required />
      </label>
      <span aria-hidden>–</span>
      <label>
        <span className="sr-only">Tugash</span>
        <input type="date" value={e} min={s || undefined} onChange={(x) => setE(x.target.value)} required />
      </label>
      <button className="btn btn-primary btn-sm" disabled={bad}>
        Ko&apos;rsatish
      </button>
    </form>
  )
}

function ErrorBox({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="card error-box" role="alert">
      <span>{message}</span>
      <button className="btn btn-ghost" onClick={onRetry}>
        Qayta urinish
      </button>
    </div>
  )
}

function Delta({ pct, prev, label }: { pct: string | null; prev: string; label: string }) {
  if (pct === null) {
    return <span className="delta delta-flat">O&apos;tgan davrda tushum yo&apos;q ({label})</span>
  }
  const v = Number(pct)
  const up = v > 0
  const flat = v === 0
  return (
    <span className={`delta ${flat ? 'delta-flat' : up ? 'delta-up' : 'delta-down'}`}>
      {!flat && (
        <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden>
          <path d={up ? 'M6 2 11 9H1z' : 'M6 10 1 3h10z'} fill="currentColor" />
        </svg>
      )}
      <strong>
        {up ? '+' : flat ? '' : '−'}
        {num(Math.abs(v), Math.abs(v) % 1 ? 1 : 0)}%
      </strong>
      <span className="delta-ctx">
        o&apos;tgan davrga nisbatan ({label}: {usd(prev)})
      </span>
    </span>
  )
}

function Hero({ data }: { data: Overview }) {
  const h = data.hero
  const title = PRESETS.find((p) => p.value === data.preset)?.label ?? ''
  return (
    <div className="hero card">
      <div className="tile-label">
        Tushum · {data.preset === 'custom' ? range(data.start, data.end) : `${title.toLowerCase()} (${range(data.start, data.end)})`}
      </div>
      <div className="hero-value">{usd(h.revenue)}</div>
      <Delta pct={h.change_pct} prev={h.prev_revenue} label={range(data.prev_start, data.prev_end)} />
      <dl className="hero-stats">
        <div>
          <dt>Bugun</dt>
          <dd>{usd(h.today_revenue)}</dd>
        </div>
        <div>
          <dt>Xarajat</dt>
          <dd title={`Qaytarilgan: ${usd(h.refunds)} · komissiya: ${usd(h.commissions_paid)}`}>{usd(h.expenses)}</dd>
        </div>
        <div>
          <dt>Sof foyda</dt>
          <dd className={Number(h.net) < 0 ? 'neg' : ''}>{usd(h.net)}</dd>
        </div>
      </dl>
    </div>
  )
}

function Kpis({ data }: { data: Overview }) {
  const k = data.kpis
  return (
    <div className="kpis kpis-6">
      <StatTile
        label="Umumiy qarzdorlik"
        value={usd(k.debt)}
        note={`${num(k.debtors)} ta bron`}
        alert={k.overdue > 0 ? `${k.overdue} tasining muddati o'tgan` : undefined}
      />
      <StatTile
        label="Tasdiq kutayotgan to'lovlar"
        value={num(k.pending_count)}
        note={k.pending_count ? `${usd(k.pending_amount)} · agentlar kiritgan` : 'agentlar kiritgan'}
      />
      <StatTile
        label="Hujjat yig'ilmoqda"
        value={num(k.docs_incomplete)}
        note={`hujjat bosqichidagi ${num(k.docs_stage)} ta brondan`}
      />
      <StatTile
        label="Bugungi yangi bronlar"
        value={num(k.new_bookings_today)}
        note={`tanlangan davrda: ${num(k.new_bookings_period)}`}
      />
      <StatTile
        label="Jami mijozlar"
        value={num(k.clients_total)}
        note={`tanlangan davrda +${num(k.clients_new_period)}`}
      />
      <StatTile
        label="Faol bronlar"
        value={num(k.active_bookings)}
        note={`${num(k.active_passengers)} yo'lovchi`}
      />
    </div>
  )
}

function StatusCard({ data }: { data: Overview }) {
  const max = Math.max(1, ...data.statuses.map((s) => s.count))
  const total = data.statuses.reduce((a, s) => a + s.count, 0)
  const split = data.payment_split
  const active = split.paid + split.partial + split.unpaid
  const pay = [
    { key: 'paid', label: "To'liq to'langan", n: split.paid },
    { key: 'partial', label: "Qisman to'langan", n: split.partial },
    { key: 'unpaid', label: "To'lov kutilmoqda", n: split.unpaid },
  ]
  return (
    <div className="card">
      <h2 className="card-title">Bronlar holati</h2>
      <p className="muted small card-sub">Tanlangan davrda yaratilgan {num(total)} ta bron</p>
      {total === 0 ? (
        <p className="muted">Bu davrda bron yo&apos;q</p>
      ) : (
        <>
          <ul className="hbars">
            {data.statuses.map((s) => (
              <li key={s.status} className="hbar-row">
                <span className="hbar-label">{BOOKING_STATUS[s.status] ?? s.status}</span>
                <span className="hbar-track">
                  {s.count > 0 && (
                    <span
                      className="hbar"
                      style={{ width: `${(s.count / max) * 100}%` }}
                      title={`${BOOKING_STATUS[s.status] ?? s.status}: ${s.count}`}
                    />
                  )}
                  <span className="hbar-value">{s.count}</span>
                </span>
              </li>
            ))}
          </ul>
          <h3 className="sub-title">To&apos;lov holati (bekor qilinganlarsiz)</h3>
          <ul className="meter-list">
            {pay.map((p) => {
              const pct = active ? (p.n / active) * 100 : 0
              return (
                <li key={p.key} className="meter-row">
                  <div className="meter-head">
                    <div className="meter-name">{p.label}</div>
                    <div className="meter-figure">
                      {p.n}
                      <span className="meter-figure-sub">{Math.round(pct)}%</span>
                    </div>
                  </div>
                  <div className="meter" role="img" aria-label={`${p.label}: ${p.n} ta, ${Math.round(pct)}%`}>
                    {p.n > 0 && <div className="meter-fill" style={{ width: `${pct}%` }} />}
                  </div>
                </li>
              )
            })}
          </ul>
        </>
      )}
    </div>
  )
}

function GroupsCard({ groups, today }: { groups: Overview['groups']; today: string }) {
  return (
    <div className="card">
      <h2 className="card-title">Guruhlar: joylar</h2>
      {groups.length === 0 ? (
        <p className="muted">Yaqin orada ketadigan guruh yo&apos;q</p>
      ) : (
        <ul className="meter-list">
          {groups.map((g) => {
            const left = daysFrom(g.departure_date, today)
            const pct = Number(g.fill_pct)
            return (
              <li key={g.id} className="meter-row">
                <div className="meter-head">
                  <div>
                    <div className="meter-name">{g.package_name}</div>
                    <div className="meter-sub">
                      {day(g.departure_date)} · {left === 0 ? 'bugun' : `${left} kun qoldi`}
                    </div>
                  </div>
                  <div className="meter-figure">
                    {g.reserved_seats}/{g.total_seats} · {num(pct, pct % 1 ? 1 : 0)}%
                    <span className="meter-figure-sub">
                      {g.status === 'full' || g.free_seats === 0 ? "to'ldi" : `${g.free_seats} bo'sh`}
                    </span>
                  </div>
                </div>
                <div
                  className="meter"
                  role="meter"
                  aria-valuemin={0}
                  aria-valuemax={g.total_seats}
                  aria-valuenow={g.reserved_seats}
                  aria-label={`${g.package_name}, ${day(g.departure_date)}: ${g.reserved_seats} / ${g.total_seats} joy band`}
                >
                  <div className="meter-fill" style={{ width: `${pct}%` }} />
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}

function AgentsCard({ data }: { data: Overview }) {
  const agents = data.agents
  const max = Math.max(1, ...agents.map((a) => Number(a.sales)))
  return (
    <div className="card">
      <h2 className="card-title">Agentlar reytingi</h2>
      <p className="muted small card-sub">{range(data.start, data.end)} · savdo summasi bo&apos;yicha</p>
      {agents.length === 0 ? (
        <p className="muted">Faol agent yo&apos;q</p>
      ) : (
        <div className="table-wrap">
          <table className="table table-agents">
            <thead>
              <tr>
                <th className="num">#</th>
                <th>Agent</th>
                <th className="num">Yangi mijozlar</th>
                <th className="num">Bronlar</th>
                <th>Savdo</th>
                <th className="num">Komissiya</th>
              </tr>
            </thead>
            <tbody>
              {agents.map((a) => (
                <tr key={a.agent_id}>
                  <td className="num mono">{a.rank}</td>
                  <td>
                    <div>{a.name}</div>
                    <div className="muted small">{a.passengers} yo&apos;lovchi</div>
                  </td>
                  <td className="num mono">{a.clients}</td>
                  <td className="num mono">{a.bookings}</td>
                  <td className="c-sales">
                    <span className="mono">{usd(a.sales)}</span>
                    <span className="sales-track" aria-hidden>
                      {Number(a.sales) > 0 && (
                        <span className="sales-bar" style={{ width: `${(Number(a.sales) / max) * 100}%` }} />
                      )}
                    </span>
                  </td>
                  <td className="num mono">{usd(a.commission)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function DebtorsCard({ debtors, today }: { debtors: Overview['debtors']; today: string }) {
  return (
    <div className="card">
      <h2 className="card-title">Qarzdorlar: to&apos;lov muddati bo&apos;yicha</h2>
      {debtors.length === 0 ? (
        <p className="muted">Qarzdor yo&apos;q</p>
      ) : (
        <div className="table-wrap">
          <table className="table table-debtors">
            <thead>
              <tr>
                <th>Mijoz</th>
                <th>Bron</th>
                <th className="num">Qoldiq</th>
                <th>To&apos;lov muddati</th>
              </tr>
            </thead>
            <tbody>
              {debtors.map((d) => {
                const diff = daysFrom(d.payment_due_date, today)
                return (
                  <tr key={d.booking_id}>
                    <td className="c-client">
                      <div>{d.client_name}</div>
                      {d.client_phone && (
                        <a className="muted small" href={`tel:${d.client_phone}`}>
                          {d.client_phone}
                        </a>
                      )}
                    </td>
                    <td className="c-booking">
                      <div className="mono">{d.code}</div>
                      <div className="muted small">ketish {day(d.departure_date)}</div>
                    </td>
                    <td className="num c-amount">{money(d.balance, d.currency)}</td>
                    <td className="c-due">
                      <div>{day(d.payment_due_date)}</div>
                      {d.overdue ? (
                        <StatusCritical text={`${-diff} kun o'tdi`} />
                      ) : (
                        <div className="muted small">{diff === 0 ? 'bugun' : `${diff} kun qoldi`}</div>
                      )}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

/** "hozir", "12 daqiqa oldin", "3 soat oldin", keyin sana va vaqt */
function ago(ts: string, now: string): string {
  const min = Math.floor((new Date(now).getTime() - new Date(ts).getTime()) / 60_000)
  if (min < 1) return 'hozir'
  if (min < 60) return `${min} daqiqa oldin`
  if (min < 24 * 60) return `${Math.floor(min / 60)} soat oldin`
  return dateTime(ts)
}

function AudienceCard({ data }: { data: Overview }) {
  const a = data.audience
  const regPct = a.total ? Math.round((a.registered / a.total) * 100) : 0
  return (
    <div className="card">
      <div className="card-head">
        <div>
          <h2 className="card-title">Foydalanuvchilar: bot va Mini App</h2>
          <p className="muted small card-sub">Botga yozgan yoki Mini App&apos;ni ochgan odamlar (xodimlarsiz)</p>
        </div>
        <span className={`live ${a.active_now > 0 ? 'is-live' : ''}`} aria-live="polite">
          Hozir faol: <strong>{num(a.active_now)}</strong>
        </span>
      </div>

      <dl className="audience-stats">
        <div>
          <dt>Jami kirganlar</dt>
          <dd>{num(a.total)}</dd>
          <div className="tile-note">
            bugun +{num(a.new_today)} · tanlangan davrda +{num(a.new_period)}
          </div>
        </div>
        <div>
          <dt>Hozir faol</dt>
          <dd>{num(a.active_now)}</dd>
          <div className="tile-note">oxirgi {a.active_now_minutes} daqiqada</div>
        </div>
        <div>
          <dt>Bugun kirgan</dt>
          <dd>{num(a.active_today)}</dd>
          <div className="tile-note">oxirgi 7 kunda: {num(a.active_week)}</div>
        </div>
        <div>
          <dt>Ro&apos;yxatdan o&apos;tgan</dt>
          <dd>{num(a.registered)}</dd>
          <div className="tile-note">telefon yuborgan · {regPct}%</div>
        </div>
        <div>
          <dt>Mini App ochgan</dt>
          <dd>{num(a.miniapp_total)}</dd>
          <div className="tile-note">bugun: {num(a.miniapp_today)}</div>
        </div>
      </dl>

      <h3 className="sub-title">Oxirgi kirganlar</h3>
      {a.recent.length === 0 ? (
        <p className="muted">Hali hech kim kirmagan. Botga /start bosilgach shu yerda ko&apos;rinadi.</p>
      ) : (
        <div className="table-wrap">
          <table className="table table-audience">
            <thead>
              <tr>
                <th>Foydalanuvchi</th>
                <th>Holat</th>
                <th>Oxirgi kirgan</th>
                <th>Birinchi kirgan</th>
              </tr>
            </thead>
            <tbody>
              {a.recent.map((u) => (
                <tr key={u.telegram_id}>
                  <td>
                    <div>{u.name}</div>
                    {u.username && (
                      <a
                        className="muted small"
                        href={`https://t.me/${u.username}`}
                        target="_blank"
                        rel="noreferrer"
                      >
                        @{u.username}
                      </a>
                    )}
                  </td>
                  <td>
                    <div className="badges">
                      {u.registered ? (
                        <span className="badge badge-good">Ro&apos;yxatdan o&apos;tgan</span>
                      ) : (
                        <span className="badge badge-muted">Telefon yubormagan</span>
                      )}
                      {u.miniapp && <span className="badge badge-accent">Mini App</span>}
                    </div>
                  </td>
                  <td title={dateTime(u.last_seen_at)}>{ago(u.last_seen_at, data.generated_at)}</td>
                  <td>{dayOf(u.first_seen_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
