import { useCallback, useEffect, useState } from 'react'
import { ApiError, api } from './api'
import { initData, requestContact } from './telegram'

/**
 * Mini App kirishi (rejadagi 8.6): Telegram initData backendda tekshiriladi va mijoz tokeni beriladi.
 * Raqam hali bog'lanmagan bo'lsa — requestContact, bot kontaktni backendga yuboradi, keyin qayta urinamiz.
 * Tokenlar sessionStorage'da: Mini App yopilsa o'chadi, keyingi ochilishda initData bilan yana olinadi.
 */

type Tokens = { access_token: string; refresh_token: string }
type TelegramAuthOut = { status: 'ok' | 'contact_required'; tokens: Tokens | null }

const KEY = 'ht.tokens'

let tokens: Tokens | null = (() => {
  try {
    return JSON.parse(sessionStorage.getItem(KEY) ?? 'null') as Tokens | null
  } catch {
    return null
  }
})()

function save(t: Tokens | null) {
  tokens = t
  if (t) sessionStorage.setItem(KEY, JSON.stringify(t))
  else sessionStorage.removeItem(KEY)
}

/** initData bilan kirish. Telegram'dan tashqarida — 'no_telegram'. */
export async function login(): Promise<'ok' | 'contact_required' | 'no_telegram'> {
  const data = initData()
  if (!data) return 'no_telegram'
  const r = await api<TelegramAuthOut>('/auth/telegram', { method: 'POST', body: JSON.stringify({ init_data: data }) })
  if (r.status === 'ok' && r.tokens) {
    save(r.tokens)
    return 'ok'
  }
  save(null)
  return 'contact_required'
}

async function refresh(): Promise<boolean> {
  if (!tokens) return false
  try {
    save(await api<Tokens>('/auth/refresh', { method: 'POST', body: JSON.stringify({ refresh_token: tokens.refresh_token }) }))
    return true
  } catch {
    return false
  }
}

/** Mijoz tokeni bilan so'rov. 401 bo'lsa: refresh, bo'lmasa initData bilan qayta kirish — bir marta. */
export async function authApi<T>(path: string, init?: RequestInit): Promise<T> {
  const call = () => api<T>(path, { ...init, headers: { ...init?.headers, Authorization: `Bearer ${tokens?.access_token ?? ''}` } })
  try {
    return await call()
  } catch (e) {
    if (!(e instanceof ApiError) || e.status !== 401) throw e
    if (!(await refresh()) && (await login()) !== 'ok') throw e
    return call()
  }
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))

export type SessionState =
  | { kind: 'loading' }
  | { kind: 'no_telegram' }
  | { kind: 'contact' } // raqamni ulashish kerak
  | { kind: 'linking' } // raqam yuborildi, bot backendga bog'layapti
  | { kind: 'contact_unsupported' } // eski Telegram: requestContact yo'q
  | { kind: 'ready' }
  | { kind: 'error'; message: string }

/** Bron va "Mening safarim" sahifalari uchun: mijoz tokeni tayyor bo'lguncha holat. */
export function useSession() {
  const [state, setState] = useState<SessionState>({ kind: tokens ? 'ready' : 'loading' })

  const start = useCallback(async () => {
    if (tokens) return setState({ kind: 'ready' })
    setState({ kind: 'loading' })
    try {
      const r = await login()
      setState({ kind: r === 'ok' ? 'ready' : r === 'no_telegram' ? 'no_telegram' : 'contact' })
    } catch (e) {
      setState({ kind: 'error', message: e instanceof ApiError ? e.message : 'Xatolik yuz berdi' })
    }
  }, [])

  useEffect(() => {
    void start()
  }, [start])

  const shareContact = useCallback(async () => {
    const asked = requestContact()
    if (!asked) return setState({ kind: 'contact_unsupported' })
    if (!(await asked)) return // mijoz "Bekor qilish"ni bosdi — tugma qoladi
    setState({ kind: 'linking' })
    // Bot kontaktni qabul qilib backendga yozguncha bir necha soniya ketishi mumkin
    for (let i = 0; i < 12; i++) {
      await sleep(i < 4 ? 1000 : 2000)
      try {
        if ((await login()) === 'ok') return setState({ kind: 'ready' })
      } catch {
        /* tarmoq uzildi — keyingi urinish */
      }
    }
    setState({ kind: 'error', message: "Raqamingiz hali bog'lanmadi. Botda /start bosib, raqamingizni yuboring." })
  }, [])

  return { state, retry: start, shareContact }
}
