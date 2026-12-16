import { FileText, Upload } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { BackAction } from '../components/BackAction'
import { Button } from '../components/Button'
import { Card, CardTitle } from '../components/Card'
import { Chip, DocumentStatusChip } from '../components/Chip'
import { Field, Input } from '../components/Form'
import { ErrorState, Skeleton } from '../components/States'
import { ApiError } from '../lib/api'
import { authApi, useSession } from '../lib/auth'
import { cn } from '../lib/cn'
import { isFinished } from '../lib/trip'
import { notify, openExternal } from '../lib/telegram'
import type { ClientDocument, ClientPassenger, DocumentType, Trip } from '../lib/types'

/**
 * Hujjatlar: har bir yo'lovchi uchun pasport va fotosurat yuklash (rejadagi 11-bo'lim, Mini App 6-ekran),
 * kompaniya bergan viza va chiptani ochish. Dizayn rasmi yo'q — Safar.png va DESIGN.md komponentlari asosida.
 */

const MAX_MB = 10
const ACCEPT = 'image/jpeg,image/png,image/webp,application/pdf'

const REQUIRED_LABEL: Partial<Record<DocumentType, [string, string]>> = {
  passport: ['Pasport', "Rasm sahifasi to'liq, o'qiladigan bo'lsin"],
  photo: ['Fotosurat', '3×4, oq fonda, yuz ochiq'],
  vaccine: ['Emlash sertifikati', 'Meningit ACWY'],
}
const ISSUED_LABEL: Partial<Record<DocumentType, string>> = { visa: 'Viza', ticket: 'Aviachipta' }
const VISA: Record<ClientPassenger['visa_status'], [string, 'neutral' | 'warn' | 'success' | 'danger']> = {
  not_started: ['Viza: hali topshirilmagan', 'neutral'],
  submitted: ['Viza: topshirildi', 'warn'],
  issued: ['Viza: berildi', 'success'],
  rejected: ['Viza: rad etildi', 'danger'],
}

export function DocumentsPage() {
  const { id } = useParams()
  const session = useSession()
  return (
    <div className="mx-auto max-w-[480px]">
      <header className="flex min-h-[68px] items-center gap-3 px-4 pb-2.5 pt-[14px]">
        <BackAction fallback={`/trip?b=${id}`} />
        <h1 className="m-0 text-xl font-extrabold">Hujjatlar</h1>
      </header>
      <main className="flex flex-col gap-[14px] px-screen pb-6 pt-1.5">
        {session.state.kind === 'ready' ? (
          <DocumentsView bookingId={Number(id)} />
        ) : session.state.kind === 'error' ? (
          <ErrorState message={session.state.message} onRetry={session.retry} />
        ) : session.state.kind === 'loading' || session.state.kind === 'linking' ? (
          <PageSkeleton />
        ) : (
          <ErrorState message="Hujjatlarni yuklash uchun ilovani botdagi «Ilova» tugmasi orqali oching." />
        )}
      </main>
    </div>
  )
}

function DocumentsView({ bookingId }: { bookingId: number }) {
  const [trip, setTrip] = useState<Trip | null>(null)
  const [error, setError] = useState<ApiError | null>(null)

  const load = useCallback(async () => {
    try {
      setTrip(await authApi<Trip>(`/me/bookings/${bookingId}`))
      setError(null)
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(0, 'Xatolik yuz berdi'))
    }
  }, [bookingId])

  useEffect(() => {
    void load()
  }, [load])

  if (error && !trip) return <ErrorState message={error.message} onRetry={error.status === 404 ? undefined : load} />
  if (!trip) return <PageSkeleton />

  const closed = isFinished(trip.status)
  const missing = trip.passengers_count - trip.passengers.length
  const docTypes = trip.required_documents

  return (
    <>
      <p className="-mt-2 m-0 text-[13px] text-ink-muted">
        {trip.package_name} · Bron kodi: {trip.code}
      </p>
      {!closed && (
        <Card variant="tint" padding="none" className="px-4 py-[14px] text-[13px] leading-[1.45]">
          Har bir yo'lovchi uchun pasportning rasm sahifasi va fotosurat kerak. Telefon kamerasi bilan aniq, yorug' joyda suratga oling. JPG, PNG yoki PDF, {MAX_MB} MB
          gacha. Pasport ma'lumotlarini menejer rasmdan o'zi kiritadi.
        </Card>
      )}

      {trip.passengers.map((p, i) => (
        <PassengerCard key={p.id} index={i} passenger={p} docTypes={docTypes} closed={closed} onChange={load} />
      ))}

      {!closed && missing > 0 && <AddPassenger bookingId={trip.id} index={trip.passengers.length} left={missing} onAdded={load} />}
    </>
  )
}

