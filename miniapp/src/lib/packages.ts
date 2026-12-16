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
