import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError } from './api'

/** GET so'rov: ma'lumot, xato, qayta yuklash. Qayta yuklashda eski ma'lumot ko'rinib turadi. */
export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const latest = useRef(path)
  latest.current = path

  /** Yangi ma'lumotni ham qaytaradi (masalan, ro'yxatda keyingi elementga o'tish uchun). */
  const reload = useCallback(async (): Promise<T | undefined> => {
    if (!path) return undefined
    setLoading(true)
    try {
      const result = await api<T>(path)
      if (latest.current === path) {
        setData(result)
        setError(null)
      }
      return result
    } catch (e) {
      if (latest.current === path) setError(e instanceof ApiError ? e.message : 'Kutilmagan xatolik')
    } finally {
      if (latest.current === path) setLoading(false)
    }
  }, [path])

  useEffect(() => {
    reload()
  }, [reload])

  return { data, error, loading, reload }
}

export function errText(e: unknown): string {
  return e instanceof ApiError ? e.message : 'Kutilmagan xatolik'
}
