/** Raqam, pul va sanalarni o'zbekcha ko'rinishga keltirish. */

const MONTHS = [
  'yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun',
  'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr',
]

/** 41824 -> "41 824" (bo'linmas bo'shliq bilan) */
export function num(n: number | string, decimals = 0): string {
  const v = typeof n === 'string' ? Number(n) : n
  const [int, frac] = Math.abs(v).toFixed(decimals).split('.')
  const grouped = int.replace(/\B(?=(\d{3})+(?!\d))/g, ' ')
  return (v < 0 ? '−' : '') + grouped + (frac && Number(frac) ? `,${frac}` : '')
}

export type Amounts = Record<string, string>

/**
 * Bitta valyutadagi summa: "$41 824" yoki "3 500 000 so'm".
 * Sent/tiyin bo'lsa ko'rsatiladi ("$262,50") — pul hech qachon yaxlitlanmaydi.
 */
export function money(amount: number | string, currency: string): string {
  const v = typeof amount === 'string' ? Number(amount) : amount
  const cents = Math.round(Math.abs(v) * 100) % 100 !== 0 ? 2 : 0
  if (currency === 'USD') return `${v < 0 ? '−' : ''}$${num(Math.abs(v), cents)}`
  if (currency === 'UZS') return `${num(v, cents)} so'm`
  return `${num(v, cents)} ${currency}`
}

/** Valyutalar bo'yicha summalar ro'yxati. Bo'sh bo'lsa 0 (asosiy valyutada). */
export function moneyList(amounts: Amounts, fallback = 'USD'): string[] {
  const entries = Object.entries(amounts).filter(([, v]) => Number(v) !== 0)
  if (entries.length === 0) return [money(0, fallback)]
  // USD birinchi
  entries.sort(([a], [b]) => (a === 'USD' ? -1 : b === 'USD' ? 1 : a.localeCompare(b)))
  return entries.map(([cur, v]) => money(v, cur))
}

/** "2026-12-27" -> "27-dekabr" (yil boshqa bo'lsa: "10-yanvar, 2027") */
export function day(iso: string, withYear?: boolean): string {
  const [y, m, d] = iso.split('-').map(Number)
  const thisYear = new Date().getFullYear()
  const base = `${d}-${MONTHS[m - 1]}`
  return withYear || (withYear === undefined && y !== thisYear) ? `${base}, ${y}` : base
}

/** Vaqt belgisi (timestamp) uchun: mahalliy sana bo'yicha "15-dekabr" */
export function dayOf(ts: string, withYear?: boolean): string {
  return day(new Date(ts).toLocaleDateString('en-CA'), withYear)
}

/** "15-dekabr, 13:44" */
export function dateTime(ts: string): string {
  const d = new Date(ts)
  return `${dayOf(ts)}, ${d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })}`
}

/** Bugungi mahalliy sana, YYYY-MM-DD */
export function todayIso(): string {
  return new Date().toLocaleDateString('en-CA')
}

/** Bugundan necha kun qolgani: "12 kun qoldi", "bugun", "3 kun o'tdi" */
export function daysFrom(iso: string, today: string): number {
  const ms = Date.parse(iso) - Date.parse(today)
  return Math.round(ms / 86_400_000)
}

/** [{currency, amount}] -> "$1 200 + 3 000 000 so'm" */
export function moneyOf(list: { currency: string; amount: string }[], fallback = 'USD'): string {
  return moneyList(Object.fromEntries(list.map((m) => [m.currency, m.amount])), fallback).join(' + ')
}
