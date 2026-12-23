import { useEffect, useState, type FormEvent } from 'react'
import { Badge, Dialog, ErrorText } from '../components/ui'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { ROLE } from '../lib/labels'
import type { Settings, Staff } from '../lib/types'
import { errText, useApi } from '../lib/useApi'

export function SettingsPage() {
  return (
    <section className="page page-narrow">
      <h1 className="page-title">Sozlamalar</h1>
      <BookingRules />
      <PaymentInfoForm />
      <ContactsForm />
      <StaffList />
    </section>
  )
}

function BookingRules() {
  const { data, error } = useApi<Settings>('/settings')
  const [f, setF] = useState<Settings | null>(null)
  const [saving, setSaving] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)

  useEffect(() => {
    if (data) setF({ ...data, prepayment_value: String(Number(data.prepayment_value)), usd_rate: data.usd_rate ? String(Number(data.usd_rate)) : '' })
  }, [data])

  if (!f) return <div className="card">{error ? <p className="form-error">{error}</p> : <p className="muted">Yuklanmoqda…</p>}</div>

  async function submit(e: FormEvent) {
    e.preventDefault()
    setSaving(true)
    setErr(null)
    setMsg(null)
    try {
      await api('/settings', { method: 'PUT', body: JSON.stringify({ ...f, usd_rate: f!.usd_rate || null }) })
      setMsg('Saqlandi')
    } catch (er) {
      setErr(errText(er))
    } finally {
      setSaving(false)
    }
  }

  const percent = f.prepayment_mode === 'percent'
  return (
    <form className="card form" onSubmit={submit}>
      <h2 className="card-title">Bron va to'lov qoidalari</h2>
      <div className="row-2">
        <label className="field"><span>Joy necha soat band turadi</span>
          <input className="input" type="number" min={1} max={336} value={f.hold_hours} onChange={(e) => setF({ ...f, hold_hours: Number(e.target.value) })} required />
          <span className="muted small">Shu vaqt ichida oldindan to'lov kelmasa, bron bekor bo'ladi</span>
        </label>
        <label className="field"><span>To'liq to'lov: ketishdan necha kun oldin</span>
          <input className="input" type="number" min={0} max={180} value={f.full_payment_days} onChange={(e) => setF({ ...f, full_payment_days: Number(e.target.value) })} required />
        </label>
      </div>
      <fieldset className="plain">
        <legend className="small muted">Oldindan to'lov (bron tasdiqlanishi uchun)</legend>
        <div className="segmented" role="radiogroup" aria-label="Oldindan to'lov turi">
          {(['percent', 'per_passenger'] as const).map((m) => (
            <button key={m} type="button" role="radio" aria-checked={f.prepayment_mode === m} aria-selected={f.prepayment_mode === m}
              onClick={() => setF({ ...f, prepayment_mode: m })}>
              {m === 'percent' ? 'Narxdan foiz' : "Har yo'lovchiga summa"}
            </button>
          ))}
        </div>
        <label className="field"><span>{percent ? 'Foiz (%)' : "Bir yo'lovchi uchun (bron valyutasida)"}</span>
          <input className="input" inputMode="decimal" value={f.prepayment_value} onChange={(e) => setF({ ...f, prepayment_value: e.target.value.replace(',', '.') })} required />
        </label>
      </fieldset>
      <label className="field"><span>Dollar kursi: 1 USD = ? so'm (ixtiyoriy)</span>
        <input className="input" inputMode="decimal" value={f.usd_rate ?? ''} onChange={(e) => setF({ ...f, usd_rate: e.target.value.replace(',', '.') })} placeholder="Masalan: 12850 — kiritilmagan" />
        <span className="muted small">Mini App'da dollar narx ostida «≈ X mln so'm» ko'rinadi. So'mda to'lov kiritilganda ham formaga oldindan qo'yiladi</span>
      </label>
      <p className="muted small">
        Bron muddati va to'liq to'lov sanasi faqat yangi bronlarga ta'sir qiladi. Oldindan to'lov qoidasi hali tasdiqlanmagan bronlarga ham qo'llanadi.
      </p>
      <ErrorText error={err} />
      {msg && <p className="small" role="status">✓ {msg}</p>}
      <button className="btn btn-primary" disabled={saving}>{saving ? 'Saqlanmoqda…' : 'Saqlash'}</button>
    </form>
  )
}

type PaymentInfo = {
  card_number: string
  card_holder: string
  bank_details: string
  note: string
}

