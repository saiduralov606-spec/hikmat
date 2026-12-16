import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Badge, ErrorText } from '../components/ui'
import { api, documentUrl } from '../lib/api'
import { dateTime, day } from '../lib/format'
import { DOC_TYPE } from '../lib/labels'
import type { QueueItem } from '../lib/types'
import { errText, useApi } from '../lib/useApi'

const QUICK_REASONS = ['Rasm xira, matn o\'qilmaydi', 'Sahifa to\'liq tushmagan', 'Pasport muddati yetmaydi', 'Boshqa odamning hujjati']

/** Pasport ketishdan kamida 6 oy keyingacha amal qilishi kerak (backend: PASSPORT_MIN_MONTHS). */
function minExpiry(departure: string): string {
  const [y, m, d] = departure.split('-').map(Number)
  const total = m - 1 + 6
  const yy = y + Math.floor(total / 12)
  const mm = (total % 12) + 1
  const last = new Date(Date.UTC(yy, mm, 0)).getUTCDate()
  return `${yy}-${String(mm).padStart(2, '0')}-${String(Math.min(d, last)).padStart(2, '0')}`
}

type PassportForm = { passport_number: string; passport_expiry: string; birth_date: string; gender: '' | 'male' | 'female' }

/** Hujjat tekshirish navbati: chapda ro'yxat, o'ngda tanlangan hujjat va qaror. */
export function DocumentsPage() {
  const { data, error, reload } = useApi<QueueItem[]>('/documents/queue')
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const items = data ?? []
  const selected = items.find((d) => d.id === selectedId) ?? items[0] ?? null

  async function reviewed(message: string) {
    const idx = items.findIndex((d) => d.id === selected?.id)
    const fresh = await reload()
    // Keyingi hujjatga o'tadi — menejer navbatni ketma-ket ko'rib chiqadi
    const list = fresh ?? []
    setSelectedId(list[Math.min(idx, list.length - 1)]?.id ?? null)
    setNotice(message)
  }

  return (
    <section className="page">
      <div className="page-head">
        <div>
          <h1 className="page-title">Hujjatlar</h1>
          <p className="muted small">Tekshirish navbati — ketish sanasi yaqin guruhlar birinchi</p>
        </div>
      </div>
      {notice && (
        <div className="card notice" role="status">
          {notice}
          <button className="btn btn-ghost" onClick={() => setNotice(null)}>Yopish</button>
        </div>
      )}
      {error && <p className="form-error">{error}</p>}
      {data && items.length === 0 && (
        <div className="card"><p className="muted">Navbat bo'sh — barcha hujjatlar ko'rib chiqilgan.</p></div>
      )}
      {selected && (
        <div className="review">
          <ul className="queue-list card" aria-label="Tekshiriladigan hujjatlar">
            {items.map((d) => (
              <li key={d.id}>
                <button className={d.id === selected.id ? 'is-on' : ''} aria-current={d.id === selected.id} onClick={() => { setSelectedId(d.id); setNotice(null) }}>
                  <span className="strong">{d.passenger_name}</span>
                  <span className="muted small">{DOC_TYPE[d.type] ?? d.type} · {d.package_name}, {day(d.departure_date)}</span>
                  {d.passport_valid === false && d.type === 'passport' && <Badge tone="critical">Muddat yetmaydi</Badge>}
                </button>
              </li>
            ))}
          </ul>
          <Viewer key={selected.id} item={selected} onReviewed={reviewed} />
        </div>
      )}
    </section>
  )
}

