import type { Step } from '../components/Timeline'
import { day } from './format'
import type { BookingListItem, ClientDocument, ClientPassenger, DocumentType, Trip } from './types'

/** "Mening safarim" uchun hisoblar (rejadagi 8.2: safar holati to'lov holatidan alohida). */

const FINISHED = new Set(['cancelled', 'completed'])

/** Ko'rsatiladigan bron: eng yaqin faol safar, faol bo'lmasa — oxirgi bron. */
export function pickBooking(items: BookingListItem[]): BookingListItem | undefined {
  const active = items.filter((b) => !FINISHED.has(b.status)).sort((a, b) => a.departure_date.localeCompare(b.departure_date))
  return active[0] ?? items[0]
}

export function isFinished(status: string): boolean {
  return FINISHED.has(status)
}

/**
 * Reys matnini ikkiga ajratadi (Safar.png: "Toshkent → Jidda"):
 * "Toshkent – Jidda, Uzbekistan Airways" -> { route: "Toshkent → Jidda", extra: "Uzbekistan Airways" }.
 */
export function splitFlight(info: string | null): { route: string | null; extra: string | null } {
  const text = info?.trim()
  if (!text) return { route: null, extra: null }
  const [head, ...rest] = text.split(',')
  const route = head.trim().replace(/\s+[–—-]+\s+|\s*(?:->|→)\s*/, ' → ')
  return { route, extra: rest.join(',').trim() || null }
}

/** Toshkent bo'yicha bugundan ketish kunigacha qolgan kunlar. */
export function daysUntil(iso: string): number {
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Tashkent' }).format(new Date())
  return Math.round((Date.parse(iso.slice(0, 10)) - Date.parse(today)) / 86_400_000)
}

/** Har bir turdagi eng oxirgi hujjat (qayta yuklangan bo'lsa — yangisi). */
function latestDocs(p: ClientPassenger): Map<DocumentType, ClientDocument> {
  const m = new Map<DocumentType, ClientDocument>()
  for (const d of [...p.documents].sort((a, b) => a.id - b.id)) m.set(d.type, d)
  return m
}

export const DOC_LABEL: Record<DocumentType, string> = {
  passport: 'pasport',
  photo: 'rasm',
  vaccine: 'emlash sertifikati',
  visa: 'viza',
  ticket: 'chipta',
  other: 'hujjat',
}

/** Rad etilgan va qayta yuklanmagan hujjatlar: "Sardor — rasm xira chiqqan". */
export function rejectedDocs(t: Trip): { name: string; type: DocumentType; reason: string | null }[] {
  return t.passengers.flatMap((p) =>
    [...latestDocs(p).values()].filter((d) => d.status === 'rejected').map((d) => ({ name: p.full_name, type: d.type, reason: d.reject_reason })),
  )
}

/** "3 ta pasportdan 2 tasi qabul qilindi" */
function docsProgress(t: Trip): string {
  const need = t.passengers_count
  const accepted = t.passengers.filter((p) => latestDocs(p).get('passport')?.status === 'accepted').length
  if (t.passengers.length === 0) return 'Pasport va rasmlarni tayyorlang'
  return `${need} ta pasportdan ${accepted} tasi qabul qilindi`
}

function visaProgress(t: Trip): string | undefined {
  if (t.passengers.length === 0) return undefined
  const issued = t.passengers.filter((p) => p.visa_status === 'issued').length
  return `${t.passengers.length} ta yo'lovchidan ${issued} tasiga viza berildi`
}

/**
 * Safar bosqichlari (Safar.png). Bron holati → joriy bosqich:
 * new → "Bron tasdiqlandi" kutilmoqda; confirmed/documents → hujjatlar; visa_processing → viza;
 * visa_ready → chipta; ticket_ready/traveling → jo'nash; completed — hammasi bajarilgan.
 */
export function tripSteps(t: Trip): Step[] {
  const current: Record<string, number> = {
    new: 1,
    confirmed: 2,
    documents: 2,
    visa_processing: 3,
    visa_ready: 4,
    ticket_ready: 5,
    traveling: 5,
    completed: 6,
  }
  const at = current[t.status] ?? 0
  const state = (i: number): Step['state'] => (i < at ? 'done' : i === at ? 'current' : 'todo')

  return [
    { label: 'Ariza qabul qilindi', state: state(0) },
    { label: at > 1 ? 'Bron tasdiqlandi' : 'Bronni tasdiqlash', sub: at === 1 ? "Oldindan to'lov kutilmoqda" : undefined, state: state(1) },
    {
      label: at > 2 ? 'Hujjatlar qabul qilindi' : at === 2 ? 'Hujjatlar tekshirilmoqda' : 'Hujjatlar',
      sub: at === 2 ? docsProgress(t) : undefined,
      state: state(2),
    },
    { label: at > 3 ? 'Viza tayyor' : at === 3 ? 'Viza rasmiylashtirilmoqda' : 'Viza', sub: at === 3 ? visaProgress(t) : undefined, state: state(3) },
    { label: at > 4 ? 'Aviachipta tayyor' : 'Aviachipta', state: state(4) },
    {
      label: t.status === 'completed' ? 'Safar yakunlandi' : t.status === 'traveling' ? 'Safardasiz' : "Safarga jo'nash",
      sub: at === 5 && t.status !== 'traveling' ? day(t.departure_date) : undefined,
      state: t.status === 'completed' ? 'done' : state(5),
    },
  ]
}

/** Talab qilinadigan hujjatlar: har bir yo'lovchiga (bron soni bo'yicha) pasport va rasm. */
export function docsCount(t: Trip): { accepted: number; pending: number; needed: number } {
  const needed = t.passengers_count * t.required_documents.length
  const count = (status: ClientDocument['status']) =>
    t.passengers.reduce((n, p) => {
      const docs = latestDocs(p)
      return n + t.required_documents.filter((type) => docs.get(type)?.status === status).length
    }, 0)
  return { accepted: count('accepted'), pending: count('pending'), needed }
}