/** Har bir turdagi eng oxirgi hujjat (qayta yuklangan bo'lsa — yangisi). */
function latest(p: ClientPassenger): Map<DocumentType, ClientDocument> {
  const m = new Map<DocumentType, ClientDocument>()
  for (const d of [...p.documents].sort((a, b) => a.id - b.id)) m.set(d.type, d)
  return m
}

function PassengerCard({ index, passenger: p, docTypes, closed, onChange }: { index: number; passenger: ClientPassenger; docTypes: DocumentType[]; closed: boolean; onChange: () => Promise<void> }) {
  const docs = latest(p)
  const issued = (['visa', 'ticket'] as DocumentType[]).map((t) => docs.get(t)).filter((d): d is ClientDocument => Boolean(d))
  const [visaLabel, visaTone] = VISA[p.visa_status]
  return (
    <Card as="article" className="flex flex-col gap-1" aria-label={`${index + 1}-yo'lovchi: ${p.full_name}`}>
      <div className="flex items-start justify-between gap-3 pb-1">
        <div className="flex min-w-0 flex-col">
          <span className="text-xs text-ink-muted">{index + 1}-yo'lovchi</span>
          <CardTitle className="break-words">{p.full_name}</CardTitle>
        </div>
        {p.visa_status !== 'not_started' && <Chip tone={visaTone}>{visaLabel}</Chip>}
      </div>
      {docTypes.map((t) => (
        <DocRow key={t} passengerId={p.id} type={t} doc={docs.get(t)} closed={closed} onUploaded={onChange} />
      ))}
      {issued.map((d) => (
        <IssuedRow key={d.id} doc={d} />
      ))}
    </Card>
  )
}

function DocRow({ passengerId, type, doc, closed, onUploaded }: { passengerId: number; type: DocumentType; doc?: ClientDocument; closed: boolean; onUploaded: () => Promise<void> }) {
  const input = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [title, hint] = REQUIRED_LABEL[type] ?? [type, '']
  const canUpload = !closed && (!doc || doc.status === 'rejected')

  async function upload(file: File) {
    setError(null)
    if (file.size > MAX_MB * 1024 * 1024) return setError(`Fayl ${MAX_MB} MB dan katta. Kichikroq rasm tanlang.`)
    setBusy(true)
    try {
      const body = new FormData()
      body.append('type', type)
      body.append('file', file)
      await authApi(`/me/passengers/${passengerId}/documents`, { method: 'POST', body })
      notify('success')
      await onUploaded()
    } catch (e) {
      notify('error')
      setError(e instanceof ApiError ? e.message : 'Yuklab bo\'lmadi')
    } finally {
      setBusy(false)
      if (input.current) input.current.value = ''
    }
  }

  return (
    <div className="flex flex-col gap-1.5 border-t border-line-soft py-3 last:pb-0">
      <div className="flex items-center justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-0.5">
          <span className="text-[15px] font-bold">{title}</span>
          {doc ? <DocumentStatusChip status={doc.status} className="self-start" /> : <span className="text-xs text-ink-muted">{hint}</span>}
        </div>
        {canUpload && (
          <>
            <input
              ref={input}
              type="file"
              accept={ACCEPT}
              className="sr-only"
              tabIndex={-1}
              aria-hidden
              onChange={(e) => {
                const f = e.target.files?.[0]
                if (f) void upload(f)
              }}
            />
            <Button
              variant={doc ? 'accent' : 'tonal'}
              loading={busy}
              icon={<Upload size={16} strokeWidth={2.4} aria-hidden />}
              onClick={() => input.current?.click()}
              aria-label={`${title}: ${doc ? 'qayta yuklash' : 'yuklash'}`}
            >
              {doc ? 'Qayta yuklash' : 'Yuklash'}
            </Button>
          </>
        )}
      </div>
      {doc?.status === 'rejected' && doc.reject_reason && <p className="m-0 text-[13px] text-danger">Sababi: {doc.reject_reason}</p>}
      {error && (
        <p role="alert" className="m-0 text-[13px] font-semibold text-danger">
          {error}
        </p>
      )}
    </div>
  )
}

