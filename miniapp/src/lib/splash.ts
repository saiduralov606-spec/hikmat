/**
 * Kirish ekrani (index.html dagi #splash) — logotip animatsiyasi.
 * Ilova tayyor bo'lgach yashiriladi, lekin animatsiya oxirigacha ko'rinib ulgurishi uchun
 * kamida MIN_SHOW_MS turadi — lekin kuniga faqat bir marta. Shu kuni ilova yana ochilsa,
 * kirish ekrani ilova tayyor bo'lishi bilan yopiladi (har safar 2,5 soniya kuttirmaslik uchun).
 */
const MIN_SHOW_MS = 2500 // brend jumlasi (sp-quote) o'qib ulgurilsin
const SEEN_KEY = 'ht_splash_day'

/** Bugungi sana, Toshkent vaqti bilan: "2026-12-17" */
function today(): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Tashkent' }).format(new Date())
}

declare global {
  interface Window {
    __splashStart?: number
  }
}

let started = false

export function hideSplash(): void {
  const el = document.getElementById('splash')
  // StrictMode'da effekt ikki marta chaqiriladi — faqat birinchisi hisoblanadi
  if (!el || started) return
  started = true

  let seen = false
  try {
    const d = today()
    seen = localStorage.getItem(SEEN_KEY) === d
    localStorage.setItem(SEEN_KEY, d)
  } catch {
    // localStorage yopiq bo'lishi mumkin — oddiy holatdagidek ishlaymiz
  }
  const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  const shown = Date.now() - (window.__splashStart ?? Date.now())
  const wait = seen || reduced ? 0 : Math.max(0, MIN_SHOW_MS - shown)

  window.setTimeout(() => {
    el.classList.add('sp-hide')
    // transitionend kelmasa ham (fon yorlig'ida) olib tashlanadi
    window.setTimeout(() => el.remove(), 450)
  }, wait)
}
