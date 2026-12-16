import { useState, type FormEvent } from 'react'
import { ApiError } from '../lib/api'
import { useAuth } from '../lib/auth'
import { ThemeToggle } from '../components/ThemeToggle'

export function LoginPage() {
  const { login } = useAuth()
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    setBusy(true)
    try {
      await login(phone, password)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Kutilmagan xatolik')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="login">
      <ThemeToggle className="login-theme" />
      <form className="login-card" onSubmit={submit}>
        <div className="brand brand-lg">
          <span className="brand-mark" aria-hidden>
            <img src="/logo-mark.svg" alt="" />
          </span>
          <span>Hikmat Travel</span>
        </div>
        <h1>Panelga kirish</h1>

        <label className="field">
          <span>Telefon raqam</span>
          <input
            type="tel"
            inputMode="tel"
            autoComplete="username"
            placeholder="90 123 45 67"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            required
          />
        </label>
        <label className="field">
          <span>Parol</span>
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>

        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        <button className="btn btn-primary" type="submit" disabled={busy}>
          {busy ? 'Tekshirilmoqda…' : 'Kirish'}
        </button>
      </form>
    </main>
  )
}