/** Kompaniya bergan hujjat (viza, chipta): 5 daqiqalik havola bilan ochiladi. */
function IssuedRow({ doc }: { doc: ClientDocument }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const title = ISSUED_LABEL[doc.type] ?? 'Hujjat'

  async function open() {
    setBusy(true)
    setError(null)
    try {
      const { url } = await authApi<{ url: string }>(`/me/documents/${doc.id}/link`)
      openExternal(`${window.location.origin}/api${url}`)
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Ochib bo\'lmadi')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex flex-col gap-1.5 border-t border-line-soft py-3 last:pb-0">
      <div className="flex items-center justify-between gap-3">
        <span className="flex items-center gap-2 text-[15px] font-bold">
          <FileText size={18} strokeWidth={2} aria-hidden className="text-primary" />
          {title} tayyor
        </span>
        <Button variant="outline" loading={busy} onClick={open}>
          Ochish
        </Button>
      </div>
      {error && (
        <p role="alert" className="m-0 text-[13px] font-semibold text-danger">
          {error}
        </p>
      )}
    </div>
  )
}

/** Yo'lovchi qo'shish: ism pasportdagidek (lotin) va jinsi. Qolganini menejer pasport rasmidan to'ldiradi. */
function AddPassenger({ bookingId, index, left, onAdded }: { bookingId: number; index: number; left: number; onAdded: () => Promise<void> }) {
  const [name, setName] = useState('')
  const [gender, setGender] = useState<'male' | 'female' | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const latinOk = /^[A-Za-z][A-Za-z '-]{2,}$/.test(name.trim())

  async function submit() {
    if (!latinOk || !gender) return
    setBusy(true)
    setError(null)
    try {
      await authApi(`/me/bookings/${bookingId}/passengers`, { method: 'POST', body: JSON.stringify({ full_name: name.trim(), gender }) })
      notify('success')
      setName('')
      setGender(null)
      await onAdded()
    } catch (e) {
      notify('error')
      setError(e instanceof ApiError ? e.message : "Qo'shib bo'lmadi")
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card as="section" className="flex flex-col gap-3" aria-labelledby="add-pax">
      <div className="flex flex-col">
        <span className="text-xs text-ink-muted">{index + 1}-yo'lovchi</span>
        <CardTitle id="add-pax">Yo'lovchini qo'shing</CardTitle>
        {left > 1 && <span className="text-[13px] text-ink-muted">Yana {left} ta yo'lovchi kiritiladi</span>}
      </div>
      <Field label="Ism va familiya" hint={name && !latinOk ? 'Faqat lotin harflari, pasportdagidek' : 'Pasportdagidek, lotin harflarida'}>
        {(id) => (
          <Input
            id={id}
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="KARIMOV KARIM"
            autoCapitalize="characters"
            autoComplete="off"
            maxLength={200}
            aria-invalid={Boolean(name) && !latinOk}
          />
        )}
      </Field>
      <div className="flex flex-col gap-1.5">
        <span id="gender-label" className="text-[13px] font-bold text-ink-2">
          Jinsi
        </span>
        <div role="radiogroup" aria-labelledby="gender-label" className="grid grid-cols-2 gap-1 rounded-input border border-line bg-surface p-1">
          {(['male', 'female'] as const).map((g) => (
            <button
              key={g}
              type="button"
              role="radio"
              aria-checked={gender === g}
              onClick={() => setGender(g)}
              className={cn('h-9 rounded-chip text-sm font-bold transition', gender === g ? 'bg-primary text-white' : 'text-ink-2')}
            >
              {g === 'male' ? 'Erkak' : 'Ayol'}
            </button>
          ))}
        </div>
      </div>
      {error && (
        <p role="alert" className="m-0 text-[13px] font-semibold text-danger">
          {error}
        </p>
      )}
      <Button variant="tonal" block loading={busy} disabled={!latinOk || !gender} onClick={submit}>
        Qo'shish
      </Button>
    </Card>
  )
}

function PageSkeleton() {
  return (
    <div className="flex flex-col gap-[14px]" aria-hidden>
      <Skeleton className="h-16 rounded-card" />
      <Skeleton className="h-44 rounded-card" />
    </div>
  )
}
