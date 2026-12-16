/**
 * Telegram WebApp SDK bilan ishlash (DESIGN.md, 7-bo'lim).
 * Brauzerda (Telegram'dan tashqarida) ochilsa ham ilova ishlaydi — SDK funksiyalari jim o'tkazib yuboriladi.
 */

type HapticStyle = 'light' | 'medium' | 'heavy' | 'rigid' | 'soft'

type MainButtonParams = {
  text?: string
  color?: string
  text_color?: string
  is_active?: boolean
  is_visible?: boolean
}

type MainButton = {
  setParams(p: MainButtonParams): void
  onClick(cb: () => void): void
  offClick(cb: () => void): void
  showProgress(leaveActive?: boolean): void
  hideProgress(): void
  hide(): void
}

type BackButton = {
  show(): void
  hide(): void
  onClick(cb: () => void): void
  offClick(cb: () => void): void
}

type WebApp = {
  initData: string
  ready(): void
  expand(): void
  isVersionAtLeast(v: string): boolean
  setHeaderColor(color: string): void
  setBackgroundColor(color: string): void
  MainButton: MainButton
  BackButton: BackButton
  requestContact?(cb?: (shared: boolean) => void): void
  openLink(url: string): void
  disableVerticalSwipes?(): void
  enableVerticalSwipes?(): void
  openTelegramLink?(url: string): void
  HapticFeedback?: {
    impactOccurred(style: HapticStyle): void
    notificationOccurred(type: 'error' | 'success' | 'warning'): void
  }
}

declare global {
  interface Window {
    Telegram?: { WebApp?: WebApp }
  }
}

// tailwind tokenlari bilan bir xil (DESIGN.md, 1-bo'lim) — Telegram faqat HEX qabul qiladi
export const BG_COLOR = '#F6F0E6' // bg
const PRIMARY = '#3E5A1F' // primary
const DISABLED_BG = '#E4DCCD' // line
const DISABLED_TEXT = '#5C6352' // ink-muted

export function webApp(): WebApp | null {
  const w = window.Telegram?.WebApp
  // SDK brauzerda ham yuklanadi, lekin initData faqat Telegram ichida bo'ladi
  return w && w.initData ? w : null
}

export function initTelegram(): void {
  const w = webApp()
  if (!w) return
  w.ready()
  w.expand()
  if (w.isVersionAtLeast('6.1')) {
    w.setHeaderColor(BG_COLOR)
    w.setBackgroundColor(BG_COLOR)
  }
}

export function haptic(style: HapticStyle = 'light'): void {
  webApp()?.HapticFeedback?.impactOccurred(style)
}

/** Telegram'ning pastki MainButton tugmasi. Telegram'dan tashqarida null. */
export function mainButton(): MainButton | null {
  return webApp()?.MainButton ?? null
}

export function mainButtonParams(text: string, active: boolean): MainButtonParams {
  return {
    text,
    color: active ? PRIMARY : DISABLED_BG,
    text_color: active ? '#FFFFFF' : DISABLED_TEXT,
    is_active: active,
    is_visible: true,
  }
}

/** Sarlavhadagi orqaga tugmasi (6.1+). Telegram'dan tashqarida null. */
export function backButton(): BackButton | null {
  const w = webApp()
  return w && w.isVersionAtLeast('6.1') ? w.BackButton : null
}

/**
 * Telefon raqamini ulashishni so'rash (6.9+). Kontakt botga xabar bo'lib boradi, bot uni
 * tekshirib backendga yuboradi (rejadagi 8.6). `null` — bu Telegram versiyasida imkoni yo'q.
 */
export function requestContact(): Promise<boolean> | null {
  const w = webApp()
  if (!w || !w.isVersionAtLeast('6.9') || !w.requestContact) return null
  return new Promise((resolve) => w.requestContact!((shared) => resolve(Boolean(shared))))
}

export function initData(): string | null {
  return webApp()?.initData || null
}

/** Natija tebranishi: bron qabul qilindi / xato. */
export function notify(type: 'success' | 'error' | 'warning'): void {
  webApp()?.HapticFeedback?.notificationOccurred(type)
}

/** Faylni (viza, chipta) ochish: Telegram ichida — tashqi brauzerda, aks holda yangi oynada. */
export function openExternal(url: string): void {
  const w = webApp()
  if (w) w.openLink(url)
  else window.open(url, '_blank', 'noopener')
}

/** t.me havolasi (botga yozish): Telegram ichida Mini App yopilmasdan chat ochiladi. */
export function openTelegram(url: string): void {
  const w = webApp()
  if (w?.openTelegramLink && w.isVersionAtLeast('6.1')) w.openTelegramLink(url)
  else if (w) w.openLink(url)
  else window.open(url, '_blank', 'noopener')
}

/** Pastga surib Mini App'ni yopishni vaqtincha o'chirish (istoriya ko'rilayotganda; Bot API 7.7+). */
export function setVerticalSwipes(enabled: boolean): void {
  const w = webApp()
  if (!w || !w.isVersionAtLeast('7.7')) return
  if (enabled) w.enableVerticalSwipes?.()
  else w.disableVerticalSwipes?.()
}