/** Mijozga bron qilgach va "Mening safarim"da ko'rsatiladigan to'lov rekvizitlari. */
function PaymentInfoForm() {
  const { data, error } = useApi<PaymentInfo>('/settings/payment-info')
  const [f, setF] = useState<PaymentInfo | null>(null)
  const [saving, setSaving] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)

  useEffect(() => {
    if (data) setF(data)
  }, [data])

  if (!f) return <div className="card">{error ? <p className="form-error">{error}</p> : <p className="muted">Yuklanmoqda…</p>}</div>
  const set = (k: keyof PaymentInfo) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })

  async function submit(e: FormEvent) {
    e.preventDefault()
    setSaving(true)
    setErr(null)
    setMsg(null)
    try {
      setF(await api<PaymentInfo>('/settings/payment-info', { method: 'PUT', body: JSON.stringify(f) }))
      setMsg("Saqlandi — Mini App'da darhol ko'rinadi")
    } catch (er) {
      setErr(errText(er))
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="card form" onSubmit={submit}>
      <h2 className="card-title">To'lov rekvizitlari (Mini App)</h2>
      <p className="muted small">
        Mijoz bron qilgach va «Mening safarim» sahifasida qarzi bo'lsa ko'radi. Karta raqamini bir bosishda nusxalaydi. Hammasi bo'sh qolsa, blok ko'rsatilmaydi.
      </p>
      <div className="row-2">
        <label className="field"><span>Karta raqami</span>
          <input className="input" inputMode="numeric" value={f.card_number} onChange={set('card_number')} placeholder="Masalan: 8600 1234 5678 9012" />
        </label>
        <label className="field"><span>Karta egasi</span>
          <input className="input" value={f.card_holder} onChange={set('card_holder')} maxLength={120} placeholder="Masalan: ALIYEV VALI" />
        </label>
      </div>
      <label className="field"><span>Bank rekvizitlari (ixtiyoriy)</span>
        <textarea className="input" rows={3} value={f.bank_details} onChange={set('bank_details')} maxLength={1000}
          placeholder={'"Hikmat Travel" MChJ\nH/r: 2020 8000 ...\nMFO: 00000, STIR: 000000000'} />
      </label>
      <label className="field"><span>Izoh (ixtiyoriy)</span>
        <input className="input" value={f.note} onChange={set('note')} maxLength={300} placeholder="To'lov qilgach, chekni menejerga yuboring" />
      </label>
      <ErrorText error={err} />
      {msg && <p className="small" role="status">✓ {msg}</p>}
      <button className="btn btn-primary" disabled={saving}>{saving ? 'Saqlanmoqda…' : 'Saqlash'}</button>
    </form>
  )
}

type ContactSettings = {
  phones: string[]
  instagram: string
  telegram_channel: string
  telegram_channel_title: string
  address: string
  note: string
}

/** Mini App "Yordam" sahifasidagi "Biz bilan bog'laning" bloki. */
function ContactsForm() {
  const { data, error } = useApi<ContactSettings>('/settings/contacts')
  const [f, setF] = useState<ContactSettings | null>(null)
  const [saving, setSaving] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)

  useEffect(() => {
    if (data) setF({ ...data, phones: data.phones.length ? data.phones : [''] })
  }, [data])

  if (!f) return <div className="card">{error ? <p className="form-error">{error}</p> : <p className="muted">Yuklanmoqda…</p>}</div>
  const set = (k: keyof ContactSettings) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })

  async function submit(e: FormEvent) {
    e.preventDefault()
    setSaving(true)
    setErr(null)
    setMsg(null)
    try {
      const saved = await api<ContactSettings>('/settings/contacts', { method: 'PUT', body: JSON.stringify(f) })
      setF({ ...saved, phones: saved.phones.length ? saved.phones : [''] })
      setMsg("Saqlandi — Mini App'da darhol ko'rinadi")
    } catch (er) {
      setErr(errText(er))
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="card form" onSubmit={submit}>
      <h2 className="card-title">Aloqa (Mini App → Yordam)</h2>
      <fieldset className="plain">
        <legend className="small muted">Telefon raqamlari (bosilganda qo'ng'iroq qilinadi)</legend>
        {f.phones.map((p, i) => (
          <div key={i} className="inline-row">
            <input className="input" type="tel" inputMode="tel" value={p} placeholder="+998 93 655 09 23"
              onChange={(e) => setF({ ...f, phones: f.phones.map((x, j) => (j === i ? e.target.value : x)) })} />
            {f.phones.length > 1 && (
              <button type="button" className="btn btn-danger-ghost btn-sm" onClick={() => setF({ ...f, phones: f.phones.filter((_, j) => j !== i) })}>
                Olib tashlash
              </button>
            )}
          </div>
        ))}
        {f.phones.length < 4 && (
          <button type="button" className="link-btn small" onClick={() => setF({ ...f, phones: [...f.phones, ''] })}>+ Yana raqam</button>
        )}
      </fieldset>
      <div className="row-2">
        <label className="field"><span>Instagram</span>
          <input className="input" value={f.instagram} onChange={set('instagram')} placeholder="saidmuborak yoki havola" />
        </label>
        <label className="field"><span>Ofis manzili (ixtiyoriy)</span>
          <input className="input" value={f.address} onChange={set('address')} placeholder="Toshkent, ..." />
        </label>
      </div>
      <div className="row-2">
        <label className="field"><span>Telegram kanal</span>
          <input className="input" value={f.telegram_channel} onChange={set('telegram_channel')} placeholder="https://t.me/kanal_nomi" />
          <span className="muted small">Bo'sh qolsa Mini App'da ko'rsatilmaydi</span>
        </label>
        <label className="field"><span>Kanal tavsifi</span>
          <input className="input" value={f.telegram_channel_title} onChange={set('telegram_channel_title')} maxLength={64} placeholder="Hikmat Travel yangiliklari" />
        </label>
      </div>
      <label className="field"><span>Pastdagi tilak</span>
        <input className="input" value={f.note} onChange={set('note')} maxLength={200} placeholder="Qalbingizdagi eng go'zal niyatlar ijobat bo'lsin." />
      </label>
      <ErrorText error={err} />
      {msg && <p className="small" role="status">✓ {msg}</p>}
      <button className="btn btn-primary" disabled={saving}>{saving ? 'Saqlanmoqda…' : 'Saqlash'}</button>
    </form>
  )
}

