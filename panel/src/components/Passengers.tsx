import { useRef, useState, type FormEvent } from 'react'
import { api, openDocument } from '../lib/api'
import { useAuth } from '../lib/auth'
import { day } from '../lib/format'
import { BOOKING_STATUS, DOC_TYPE, GENDER, STATUS_ACTION, VISA_STATUS } from '../lib/labels'
import type { BookingDetail, BookingPassengers, DocItem, Passenger } from '../lib/types'
import { errText, useApi } from '../lib/useApi'
import { Badge, Dialog, DocStatusBadge, ErrorText } from './ui'

const STATUS_ORDER = Object.keys(BOOKING_STATUS)

/** Bron sahifasidagi yo'lovchilar, ularning hujjatlari va safar bosqichi. */
export function PassengersSection({ booking, onStatusChanged }: { booking: BookingDetail; onStatusChanged: () => Promise<void> }) {
  const { me } = useAuth()
  const isManager = me!.role === 'director' || me!.role === 'manager'
  const { data, error, reload } = useApi<BookingPassengers>(`/bookings/${booking.id}/passengers`)
  const [editing, setEditing] = useState<Passenger | 'new' | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const active = !['cancelled', 'completed'].includes(booking.status)

  if (!data) return <div className="card">{error ? <p className="form-error">{error}</p> : <p className="muted">Yuklanmoqda…</p>}</div>

  const empty = data.passengers_count - data.passengers.length
  // Viza va chiptani faqat menejer yuklaydi; agentga ular faqat mavjud bo'lsa ko'rinadi
  const docTypes = ['passport', 'photo', 'vaccine', ...(isManager ? ['visa', 'ticket'] : [])]

  async function moveTo(status: string) {
    setBusy(true)
    setActionError(null)
    try {
      await api(`/bookings/${booking.id}/status`, { method: 'PATCH', body: JSON.stringify({ status }) })
      await Promise.all([onStatusChanged(), reload()])
    } catch (err) {
      setActionError(errText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card">
      <div className="card-head">
        <h2 className="card-title">
          Yo'lovchilar va hujjatlar <span className="muted">{data.passengers.length}/{data.passengers_count}</span>
        </h2>
        {active && empty > 0 && <button className="btn btn-sm" onClick={() => setEditing('new')}>+ Yo'lovchi</button>}
      </div>
      <p className="muted small">
        Pasport kamida <strong>{day(data.passport_valid_until, true)}</strong> gacha amal qilishi kerak (ketishdan 6 oy keyin).
        Majburiy hujjatlar: {data.required_documents.map((t) => DOC_TYPE[t] ?? t).join(', ')}.
      </p>

      <ul className="pax-list">
        {data.passengers.map((p, i) => (
          <li key={p.id} className="pax">
            <div className="pax-head">
              <div>
                <div className="strong">{i + 1}. {p.full_name}</div>
                <div className="muted small">
                  {[p.birth_date && day(p.birth_date, true), p.gender && GENDER[p.gender], p.passport_number,
                    p.passport_expiry && `amal qiladi: ${day(p.passport_expiry, true)}`].filter(Boolean).join(' · ') || "Pasport ma'lumotlari kiritilmagan"}
                </div>
                <div className="badges" style={{ marginTop: '0.35rem' }}>
                  {p.passport_valid === false && <Badge tone="critical">Pasport muddati yetmaydi</Badge>}
                  <Badge tone={p.visa_status === 'issued' ? 'good' : p.visa_status === 'rejected' ? 'critical' : 'muted'}>
                    Viza: {VISA_STATUS[p.visa_status] ?? p.visa_status}{p.visa_number ? ` · ${p.visa_number}` : ''}
                  </Badge>
                </div>
              </div>
              {active && <button className="btn btn-ghost btn-sm" onClick={() => setEditing(p)}>Tahrirlash</button>}
            </div>
            <div className="doc-slots">
              {docTypes.map((t) => {
                const docs = p.documents.filter((d) => d.type === t)
                if (!isManager && !docs.length && (t === 'visa' || t === 'ticket')) return null
                return (
                  <DocSlot key={t} type={t} docs={docs} passengerId={p.id} required={data.required_documents.includes(t)}
                    canUpload={active} onUploaded={reload} />
                )
              })}
            </div>
          </li>
        ))}
        {Array.from({ length: Math.max(0, empty) }, (_, i) => (
          <li key={`empty-${i}`} className="pax pax-empty muted">
            {data.passengers.length + i + 1}-yo'lovchi hali kiritilmagan
          </li>
        ))}
      </ul>

      {isManager && data.next_statuses.length > 0 && (
        <div className="stage">
          <div className="small">
            Bosqich: <strong>{BOOKING_STATUS[booking.status]}</strong>
          </div>
          {booking.status === 'documents' && data.missing.length > 0 && (
            <div className="missing">
              <div className="small strong">Viza jarayoniga o'tish uchun yetishmaydi:</div>
              <ul className="small">
                {data.missing.map((m) => <li key={m}>{m}</li>)}
              </ul>
            </div>
          )}
          <div className="actions">
            {data.next_statuses.map((s) => {
              const back = STATUS_ORDER.indexOf(s) < STATUS_ORDER.indexOf(booking.status)
              const blocked = s === 'visa_processing' && !back && data.missing.length > 0
              return (
                <button key={s} className={`btn ${back ? 'btn-ghost' : 'btn-primary'}`} disabled={busy || blocked} onClick={() => moveTo(s)}>
                  {back ? `← ${BOOKING_STATUS[s]} bosqichiga qaytarish` : STATUS_ACTION[s] ?? BOOKING_STATUS[s]}
                </button>
              )
            })}
          </div>
          <ErrorText error={actionError} />
        </div>
      )}

      <Dialog open={editing !== null} title={editing === 'new' ? "Yangi yo'lovchi" : "Yo'lovchini tahrirlash"} onClose={() => setEditing(null)}>
        {editing !== null && (
          <PassengerForm
            bookingId={booking.id}
            passenger={editing === 'new' ? undefined : editing}
            validUntil={data.passport_valid_until}
            isManager={isManager}
            onSaved={async () => { setEditing(null); await reload() }}
          />
        )}
      </Dialog>
    </div>
  )
}

/** Bitta hujjat turi: oxirgi yuklangan fayl holati, ko'rish va (qayta) yuklash. */
function DocSlot(props: { type: string; docs: DocItem[]; passengerId: number; required: boolean; canUpload: boolean; onUploaded: () => Promise<unknown> }) {
  const input = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const last = props.docs[props.docs.length - 1]

  async function upload(file: File) {
    setBusy(true)
    setError(null)
    try {
      const fd = new FormData()
      fd.append('type', props.type)
      fd.append('file', file)
      await api(`/passengers/${props.passengerId}/documents`, { method: 'POST', body: fd })
      await props.onUploaded()
    } catch (err) {
      setError(errText(err))
    } finally {
      setBusy(false)
      if (input.current) input.current.value = ''
    }
  }

  async function view(id: number) {
    try {
      await openDocument(id)
    } catch (err) {
      setError(errText(err))
    }
  }

  return (
    <div className={`doc-slot ${!last && props.required ? 'is-missing' : ''}`}>
      <div className="doc-slot-name small">
        {DOC_TYPE[props.type] ?? props.type}
        {!last && props.required && <span className="muted"> · kerak</span>}
      </div>
      {last ? (
        <div className="doc-slot-state">
          <DocStatusBadge status={last.status} />
          {last.status === 'rejected' && last.reject_reason && <div className="small doc-reason">{last.reject_reason}</div>}
        </div>
      ) : (
        <div className="muted small">Yuklanmagan</div>
      )}
      <div className="doc-slot-actions">
        {last && <button type="button" className="link-btn small" onClick={() => view(last.id)}>Ko'rish</button>}
        {props.canUpload && last?.status !== 'accepted' && last?.status !== 'pending' && (
          <>
            <button type="button" className="link-btn small" disabled={busy} onClick={() => input.current?.click()}>
              {busy ? 'Yuklanmoqda…' : last ? 'Qayta yuklash' : 'Yuklash'}
            </button>
            <input ref={input} type="file" hidden accept="image/jpeg,image/png,image/webp,application/pdf"
              aria-label={`${DOC_TYPE[props.type]} faylini tanlash`}
              onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
          </>
        )}
      </div>
      <ErrorText error={error} />
    </div>
  )
}

function PassengerForm(props: { bookingId: number; passenger?: Passenger; validUntil: string; isManager: boolean; onSaved: () => void }) {
  const p = props.passenger
  const [f, setF] = useState({
    full_name: p?.full_name ?? '',
    birth_date: p?.birth_date ?? '',
    gender: p?.gender ?? '',
    passport_number: p?.passport_number ?? '',
    passport_expiry: p?.passport_expiry ?? '',
    visa_status: p?.visa_status ?? 'not_started',
    visa_number: p?.visa_number ?? '',
  })
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })
  const shortPassport = f.passport_expiry && f.passport_expiry < props.validUntil

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    const body: Record<string, unknown> = {
      full_name: f.full_name,
      birth_date: f.birth_date || null,
      gender: f.gender || null,
      passport_number: f.passport_number || null,
      passport_expiry: f.passport_expiry || null,
    }
    if (props.isManager && p) {
      body.visa_status = f.visa_status
      body.visa_number = f.visa_number || null
    }
    try {
      await api(p ? `/passengers/${p.id}` : `/bookings/${props.bookingId}/passengers`, {
        method: p ? 'PATCH' : 'POST',
        body: JSON.stringify(body),
      })
      props.onSaved()
    } catch (err) {
      setError(errText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <label className="field"><span>Ism familiya (pasportdagidek, lotin harflarida)</span>
        <input className="input" value={f.full_name} onChange={set('full_name')} placeholder="KARIMOV KARIM" required minLength={3} autoFocus autoCapitalize="characters" />
      </label>
      <div className="row-2">
        <label className="field"><span>Tug'ilgan sana</span>
          <input className="input" type="date" value={f.birth_date} onChange={set('birth_date')} />
        </label>
        <label className="field"><span>Jinsi</span>
          <select className="input" value={f.gender} onChange={set('gender')}>
            <option value="">—</option>
            {Object.entries(GENDER).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
      </div>
      <div className="row-2">
        <label className="field"><span>Pasport raqami</span>
          <input className="input" value={f.passport_number} onChange={set('passport_number')} placeholder="FA1234567" autoCapitalize="characters" />
        </label>
        <label className="field"><span>Amal qilish muddati</span>
          <input className="input" type="date" value={f.passport_expiry} onChange={set('passport_expiry')} aria-invalid={!!shortPassport} />
        </label>
      </div>
      {shortPassport && (
        <p className="small status-critical" role="alert">
          Pasport {day(props.validUntil, true)} gacha amal qilishi kerak. Bu pasport bilan viza berilmaydi — yangi pasport kerak.
        </p>
      )}
      {props.isManager && p && (
        <fieldset className="plain">
          <legend className="small muted">Viza</legend>
          <div className="row-2">
            <label className="field"><span>Holati</span>
              <select className="input" value={f.visa_status} onChange={set('visa_status')}>
                {Object.entries(VISA_STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
            </label>
            <label className="field"><span>Viza raqami</span>
              <input className="input" value={f.visa_number} onChange={set('visa_number')} />
            </label>
          </div>
        </fieldset>
      )}
      <ErrorText error={error} />
      <button className="btn btn-primary" disabled={busy}>{busy ? 'Saqlanmoqda…' : 'Saqlash'}</button>
    </form>
  )
}
