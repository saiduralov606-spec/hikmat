import type { BookingRules, PublicGroup, PublicPackage, RoomType } from './types'

export const ROOM_ORDER: RoomType[] = ['quad', 'triple', 'double']
export const ROOM_LABEL: Record<RoomType, string> = {
  quad: '4 kishilik xona',
  triple: '3 kishilik xona',
  double: '2 kishilik xona',
}

/** Bron qilsa bo'ladigan guruh: ochiq va bo'sh joyi bor. */
export function bookable(g: PublicGroup): boolean {
  return g.status === 'open' && g.free_seats > 0
}

/** Guruhdagi eng arzon xona narxi (bir kishi uchun). JSON'da satr — raqamga aylantirib solishtiriladi. */
export function groupMinPrice(g: PublicGroup): number | null {
  const prices = Object.values(g.room_prices)
    .map(Number)
    .filter((v) => Number.isFinite(v))
  return prices.length ? Math.min(...prices) : null
}

/** Xona turiga qarab narx farq qiladimi ("$1 150 dan" deb yozish uchun). */
export function priceVaries(p: PublicPackage, g?: PublicGroup): boolean {
  const src = g ? Object.values(g.room_prices) : p.groups.flatMap((x) => Object.values(x.room_prices))
  return new Set(src.map(Number)).size > 1
}

/** Kartochka uchun: Haramgacha masofa ("Makkah, Haramdan 400 m" -> "Haramdan 400 m"). */
export function haramDistance(p: PublicPackage): string | null {
  const h = p.hotel_makkah ?? ''
  const part = h.split(',').map((x) => x.trim()).find((x) => /haram/i.test(x))
  return part ?? null
}

export function packagePrice(p: PublicPackage, g?: PublicGroup): number | null {
  const fromGroup = g ? groupMinPrice(g) : null
  if (fromGroup !== null) return fromGroup
  return p.min_price !== null ? Number(p.min_price) : null
}

/** Ko'rsatish uchun guruh: avval bo'sh joyi borlarning eng yaqini, bo'lmasa eng yaqini. Ro'yxat sana bo'yicha tartiblangan. */
export function nearestGroup(groups: PublicGroup[]): PublicGroup | undefined {
  return groups.find(bookable) ?? groups[0]
}

/** "Makka 9 · Madina 4 kecha" */
export function nightsText(p: PublicPackage): string | null {
  const parts = [p.nights_makkah > 0 && `Makka ${p.nights_makkah}`, p.nights_madinah > 0 && `Madina ${p.nights_madinah}`].filter(Boolean)
  return parts.length ? `${parts.join(' · ')} kecha` : null
}

/** Tavsif bo'sh bo'lsa: "Makkada 9 kecha, Madinada 4 kecha." */
export function packageSummary(p: PublicPackage): string | null {
  if (p.description?.trim()) return p.description.trim()
  const parts = [p.nights_makkah > 0 && `Makkada ${p.nights_makkah} kecha`, p.nights_madinah > 0 && `Madinada ${p.nights_madinah} kecha`].filter(Boolean)
  return parts.length ? `${parts.join(', ')}.` : null
}

/**
 * Oldindan to'lov — backenddagi BookingSettings.prepayment_required bilan bir xil formula:
 * foiz bo'lsa narxdan foiz (sentgacha yaxlitlanadi), aks holda har yo'lovchiga summa (jami narxdan oshmaydi).
 */
export function prepayment(rules: BookingRules, total: number, passengers: number): number {
  const v = Number(rules.prepayment_value)
  if (rules.prepayment_mode === 'per_passenger') return Math.min(v * passengers, total)
  return Math.round(total * v) / 100
}

/* ---------- Katalog tepasidagi karusel ---------- */

export type FeaturedKind = 'cheapest' | 'last_seats' | 'soon' | 'ramadan' | 'premium'

export type Featured = { kind: FeaturedKind; pkg: PublicPackage; group: PublicGroup; price: number | null }

const SOON_DAYS = 30
const DAY_MS = 86_400_000

/**
 * Eng qiziqarli takliflar — admin hech narsa belgilamaydi, ma'lumotdan o'zi tanlanadi:
 * eng arzon, joyi tugayotgan, tez orada uchadigan, Ramazon va eng qulay (eng qimmat) paket.
 * Har paket bir marta chiqadi; faqat bron qilsa bo'ladigan sanalar olinadi.
 */
export function pickFeatured(
  packages: PublicPackage[],
  isRamadan: (iso: string) => boolean,
  today: Date = new Date(),
  limit = 3, // ro'yxatda hamma paket baribir bor — karuselda faqat eng qiziqlari
): Featured[] {
  const options = packages.flatMap((pkg) =>
    pkg.groups.filter(bookable).map((group) => ({ pkg, group, price: packagePrice(pkg, group) })),
  )
  if (options.length === 0) return []
  const byDate = [...options].sort((a, b) => a.group.departure_date.localeCompare(b.group.departure_date))
  const priced = options.filter((o) => o.price !== null)
  const days = (iso: string) => (new Date(`${iso}T00:00:00`).getTime() - today.getTime()) / DAY_MS

  // Har toifa — nomzodlar tartibi; karuselda hali yo'q birinchi paket olinadi
  const candidates: [FeaturedKind, typeof options][] = [
    ['last_seats', byDate.filter((o) => o.group.free_seats <= 10).sort((a, b) => a.group.free_seats - b.group.free_seats)],
    ['cheapest', [...priced].sort((a, b) => a.price! - b.price!).slice(0, 1)],
    ['premium', [...priced].sort((a, b) => b.price! - a.price!).slice(0, 1)],
    ['ramadan', byDate.filter((o) => isRamadan(o.group.departure_date))],
    ['soon', byDate.filter((o) => days(o.group.departure_date) <= SOON_DAYS)],
  ]

  const seen = new Set<number>()
  const out: Featured[] = []
  for (const [kind, list] of candidates) {
    const o = list.find((x) => !seen.has(x.pkg.id))
    if (!o) continue
    seen.add(o.pkg.id)
    out.push({ kind, ...o })
  }
  // Kam bo'lsa — qolgan paketlarning eng yaqin sanasi bilan to'ldiriladi
  for (const o of byDate) {
    if (out.length >= Math.min(limit, 3)) break
    if (seen.has(o.pkg.id)) continue
    seen.add(o.pkg.id)
    out.push({ kind: 'soon', ...o })
  }
  return out.slice(0, limit)
}
