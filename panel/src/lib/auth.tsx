import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, setUnauthorizedHandler, tokens, type Role } from './api'

export type Me = { id: number; full_name: string; phone: string; role: Role; telegram_linked: boolean }

type AuthState = {
  me: Me | null
  loading: boolean
  login: (phone: string, password: string) => Promise<void>
  logout: () => void
  /** /auth/me ni qayta o'qiydi (masalan, Telegram ulangach) */
  refreshMe: () => Promise<void>
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null)
  const [loading, setLoading] = useState(Boolean(tokens.access))

  const logout = useCallback(() => {
    tokens.clear()
    setMe(null)
  }, [])

  useEffect(() => {
    setUnauthorizedHandler(logout)
    if (!tokens.access) return
    api<Me>('/auth/me')
      .then(setMe)
      .catch(() => logout())
      .finally(() => setLoading(false))
  }, [logout])

  const login = useCallback(async (phone: string, password: string) => {
    const t = await api<{ access_token: string; refresh_token: string }>(
      '/auth/login',
      { method: 'POST', body: JSON.stringify({ phone, password }) },
      false,
    )
    tokens.set(t.access_token, t.refresh_token)
    setMe(await api<Me>('/auth/me'))
  }, [])

  const refreshMe = useCallback(async () => {
    try {
      setMe(await api<Me>('/auth/me'))
    } catch {
      // tarmoq xatosi — eski holat qoladi
    }
  }, [])

  return (
    <AuthContext.Provider value={{ me, loading, login, logout, refreshMe }}>{children}</AuthContext.Provider>
  )
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth AuthProvider ichida ishlatilishi kerak')
  return ctx
}

export const ROLE_LABEL: Record<Role, string> = {
  director: 'Direktor',
  manager: 'Menejer',
  cashier: 'Kassir',
  agent: 'Agent',
}
