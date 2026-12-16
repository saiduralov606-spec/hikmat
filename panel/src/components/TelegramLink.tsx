import { useEffect, useState } from 'react'
import { api, ApiError, type Role } from '../lib/api'
import { useAuth } from '../lib/auth'
import { Dialog, ErrorText } from './ui'

// Rolga qarab qanday xabarlar keladi (backend: notification_service, daily_service)
const WHAT_COMES: Record<Role, string[]> = {
  director: [
    'Har kuni 08:30 da qisqa hisobot: kecha tushgan pul, yangi bronlar, qarzdorlik, guruhlar',
    'Agentlar kiritgan, tasdiq kutayotgan to\u2019lovlar',
    'Menejer ulanmagan bo\u2019lsa, uning ogohlantirishlari ham',
  ],
  manager: [
    'Yangi bronlar (Mini App, agent yoki ofisdan)',
    'Yo\u2019lovchining vizasi rad etilgani',
    'Ketish kuni \u00abChipta tayyor\u00bb bo\u2019lmagan bronlar ro\u2019yxati',
  ],
  cashier: ['Agentlar kiritgan, tasdiq kutayotgan to\u2019lovlar'],
  agent: [
    'Mijozingiz bron qilgani',
    'Siz kiritgan to\u2019lov tasdiqlangani yoki rad etilgani (sababi bilan)',
  ],
}

/** Yon menyu pastidagi "Telegram" bandi: ish xabarlarini bot orqali olish uchun ulash. */
export function TelegramLink() {
  const { me, refreshMe } = useAuth()
  const [open, setOpen] = useState(false)
  const [url, setUrl] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const linked = Boolean(me?.telegram_linked)

  // Havola ochilgach, xodim botda /start bosguncha holatni tekshirib turamiz
  useEffect(() => {
    if (!open || !url || linked) return
    const t = window.setInterval(() => void refreshMe(), 3000)
    return () => window.clearInterval(t)
  }, [open, url, linked, refreshMe])

  if (!me) return null

  async function getLink() {
    setBusy(true)
    setError(null)
    try {
      const r = await api<{ url: string }>('/auth/telegram-link', { method: 'POST' })
      setUrl(r.url)
      window.open(r.url, '_blank', 'noopener')
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Xatolik yuz berdi')
    } finally {
      setBusy(false)
    }
  }

  async function unlink() {
    setBusy(true)
    setError(null)
    try {
      await api('/auth/telegram-link', { method: 'DELETE' })
      await refreshMe()
      setUrl(null)
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Xatolik yuz berdi')
    } finally {
      setBusy(false)
    }
  }

  function close() {
    setOpen(false)
    setUrl(null)
    setError(null)
  }

  return (
    <>
      <button
        className={`tg-link ${linked ? 'is-linked' : ''}`}
        onClick={() => setOpen(true)}
        aria-label={linked ? 'Telegram ulangan — sozlash' : 'Telegram\u2019ni ulash'}
      >
        <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden>
          <path
            d="M21.5 4.5 2.9 11.7c-.9.4-.9 1.6.1 1.9l4.6 1.5 1.8 5.5c.3.8 1.3 1 1.9.4l2.6-2.5 4.8 3.5c.7.5 1.6.1 1.8-.7l3.2-15.2c.2-1-.8-1.8-1.7-1.4Z"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.6"
            strokeLinejoin="round"
          />
          <path d="m7.6 15 9.9-7.6" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
        </svg>
        <span>{linked ? 'Telegram ulangan' : 'Telegram\u2019ni ulash'}</span>
        {linked && <span className="tg-dot" aria-hidden />}
      </button>

      <Dialog open={open} title="Telegram xabarlari" onClose={close}>
        <div className="tg-dialog">
          {linked ? (
            <p className="tg-status">
              <span className="tg-dot" aria-hidden /> Telegram ulangan. Ish xabarlari bot orqali keladi.
            </p>
          ) : (
            <p>Akkauntingizni Hikmat Travel botiga ulang — muhim voqealar Telegram&apos;ga keladi:</p>
          )}
          <ul className="tg-list">
            {WHAT_COMES[me.role].map((t) => (
              <li key={t}>{t}</li>
            ))}
          </ul>
          {!linked && url && (
            <p className="muted small">
              Telegram ochildi. U yerda <b>Start</b> tugmasini bosing — bu oyna o&apos;zi yangilanadi.
              Ochilmagan bo&apos;lsa,{' '}
              <a href={url} target="_blank" rel="noopener noreferrer">
                shu havolani bosing
              </a>
              . Havola 10 daqiqa amal qiladi.
            </p>
          )}
          <ErrorText error={error} />
          <div className="actions">
            {linked ? (
              <button className="btn btn-danger-ghost" onClick={unlink} disabled={busy}>
                Uzish
              </button>
            ) : (
              <button className="btn btn-primary" onClick={getLink} disabled={busy}>
                {url ? 'Qayta ochish' : 'Telegram\u2019da ochish'}
              </button>
            )}
          </div>
        </div>
      </Dialog>
    </>
  )
}
