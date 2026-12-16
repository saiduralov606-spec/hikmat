import { api } from './api'
import { initData } from './telegram'

/** Mini App istoriyalari (paneldan qo'yiladi): logotip ustidagi halqa va ko'rish oynasi. */

export type PublicStory = {
  id: number
  media_type: 'image' | 'video'
  file: string
  caption: string | null
  package_id: number | null
  created_at: string
}

export function storyFileUrl(file: string): string {
  return `/api/public/stories/files/${encodeURIComponent(file)}`
}

const SEEN_KEY = 'ht_seen_stories'
const SEEN_LIMIT = 200

export function seenIds(): Set<number> {
  try {
    const raw = JSON.parse(localStorage.getItem(SEEN_KEY) ?? '[]')
    return new Set(Array.isArray(raw) ? raw.filter((x) => typeof x === 'number') : [])
  } catch {
    return new Set()
  }
}

export function markSeen(id: number): void {
  const ids = seenIds()
  if (ids.has(id)) return
  ids.add(id)
  try {
    localStorage.setItem(SEEN_KEY, JSON.stringify([...ids].slice(-SEEN_LIMIT)))
  } catch {
    /* xotira to'la yoki yopiq — halqa shunchaki rangli qoladi */
  }
}

/** Birinchi ko'rilmagan istoriya (yo'q bo'lsa — boshidan). */
export function firstUnseen(stories: PublicStory[]): number {
  const seen = seenIds()
  const i = stories.findIndex((s) => !seen.has(s.id))
  return i === -1 ? 0 : i
}

/** "5 daqiqa oldin", "3 soat oldin", "2 kun oldin" */
export function ago(iso: string, now = Date.now()): string {
  const min = Math.max(0, Math.round((now - new Date(iso).getTime()) / 60_000))
  if (min < 1) return 'hozirgina'
  if (min < 60) return `${min} daqiqa oldin`
  const h = Math.floor(min / 60)
  if (h < 24) return `${h} soat oldin`
  return `${Math.floor(h / 24)} kun oldin`
}

/* ---------- Like va izoh (Telegram initData bilan; backend imzoni tekshiradi) ---------- */

export type StoryWithLike = PublicStory & { liked?: boolean }

function tgHeaders(): Record<string, string> {
  const d = initData()
  return d ? { 'X-Telegram-Init-Data': d } : {}
}

/** Telegram ichida ochilganmi (like/izoh faqat shunda ishlaydi). */
export function canReact(): boolean {
  return !!initData()
}

export function fetchStories(): Promise<StoryWithLike[]> {
  return api<StoryWithLike[]>('/public/stories', { headers: tgHeaders() })
}

export function setLike(id: number, liked: boolean): Promise<{ liked: boolean }> {
  return api(`/public/stories/${id}/like`, { method: 'PUT', body: JSON.stringify({ liked }), headers: tgHeaders() })
}

export function sendComment(id: number, text: string): Promise<{ id: number }> {
  return api(`/public/stories/${id}/comments`, { method: 'POST', body: JSON.stringify({ text }), headers: tgHeaders() })
}
