/** Pul va sana formati (DESIGN.md, 8-bo'lim): "$1 450", "12 650 000 so'm", "15-yanvar". */

export const MONTHS = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']

function group(int: string): string {
  // Bo'linmaydigan bo'shliq: "$2 300" hech qachon ikki qatorga bo'linib ketmasin
  return int.replace(/\B(?=(\d{3})+(?!\d))/g, '\u00A0')
}

export function money(amount: number | string, currency: string): string {
  const v = typeof amount === 'string' ? Number(amount) : amount
  const cents = Math.round(Math.abs(v) * 100) % 100 !== 0
  const [int, frac] = Math.abs(v).toFixed(cents ? 2 : 0).split('.')
  const s = (v < 0 ? '−' : '') + group(int) + (frac ? `,${frac}` : '')
  return currency === 'USD' ? (v < 0 ? `−$${s.slice(1)}` : `$${s}`) : `${s}\u00A0so'm`
}

/**
 * Dollar narxining so'mdagi taxminiy qiymati: "≈ 15,8 mln so'm". Kurs yo'q bo'lsa yoki narx
 * allaqachon so'mda bo'lsa — null (hech narsa ko'rsatilmaydi).
 */
export function approxUzs(amount: number | string | null | undefined, currency: string, rate: string | null | undefined): string | null {
  const r = Number(rate)
  const v = Number(amount)
  if (currency !== 'USD' || !rate || !Number.isFinite(r) || r <= 0 || !Number.isFinite(v) || v <= 0) return null
  const uzs = v * r
  if (uzs >= 1_000_000) {
    const mln = (Math.round(uzs / 100_000) / 10).toFixed(1).replace(/\.0$/, '').replace('.', ',')
    return `≈ ${mln} mln so'm`
  }
  return `≈ ${group(String(Math.round(uzs / 1000) * 1000))} so'm`
}

function parts(iso: string): [number, number, number] {
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  return [y, m, d]
}

/** Yil faqat sana bugundan ~10 oydan uzoq yoki o'tmishda bo'lsa yoziladi: "15-yanvar", "15-yanvar, 2028". */
function needsYear(iso: string): boolean {
  const days = (Date.parse(iso.slice(0, 10)) - Date.now()) / 86_400_000
  return days < -30 || days > 300
}

/** "2027-01-15" -> "15-yanvar" (qisqa: "15-yan") */
export function day(iso: string, short = false): string {
  const [y, m, d] = parts(iso)
  const name = short ? MONTHS[m - 1].slice(0, 3) : MONTHS[m - 1]
  return needsYear(iso) ? `${d}-${name}, ${y}` : `${d}-${name}`
}

/**
 * Sana oralig'i. Ixcham (katalog kartasi): "15–28-yanvar", "27-dek – 10-yan" (bir qatorga sig'sin).
 * To'liq (paket sahifasi): "15-yanvar – 28-yanvar".
 */
export function dateRange(from: string, to: string, compact = false): string {
  const [y1, m1, d1] = parts(from)
  const [y2, m2] = parts(to)
  if (compact && y1 === y2 && m1 === m2) {
    return `${d1}–${day(to)}`
  }
  if (compact) return `${day(from, true)} – ${day(to, true)}`
  return `${day(from)} – ${day(to)}`
}

/** "Yanvar" — filtr chiplari uchun */
export function monthName(m: number): string {
  const n = MONTHS[m - 1]
  return n[0].toUpperCase() + n.slice(1)
}

/** "12 ta joy qoldi" / "30 ta joy bor" / "Joy qolmadi" (Paket.png) */
export function seatsText(free: number, bookable: boolean): string {
  if (!bookable || free <= 0) return 'Joy qolmadi'
  return free <= 15 ? `${free} ta joy qoldi` : `${free} ta joy bor`
}

const islamicMonth = (() => {
  try {
    const f = new Intl.DateTimeFormat('en-u-ca-islamic-umalqura', { month: 'numeric', timeZone: 'UTC' })
    return f.resolvedOptions().calendar.startsWith('islamic') ? f : null
  } catch {
    return null
  }
})()

/** Sana Ramazon oyiga to'g'ri keladimi (Umm al-Qura taqvimi). Brauzer qo'llamasa — false. */
export function isRamadan(iso: string): boolean {
  if (!islamicMonth) return false
  const month = islamicMonth.formatToParts(new Date(`${iso.slice(0, 10)}T12:00:00Z`)).find((p) => p.type === 'month')
  return month?.value === '9'
}

/** "2026-12-18T04:32:00Z" -> "18-dekabr, 09:32" (Toshkent vaqti) */
export function dateTime(iso: string): string {
  const p = Object.fromEntries(
    new Intl.DateTimeFormat('en-GB', {
      timeZone: 'Asia/Tashkent',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hourCycle: 'h23',
    })
      .formatToParts(new Date(iso))
      .map((x) => [x.type, x.value]),
  )
  return `${day(`${p.year}-${p.month}-${p.day}`)}, ${p.hour}:${p.minute}`
}

/** "+998901234567" -> "+998 90 123 45 67" (boshqa davlat raqami — o'zgarishsiz) */
export function phone(raw: string): string {
  const m = /^\+998(\d{2})(\d{3})(\d{2})(\d{2})$/.exec(raw)
  return m ? `+998 ${m[1]} ${m[2]} ${m[3]} ${m[4]}` : raw
}
