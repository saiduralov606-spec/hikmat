/** Backend bilan aloqa. Token muddati o'tsa refresh token bilan bir marta yangilanadi. */

const BASE = '/api'
const ACCESS = 'ht_access'
const REFRESH = 'ht_refresh'

export type Role = 'director' | 'manager' | 'cashier' | 'agent'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export const tokens = {
  get access() {
    return localStorage.getItem(ACCESS)
  },
  get refresh() {
    return localStorage.getItem(REFRESH)
  },
  set(access: string, refresh: string) {
    localStorage.setItem(ACCESS, access)
    localStorage.setItem(REFRESH, refresh)
  },
  clear() {
    localStorage.removeItem(ACCESS)
    localStorage.removeItem(REFRESH)
  },
}

let onUnauthorized: () => void = () => {}
export function setUnauthorizedHandler(fn: () => void) {
  onUnauthorized = fn
}

async function errorMessage(res: Response): Promise<string> {
  try {
    const body = await res.json()
    if (typeof body.detail === 'string') return body.detail
    if (Array.isArray(body.detail)) return "Ma'lumot noto'g'ri kiritilgan"
  } catch {
    /* JSON emas */
  }
  if (res.status >= 500) return "Serverda xatolik. Birozdan keyin qayta urinib ko'ring"
  return `Xatolik (${res.status})`
}

let refreshing: Promise<boolean> | null = null

async function tryRefresh(): Promise<boolean> {
  const refresh = tokens.refresh
  if (!refresh) return false
  // Bir vaqtda bir nechta so'rov 401 olsa, refresh faqat bir marta yuboriladi
  refreshing ??= fetch(`${BASE}/auth/refresh`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh_token: refresh }),
  })
    .then(async (res) => {
      if (!res.ok) return false
      const t = await res.json()
      tokens.set(t.access_token, t.refresh_token)
      return true
    })
    .catch(() => false)
    .finally(() => {
      refreshing = null
    })
  return refreshing
}

export async function api<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  const headers = new Headers(init.headers)
  // FormData (fayl yuklash) uchun Content-Type ni brauzer o'zi qo'yadi
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  if (tokens.access) headers.set('Authorization', `Bearer ${tokens.access}`)

  let res: Response
  try {
    res = await fetch(`${BASE}${path}`, { ...init, headers })
  } catch {
    throw new ApiError(0, "Server bilan aloqa yo'q. Internetni tekshiring")
  }

  if (res.status === 401 && retry && tokens.refresh) {
    if (await tryRefresh()) return api<T>(path, init, false)
    tokens.clear()
    onUnauthorized()
  }
  if (!res.ok) throw new ApiError(res.status, await errorMessage(res))
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

/**
 * Hujjatni yangi oynada ochadi. Havola 5 daqiqa amal qiladi va har ochish audit logga yoziladi.
 * Oyna so'rovdan OLDIN ochiladi — aks holda brauzer uni popup deb bloklaydi.
 */
export async function openDocument(id: number) {
  const w = window.open('', '_blank')
  try {
    const { url } = await api<{ url: string }>(`/documents/${id}/link`)
    if (w) w.location.href = BASE + url
    else window.location.href = BASE + url
  } catch (err) {
    w?.close()
    throw err
  }
}

export async function documentUrl(id: number): Promise<string> {
  const { url } = await api<{ url: string }>(`/documents/${id}/link`)
  return BASE + url
}

/** Faylni (Excel hisobot) token bilan yuklab olib, brauzerda saqlashni boshlaydi. */
export async function download(path: string, retry = true): Promise<void> {
  const headers = new Headers()
  if (tokens.access) headers.set('Authorization', `Bearer ${tokens.access}`)
  let res: Response
  try {
    res = await fetch(`${BASE}${path}`, { headers })
  } catch {
    throw new ApiError(0, "Server bilan aloqa yo'q. Internetni tekshiring")
  }
  if (res.status === 401 && retry && (await tryRefresh())) return download(path, false)
  if (!res.ok) throw new ApiError(res.status, await errorMessage(res))
  const cd = res.headers.get('Content-Disposition') ?? ''
  const star = /filename\*=UTF-8''([^;]+)/.exec(cd)
  const plain = /filename="([^"]+)"/.exec(cd)
  const name = star ? decodeURIComponent(star[1]) : plain ? plain[1] : 'hisobot.xlsx'
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = name
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 10_000)
}

/** Paket rasmi manzili: yuklangan rasm nomi yoki (eski ma'lumotda) to'liq https havola. */
export function photoUrl(name: string): string {
  return /^https?:\/\//.test(name) ? name : `${BASE}/public/photos/${encodeURIComponent(name)}`
}

/** Istoriya fayli (rasm yoki video) manzili. */
export function storyUrl(file: string): string {
  return `${BASE}/public/stories/files/${encodeURIComponent(file)}`
}

/**
 * Fayl yuklash, foizini ko'rsatib (katta video uchun). fetch yuklash foizini bermaydi — XHR ishlatiladi.
 * Token muddati o'tgan bo'lsa bir marta yangilab qayta yuboradi.
 */
export function uploadWithProgress<T>(path: string, body: FormData, onProgress: (pct: number) => void, retry = true): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${BASE}${path}`)
    if (tokens.access) xhr.setRequestHeader('Authorization', `Bearer ${tokens.access}`)
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((e.loaded / e.total) * 100))
    xhr.onerror = () => reject(new ApiError(0, "Server bilan aloqa yo'q. Internetni tekshiring"))
    xhr.onload = async () => {
      if (xhr.status === 401 && retry && tokens.refresh) {
        if (await tryRefresh()) return uploadWithProgress<T>(path, body, onProgress, false).then(resolve, reject)
        tokens.clear()
        onUnauthorized()
      }
      if (xhr.status === 413) return reject(new ApiError(413, 'Fayl juda katta'))
      if (xhr.status < 200 || xhr.status >= 300) {
        let msg = xhr.status >= 500 ? "Serverda xatolik. Birozdan keyin qayta urinib ko'ring" : `Xatolik (${xhr.status})`
        try {
          const d = JSON.parse(xhr.responseText).detail
          if (typeof d === 'string') msg = d
        } catch {
          /* JSON emas */
        }
        return reject(new ApiError(xhr.status, msg))
      }
      resolve(JSON.parse(xhr.responseText) as T)
    }
    xhr.send(body)
  })
}
