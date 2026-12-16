/**
 * Kirish ekrani (index.html dagi #splash) — logotip animatsiyasi.
 * Ilova tayyor bo'lgach yashiriladi, lekin animatsiya oxirigacha ko'rinib ulgurishi uchun
 * kamida MIN_SHOW_MS turadi. Shu sessiyada ikkinchi marta (sahifa yangilansa) kutilmaydi.
 */
const MIN_SHOW_MS = 2500 // brend jumlasi (sp-quote) o'qib ulgurilsin
const SEEN_KEY = 'ht_splash_seen'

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
    seen = sessionStorage.getItem(SEEN_KEY) === '1'
    sessionStorage.setItem(SEEN_KEY, '1')
  } catch {
    // sessionStorage yopiq bo'lishi mumkin — oddiy holatdagidek ishlaymiz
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
