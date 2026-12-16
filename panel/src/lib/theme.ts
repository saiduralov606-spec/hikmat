/**
 * Panel mavzusi: yorug' (ko'k-oq) yoki qorong'i. Tanlov brauzerda saqlanadi; tanlanmagan bo'lsa
 * kompyuter sozlamasiga qaraladi. Birinchi chizishdan oldin index.html dagi skript qo'yadi —
 * sahifa ochilganda oq "chaqnash" bo'lmaydi.
 */
export type Theme = 'light' | 'dark'

const KEY = 'ht_theme'
// index.html dagi <meta name="theme-color"> uchun (brauzer paneli rangi) — --page bilan bir xil
const BAR_COLOR: Record<Theme, string> = { light: '#eef3f9', dark: '#0e1622' }

export function currentTheme(): Theme {
  return document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light'
}

export function applyTheme(theme: Theme, animate = false): void {
  const root = document.documentElement
  if (animate) {
    root.classList.add('theme-anim')
    window.setTimeout(() => root.classList.remove('theme-anim'), 300)
  }
  root.dataset.theme = theme
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', BAR_COLOR[theme])
}

export function setTheme(theme: Theme): void {
  try {
    localStorage.setItem(KEY, theme)
  } catch {
    // saqlab bo'lmasa ham shu sahifada ishlaydi
  }
  applyTheme(theme, true)
}

/** CSS o'zgaruvchilarini o'qiydi va mavzu almashganda qayta o'qiydi (SVG grafik ranglari uchun). */
export function readCssVars<K extends string>(names: readonly K[]): Record<K, string> {
  const cs = getComputedStyle(document.documentElement)
  return Object.fromEntries(names.map((n) => [n, cs.getPropertyValue(`--${n}`).trim()])) as Record<K, string>
}

export function onThemeChange(cb: () => void): () => void {
  const obs = new MutationObserver(cb)
  obs.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
  return () => obs.disconnect()
}