function Viewer({ item, onReviewed }: { item: QueueItem; onReviewed: (message: string) => Promise<void> }) {
  const [src, setSrc] = useState<string | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [rejecting, setRejecting] = useState(false)
  const [reason, setReason] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const isPdf = item.content_type === 'application/pdf'
  const isPassport = item.type === 'passport'
  const initial: PassportForm = {
    passport_number: item.passport_number ?? '',
    passport_expiry: item.passport_expiry ?? '',
    birth_date: item.birth_date ?? '',
    gender: item.gender ?? '',
  }
  const [pf, setPf] = useState<PassportForm>(initial)
  const need = minExpiry(item.departure_date)
  const expiryOk = pf.passport_expiry ? pf.passport_expiry >= need : null

  useEffect(() => {
    documentUrl(item.id).then(setSrc).catch((err) => setLoadError(errText(err)))
  }, [item.id])

  async function review(accept: boolean, e?: FormEvent) {
    e?.preventDefault()
    setBusy(true)
    setError(null)
    try {
      // Pasportni qabul qilishdan oldin rasmdan kiritilgan ma'lumot saqlanadi (faqat o'zgarganlari)
      if (accept && isPassport) {
        const changes = Object.fromEntries(
          (Object.keys(pf) as (keyof PassportForm)[]).filter((k) => pf[k] !== initial[k]).map((k) => [k, pf[k] || null]),
        )
        if (Object.keys(changes).length) {
          await api(`/passengers/${item.passenger_id}`, { method: 'PATCH', body: JSON.stringify(changes) })
        }
      }
      await api(`/documents/${item.id}/review`, {
        method: 'POST',
        body: JSON.stringify({ accept, reason: accept ? null : reason }),
      })
      await onReviewed(accept ? `${item.passenger_name}: ${DOC_TYPE[item.type]} qabul qilindi` : `${item.passenger_name}: ${DOC_TYPE[item.type]} rad etildi`)
    } catch (err) {
      setError(errText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card viewer">
      <div className="viewer-head">
        <div>
          <h2 className="card-title" style={{ marginBottom: '0.2rem' }}>{DOC_TYPE[item.type] ?? item.type} — {item.passenger_name}</h2>
          <div className="muted small">
            <Link to={`/bookings/${item.booking_id}`} className="mono">{item.booking_code}</Link> · {item.client_name} · {item.package_name}, ketish {day(item.departure_date, true)}
          </div>
          <div className="muted small">
            Yuklandi {dateTime(item.created_at)}{item.uploaded_by_client ? ' (mijoz)' : ''}
          </div>
        </div>
      </div>

      {isPassport && (
        <fieldset className="plain passport-form">
          <legend className="small muted">Pasport ma'lumotlari — rasmdan ko'chiring</legend>
          <div className="row-2">
            <label className="field"><span>Pasport raqami</span>
              <input className="input mono" value={pf.passport_number} onChange={(e) => setPf({ ...pf, passport_number: e.target.value.toUpperCase() })} placeholder="FA1234567" maxLength={12} autoComplete="off" />
            </label>
            <label className="field"><span>Amal qilish muddati</span>
              <input className="input" type="date" value={pf.passport_expiry} onChange={(e) => setPf({ ...pf, passport_expiry: e.target.value })} />
            </label>
            <label className="field"><span>Tug'ilgan sana</span>
              <input className="input" type="date" value={pf.birth_date} max={new Date().toISOString().slice(0, 10)} onChange={(e) => setPf({ ...pf, birth_date: e.target.value })} />
            </label>
            <label className="field"><span>Jinsi</span>
              <select className="input" value={pf.gender} onChange={(e) => setPf({ ...pf, gender: e.target.value as PassportForm['gender'] })}>
                <option value="">—</option>
                <option value="male">Erkak</option>
                <option value="female">Ayol</option>
              </select>
            </label>
          </div>
          <div className={`small passport-check ${expiryOk === false ? 'status-critical' : ''}`} role="status">
            {expiryOk === null
              ? `Muddatni kiriting: ketish ${day(item.departure_date, true)}, pasport kamida ${day(need, true)} gacha amal qilishi kerak`
              : expiryOk
                ? `Muddat yetarli (kamida ${day(need, true)} gacha kerak). Rasmdagi sana bilan solishtiring`
                : `Muddat yetmaydi: kamida ${day(need, true)} gacha amal qilishi kerak — pasportni rad eting`}
          </div>
        </fieldset>
      )}

      <div className="preview">
        {loadError && <p className="form-error">{loadError}</p>}
        {src && (isPdf
          ? <iframe src={src} title="Hujjat" />
          : <img src={src} alt={`${DOC_TYPE[item.type]}: ${item.passenger_name}`} />)}
        {!src && !loadError && <p className="muted">Yuklanmoqda…</p>}
      </div>
      {src && <a className="small" href={src} target="_blank" rel="noreferrer">Yangi oynada ochish</a>}

      {rejecting ? (
        <form className="form" onSubmit={(e) => review(false, e)}>
          <label className="field"><span>Rad etish sababi (mijozga ko'rinadi)</span>
            <input className="input" value={reason} onChange={(e) => setReason(e.target.value)} required minLength={3} autoFocus />
          </label>
          <div className="chips">
            {QUICK_REASONS.map((r) => <button type="button" key={r} className="chip" onClick={() => setReason(r)}>{r}</button>)}
          </div>
          <ErrorText error={error} />
          <div className="actions">
            <button className="btn btn-danger" disabled={busy}>Rad etish</button>
            <button type="button" className="btn btn-ghost" onClick={() => setRejecting(false)}>Ortga</button>
          </div>
        </form>
      ) : (
        <>
          <ErrorText error={error} />
          <div className="actions">
            <button className="btn btn-primary" disabled={busy || (isPassport && !expiryOk)} onClick={() => review(true)}
              title={isPassport && !expiryOk ? "Avval amal qilish muddatini kiriting" : undefined}>
              {isPassport ? 'Saqlash va qabul qilish' : 'Qabul qilish'}
            </button>
            <button className="btn" disabled={busy} onClick={() => setRejecting(true)}>Rad etish…</button>
          </div>
        </>
      )}
    </div>
  )
}