function StaffList() {
  const { me } = useAuth()
  const { data, error, reload } = useApi<Staff[]>('/users')
  const [editing, setEditing] = useState<Staff | 'new' | null>(null)

  return (
    <div className="card">
      <div className="card-head">
        <h2 className="card-title">Xodimlar</h2>
        <button className="btn btn-sm" onClick={() => setEditing('new')}>+ Xodim</button>
      </div>
      <p className="muted small">Direktor, menejer va kassir. Agentlar "Agentlar" bo'limida.</p>
      {error && <p className="form-error">{error}</p>}
      <ul className="staff-list">
        {data?.map((u) => (
          <li key={u.id} className={u.is_active ? '' : 'is-inactive'}>
            <div>
              <div className="strong">{u.full_name}{u.id === me?.id && <span className="muted small"> (siz)</span>}</div>
              <div className="muted small">{u.phone}</div>
            </div>
            <div className="badges">
              <Badge>{ROLE[u.role]}</Badge>
              {!u.is_active && <Badge tone="muted">O'chirilgan</Badge>}
              {u.locked && <Badge tone="critical">Bloklangan</Badge>}
            </div>
            <button className="btn btn-ghost btn-sm" onClick={() => setEditing(u)}>Tahrirlash</button>
          </li>
        ))}
      </ul>
      <Dialog open={editing !== null} title={editing === 'new' ? 'Yangi xodim' : 'Xodimni tahrirlash'} onClose={() => setEditing(null)}>
        {editing !== null && (
          <StaffForm user={editing === 'new' ? undefined : editing} self={editing !== 'new' && editing.id === me?.id}
            onSaved={async () => { setEditing(null); await reload() }} />
        )}
      </Dialog>
    </div>
  )
}

function StaffForm({ user, self, onSaved }: { user?: Staff; self: boolean; onSaved: () => void }) {
  const [f, setF] = useState({
    full_name: user?.full_name ?? '',
    phone: user?.phone ?? '',
    role: user?.role ?? 'manager',
    password: '',
    is_active: user?.is_active ?? true,
  })
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    const body: Record<string, unknown> = { full_name: f.full_name, phone: f.phone, role: f.role }
    if (f.password) body.password = f.password
    if (user) body.is_active = f.is_active
    try {
      await api(user ? `/users/${user.id}` : '/users', { method: user ? 'PATCH' : 'POST', body: JSON.stringify(body) })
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
        <input className="input" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} required minLength={2} autoFocus />
      </label>
      <label className="field"><span>Telefon (login)</span>
        <input className="input" type="tel" inputMode="tel" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} placeholder="90 123 45 67" required />
      </label>
      <label className="field"><span>Rol</span>
        <select className="input" value={f.role} disabled={self} onChange={(e) => setF({ ...f, role: e.target.value as Staff['role'] })}>
          <option value="manager">Menejer — mijozlar, bronlar, hujjatlar, paketlar</option>
          <option value="cashier">Kassir — to'lovlar, kassa, komissiya to'lash</option>
          <option value="director">Direktor — hamma narsa</option>
        </select>
      </label>
      <label className="field"><span>{user ? "Yangi parol (o'zgartirmasangiz bo'sh qoldiring)" : 'Parol'}</span>
        <input className="input" type="text" autoComplete="new-password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} minLength={8} required={!user} placeholder="kamida 8 belgi" />
        {user?.locked && <span className="small">Xodim parolni ko'p marta xato kiritgani uchun bloklangan. Yangi parol qo'ysangiz blok ochiladi.</span>}
      </label>
      {user && !self && (
        <label className="check">
          <input type="checkbox" checked={f.is_active} onChange={(e) => setF({ ...f, is_active: e.target.checked })} />
          <span>Faol (o'chirilsa panelga kira olmaydi)</span>
        </label>
      )}
      <ErrorText error={error} />
      <button className="btn btn-primary" disabled={busy}>{busy ? 'Saqlanmoqda…' : 'Saqlash'}</button>
    </form>
  )
}
