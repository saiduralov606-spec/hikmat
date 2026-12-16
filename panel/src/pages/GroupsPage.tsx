import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { PackagePhotos, uploadPhoto } from '../components/PackagePhotos'
import { Badge, Dialog, ErrorText } from '../components/ui'
import { api, photoUrl } from '../lib/api'
import { day, money, todayIso } from '../lib/format'
import { GROUP_STATUS, ROOM_ORDER, ROOM_TYPE } from '../lib/labels'
import type { Group, Package } from '../lib/types'
import { errText, useApi } from '../lib/useApi'

type Editing =
  | { kind: 'package'; pkg?: Package }
  | { kind: 'group'; pkg: Package; group?: Group }
  | null

export function GroupsPage() {
  const packages = useApi<Package[]>('/packages')
  const groups = useApi<Group[]>('/groups')
  const [editing, setEditing] = useState<Editing>(null)
  const [error, setError] = useState<string | null>(null)

  async function reloadAll() {
    await Promise.all([packages.reload(), groups.reload()])
  }

  async function setStatus(g: Group, status: 'open' | 'closed') {
    setError(null)
    try {
      await api(`/groups/${g.id}`, { method: 'PATCH', body: JSON.stringify({ status }) })
      await groups.reload()
    } catch (e) {
      setError(errText(e))
    }
  }

  const today = todayIso()

  return (
    <section className="page">
      <div className="page-head">
        <h1 className="page-title">Paketlar va guruhlar</h1>
        <button className="btn btn-primary" onClick={() => setEditing({ kind: 'package' })}>+ Yangi paket</button>
      </div>
      <ErrorText error={error ?? packages.error ?? groups.error} />
      {packages.data?.length === 0 && <div className="card muted">Hali paket yo'q. Birinchi paketni qo'shing.</div>}

      {packages.data?.map((p) => {
        const list = (groups.data ?? []).filter((g) => g.package_id === p.id)
        const upcoming = list.filter((g) => g.departure_date >= today)
        const past = list.length - upcoming.length
        return (
          <div key={p.id} className={`card pkg ${p.is_active ? '' : 'is-inactive'}`}>
            <div className="pkg-head">
              {p.photos[0] ? (
                <img className="pkg-thumb" src={photoUrl(p.photos[0])} alt="" loading="lazy" />
              ) : (
                <button type="button" className="pkg-thumb pkg-thumb-empty" onClick={() => setEditing({ kind: 'package', pkg: p })}>
                  Rasm yo'q
                </button>
              )}
              <div className="pkg-info">
                <h2 className="pkg-name">
                  {p.name} {!p.is_active && <Badge tone="muted">Faol emas</Badge>}
                </h2>
                <div className="muted small">
                  Makka {p.nights_makkah} kecha{p.hotel_makkah ? ` (${p.hotel_makkah})` : ''} · Madina {p.nights_madinah} kecha{p.hotel_madinah ? ` (${p.hotel_madinah})` : ''}
                </div>
                {p.includes.length > 0 && <div className="muted small">Kiradi: {p.includes.join(', ')}</div>}
              </div>
              <div className="actions">
                <button className="btn" onClick={() => setEditing({ kind: 'package', pkg: p })}>Tahrirlash</button>
                <button className="btn" onClick={() => setEditing({ kind: 'group', pkg: p })}>+ Guruh</button>
              </div>
            </div>

            <div className="price-row">
              {ROOM_ORDER.filter((r) => r in p.room_prices).map((r) => (
                <div key={r} className="price-chip">
                  <span className="muted small">{ROOM_TYPE[r]}</span>
                  <span className="strong">{money(p.room_prices[r], p.currency)}</span>
                </div>
              ))}
            </div>

            {upcoming.length === 0 ? (
              <p className="muted small">Kelgusi guruh yo'q{past ? ` (${past} ta o'tgan)` : ''}</p>
            ) : (
              <ul className="group-list">
                {upcoming.map((g) => {
                  const pct = (g.reserved_seats / g.total_seats) * 100
                  const custom = g.room_prices && Object.keys(g.room_prices).length > 0
                  return (
                    <li key={g.id} className="group-row">
                      <div className="group-main">
                        <div className="strong">{day(g.departure_date)} – {day(g.return_date)}</div>
                        <div className="muted small">
                          {g.flight_info || 'Reys kiritilmagan'}
                          {custom && ' · maxsus narx: ' + ROOM_ORDER.filter((r) => r in g.prices).map((r) => `${ROOM_TYPE[r]} ${money(g.prices[r], g.currency)}`).join(', ')}
                        </div>
                      </div>
                      <div className="group-seats">
                        <div className="small"><span className="strong">{g.reserved_seats}/{g.total_seats}</span> <span className="muted">joy</span></div>
                        <div className="meter" title={`${g.reserved_seats} / ${g.total_seats} joy band`}>
                          <div className="meter-fill" style={{ width: `${pct}%` }} />
                        </div>
                      </div>
                      <div className="group-actions">
                        <Badge tone={g.status === 'closed' ? 'muted' : g.status === 'full' ? 'neutral' : 'accent'}>{GROUP_STATUS[g.status] ?? g.status}</Badge>
                        <Link className="btn btn-ghost btn-sm" to={`/bookings?group_id=${g.id}`}>Bronlar</Link>
                        <button className="btn btn-ghost btn-sm" onClick={() => setEditing({ kind: 'group', pkg: p, group: g })}>Tahrirlash</button>
                        {g.status === 'closed' ? (
                          <button className="btn btn-ghost btn-sm" onClick={() => setStatus(g, 'open')}>Ochish</button>
                        ) : (
                          (g.status === 'open' || g.status === 'full') && (
                            <button className="btn btn-ghost btn-sm" onClick={() => setStatus(g, 'closed')} title="Yangi bron qabul qilinmaydi">Yopish</button>
                          )
                        )}
                      </div>
                    </li>
                  )
                })}
              </ul>
            )}
          </div>
        )
      })}

      <Dialog
        open={editing?.kind === 'package'}
        title={editing?.kind === 'package' && editing.pkg ? 'Paketni tahrirlash' : 'Yangi paket'}
        onClose={() => setEditing(null)}
      >
        {editing?.kind === 'package' && (
          <PackageForm pkg={editing.pkg} onSaved={async () => { setEditing(null); await reloadAll() }} onPhotosChanged={() => packages.reload()} />
        )}
      </Dialog>
      <Dialog
        open={editing?.kind === 'group'}
        title={editing?.kind === 'group' && editing.group ? 'Guruhni tahrirlash' : `Yangi guruh${editing?.kind === 'group' ? ': ' + editing.pkg.name : ''}`}
        onClose={() => setEditing(null)}
      >
        {editing?.kind === 'group' && (
          <GroupForm pkg={editing.pkg} group={editing.group} onSaved={async () => { setEditing(null); await groups.reload() }} />
        )}
      </Dialog>
    </section>
  )
}

/** Xona turlari bo'yicha narx. Bo'sh qoldirilgan xona turi taklif qilinmaydi. */
function PricesInput(props: { value: Record<string, string>; onChange: (v: Record<string, string>) => void; currency: string }) {
  return (
    <div className="prices-input">
      {ROOM_ORDER.map((r) => (
        <label key={r} className="field">
          <span>{ROOM_TYPE[r]} ({props.currency === 'USD' ? '$' : "so'm"})</span>
          <input
            className="input"
            inputMode="decimal"
            placeholder="yo'q"
            value={props.value[r] ?? ''}
            onChange={(e) => {
              const next = { ...props.value }
              const v = e.target.value.replace(',', '.').replace(/[^\d.]/g, '')
              if (v) next[r] = v
              else delete next[r]
              props.onChange(next)
            }}
          />
        </label>
      ))}
    </div>
  )
}

function cleanPrices(p: Record<string, string>): Record<string, number> {
  return Object.fromEntries(Object.entries(p).filter(([, v]) => Number(v) > 0).map(([k, v]) => [k, Number(v)]))
}

function PackageForm({ pkg: initial, onSaved, onPhotosChanged }: { pkg?: Package; onSaved: () => void; onPhotosChanged: () => void }) {
  // Yangi paket saqlangach shu yerda turadi: rasm yuklanmay qolsa, qayta "Saqlash" ikkinchi paket yaratmaydi
  const [pkg, setPkg] = useState<Package | undefined>(initial)
  const [pending, setPending] = useState<File[]>([])
  const [f, setF] = useState({
    name: pkg?.name ?? '',
    description: pkg?.description ?? '',
    hotel_makkah: pkg?.hotel_makkah ?? '',
    hotel_madinah: pkg?.hotel_madinah ?? '',
    nights_makkah: String(pkg?.nights_makkah ?? 7),
    nights_madinah: String(pkg?.nights_madinah ?? 7),
    includes: (pkg?.includes ?? ['Viza', 'Aviachipta', 'Transfer']).join(', '),
    currency: pkg?.currency ?? 'USD',
    is_active: pkg?.is_active ?? true,
  })
  const [prices, setPrices] = useState<Record<string, string>>(pkg?.room_prices ?? {})
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })

  async function submit(e: FormEvent) {
    e.preventDefault()
    const room_prices = cleanPrices(prices)
    if (Object.keys(room_prices).length === 0) {
      setError('Kamida bitta xona turi uchun narx kiriting')
      return
    }
    setBusy(true)
    setError(null)
    const body: Record<string, unknown> = {
      name: f.name,
      description: f.description || null,
      hotel_makkah: f.hotel_makkah || null,
      hotel_madinah: f.hotel_madinah || null,
      nights_makkah: Number(f.nights_makkah) || 0,
      nights_madinah: Number(f.nights_madinah) || 0,
      includes: f.includes.split(',').map((s) => s.trim()).filter(Boolean),
      room_prices,
      is_active: f.is_active,
    }
    if (!pkg) body.currency = f.currency
    try {
      let saved = await api<Package>(pkg ? `/packages/${pkg.id}` : '/packages', { method: pkg ? 'PATCH' : 'POST', body: JSON.stringify(body) })
      setPkg(saved)
      // Yangi paketga tanlangan rasmlar endi yuklanadi
      for (const [i, file] of pending.entries()) {
        try {
          saved = await uploadPhoto(saved.id, file)
          setPkg(saved)
        } catch (err) {
          setPending(pending.slice(i))
          setError(`Paket saqlandi, lekin «${file.name}» rasmi yuklanmadi: ${errText(err)}. Rasmni qayta qo'shib ko'ring.`)
          onPhotosChanged()
          return
        }
      }
      setPending([])
      onSaved()
    } catch (err) {
      setError(errText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <label className="field"><span>Nomi</span>
        <input className="input" value={f.name} onChange={set('name')} placeholder="Standart 14 kun" required minLength={2} autoFocus />
      </label>
      <div className="row-2">
        <label className="field"><span>Makka mehmonxonasi</span><input className="input" value={f.hotel_makkah} onChange={set('hotel_makkah')} /></label>
        <label className="field"><span>Kecha</span><input className="input" type="number" min={0} value={f.nights_makkah} onChange={set('nights_makkah')} /></label>
        <label className="field"><span>Madina mehmonxonasi</span><input className="input" value={f.hotel_madinah} onChange={set('hotel_madinah')} /></label>
        <label className="field"><span>Kecha</span><input className="input" type="number" min={0} value={f.nights_madinah} onChange={set('nights_madinah')} /></label>
      </div>
      <label className="field"><span>Nimalar kiradi (vergul bilan)</span>
        <input className="input" value={f.includes} onChange={set('includes')} />
      </label>
      <fieldset className="plain">
        <legend className="small muted">Bir kishi uchun narx</legend>
        {!pkg && (
          <div className="segmented" role="radiogroup" aria-label="Valyuta" style={{ marginBottom: '0.5rem' }}>
            {['USD', 'UZS'].map((c) => (
              <button key={c} type="button" role="radio" aria-selected={f.currency === c} aria-checked={f.currency === c} onClick={() => setF({ ...f, currency: c })}>{c === 'USD' ? 'Dollar' : "So'm"}</button>
            ))}
          </div>
        )}
        <PricesInput value={prices} onChange={setPrices} currency={f.currency} />
        {pkg && <p className="muted small">Narx o'zgarsa faqat yangi bronlarga ta'sir qiladi. Mavjud bronlar narxi o'zgarmaydi.</p>}
      </fieldset>
      <label className="field"><span>Tavsif</span>
        <textarea className="input" rows={2} value={f.description} onChange={set('description')} />
      </label>
      <PackagePhotos
        pkg={pkg}
        pending={pending}
        onPendingChange={setPending}
        onChanged={(p) => { setPkg(p); onPhotosChanged() }}
      />
      {pkg && (
        <label className="check">
          <input type="checkbox" checked={f.is_active} onChange={(e) => setF({ ...f, is_active: e.target.checked })} />
          <span>Faol (Mini App katalogida ko'rinadi)</span>
        </label>
      )}
      <ErrorText error={error} />
      <button className="btn btn-primary" disabled={busy}>{busy ? 'Saqlanmoqda…' : 'Saqlash'}</button>
    </form>
  )
}

function GroupForm({ pkg, group, onSaved }: { pkg: Package; group?: Group; onSaved: () => void }) {
  const [dep, setDep] = useState(group?.departure_date ?? '')
  const [ret, setRet] = useState(group?.return_date ?? '')
  const [seats, setSeats] = useState(String(group?.total_seats ?? 45))
  const [flight, setFlight] = useState(group?.flight_info ?? '')
  const hasCustom = !!group?.room_prices && Object.keys(group.room_prices).length > 0
  const [custom, setCustom] = useState(hasCustom)
  const [prices, setPrices] = useState<Record<string, string>>(group?.room_prices ?? pkg.room_prices)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  // Ketish sanasi kiritilganda qaytish sanasini paket kunlari bo'yicha taklif qiladi
  function onDep(v: string) {
    setDep(v)
    if (v && !ret) {
      const d = new Date(v)
      d.setUTCDate(d.getUTCDate() + pkg.nights_makkah + pkg.nights_madinah)
      setRet(d.toISOString().slice(0, 10))
    }
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    const room_prices = custom ? cleanPrices(prices) : null
    if (custom && Object.keys(room_prices!).length === 0) {
      setError('Maxsus narx uchun kamida bitta xona turini kiriting')
      return
    }
    setBusy(true)
    setError(null)
    const body: Record<string, unknown> = {
      departure_date: dep,
      return_date: ret,
      total_seats: Number(seats),
      flight_info: flight || null,
      room_prices,
    }
    if (!group) body.package_id = pkg.id
    try {
      await api(group ? `/groups/${group.id}` : '/groups', { method: group ? 'PATCH' : 'POST', body: JSON.stringify(body) })
      onSaved()
    } catch (err) {
      setError(errText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <div className="row-2">
        <label className="field"><span>Ketish sanasi</span><input className="input" type="date" value={dep} onChange={(e) => onDep(e.target.value)} required /></label>
        <label className="field"><span>Qaytish sanasi</span><input className="input" type="date" value={ret} onChange={(e) => setRet(e.target.value)} min={dep} required /></label>
      </div>
      <label className="field"><span>Joylar soni</span>
        <input className="input" type="number" min={group?.reserved_seats || 1} max={1000} value={seats} onChange={(e) => setSeats(e.target.value)} required />
        {group && group.reserved_seats > 0 && <span className="muted small">{group.reserved_seats} ta joy band — bundan kam qilib bo'lmaydi</span>}
      </label>
      <label className="field"><span>Reys</span>
        <input className="input" value={flight} onChange={(e) => setFlight(e.target.value)} placeholder="Toshkent – Jidda, HY 0000" />
      </label>
      <label className="check">
        <input type="checkbox" checked={custom} onChange={(e) => setCustom(e.target.checked)} />
        <span>Bu guruh uchun alohida narx (bo'lmasa paket narxi: {ROOM_ORDER.filter((r) => r in pkg.room_prices).map((r) => money(pkg.room_prices[r], pkg.currency)).join(' / ')})</span>
      </label>
      {custom && <PricesInput value={prices} onChange={setPrices} currency={pkg.currency} />}
      <ErrorText error={error} />
      <button className="btn btn-primary" disabled={busy}>{busy ? 'Saqlanmoqda…' : 'Saqlash'}</button>
    </form>
  )
}
