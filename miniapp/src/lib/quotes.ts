/** Mijoz ekranlaridagi ruhiy jumlalar (Hikmat Travel). Matnni shu yerda o'zgartirish kifoya. */

export const QUOTES = [
  "Qalbingiz Ka'bani sog'insa, demak niyat vaqti kelgan.",
  "Eng go'zal safar — Alloh sari qo'yilgan qadam.",
  'Robbimiz barchamizga Baytulloh ziyoratini nasib etsin.',
  "Allohning uyiga mehmon bo'lish — ulug' ne'mat.",
  'Bir niyat, ming duo, bir muqaddas manzil.',
] as const

/** Brendning asosiy jumlasi (kirish ekrani, Yordam). */
export const MOTTO = QUOTES[2]
export const QUOTE_LONGING = QUOTES[0]
export const QUOTE_GUEST = QUOTES[3]

/** Har kuni boshqa jumla (Toshkent kuni bo'yicha) — katalog oxiridagi kartada. */
export function quoteOfDay(now = new Date()): string {
  const day = Math.floor((now.getTime() + 5 * 3600_000) / 86_400_000)
  return QUOTES[day % QUOTES.length]
}
