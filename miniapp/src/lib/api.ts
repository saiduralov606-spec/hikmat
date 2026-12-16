import { useCallback, useEffect, useState } from 'react'

/** Backend /api orqali (lokalda Vite proxy, serverda nginx). */
const BASE = '/api'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(BASE + path, {
      ...init,
      // Fayl (FormData) yuborilganda Content-Type'ni brauzer o'zi qo'yadi (multipart boundary bilan)
      headers: { ...(typeof init?.body === 'string' ? { 'Content-Type': 'application/json' } : {}), ...init?.headers },
    })
  } catch {
    throw new ApiError(0, "Internet bilan aloqa yo'q. Qayta urinib ko'ring.")
  }
  if (!res.ok) {
    let msg = res.status >= 500 ? "Serverda xatolik. Birozdan keyin qayta urinib ko'ring." : 'Xatolik yuz berdi'
    try {
      const body = await res.json()
      if (res.status < 500 && typeof body?.detail === 'string') msg = body.detail
    } catch {
      /* JSON emas */
    }
    throw new ApiError(res.status, msg)
  }
  // 204 (masalan /me/consent) — tanasi yo'q
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

/*
 * Oddiy xotira keshi: orqaga qaytganda sahifa darhol chiziladi (scroll joyi ham saqlanadi),
 * fonda esa yangi ma'lumot so'raladi.
 */
const cache = new Map<string, unknown>()

export function cached<T>(path: string): T | undefined {
  return cache.get(path) as T | undefined
}

/** Bron qilingandan keyin: bo'sh joylar o'zgardi — katalog va paket qayta so'raladi. */
export function invalidate(prefix: string): void {
  for (const k of [...cache.keys()]) if (k.startsWith(prefix)) cache.delete(k)
}

export function useApi<T>(path: string | null, initial?: T) {
  const [data, setData] = useState<T | undefined>(() => (path ? (cached<T>(path) ?? initial) : undefined))
  const [error, setError] = useState<ApiError | null>(null)
  const [loading, setLoading] = useState(false)

  const load = useCallback(async () => {
    if (!path) return
    setLoading(true)
    setError(null)
    try {
      const d = await api<T>(path)
      cache.set(path, d)
      setData(d)
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(0, 'Xatolik yuz berdi'))
    } finally {
      setLoading(false)
    }
  }, [path])

  useEffect(() => {
    void load()
  }, [load])

  return { data, error, loading, reload: load }
}

/** 1 USD kursi (taxminiy so'm narxi uchun). Kiritilmagan bo'lsa null. */
export function useUsdRate(): string | null {
  return useApi<{ usd_rate?: string | null }>('/public/booking-rules').data?.usd_rate ?? null
}
