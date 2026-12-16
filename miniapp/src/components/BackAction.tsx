import { ChevronLeft } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { cn } from '../lib/cn'
import { backButton, haptic } from '../lib/telegram'

/** Orqaga: tarix bo'lsa bir qadam, bo'lmasa (havola orqali to'g'ridan-to'g'ri ochilgan) — `fallback`. */
function useGoBack(fallback: string) {
  const navigate = useNavigate()
  return () => {
    const idx = (window.history.state as { idx?: number } | null)?.idx ?? 0
    if (idx > 0) navigate(-1)
    else navigate(fallback, { replace: true })
  }
}

/**
 * Orqaga tugmasi (DESIGN.md 7-bo'lim): Telegram ichida sarlavhadagi `WebApp.BackButton`,
 * brauzerda — 44px oq doira (Paket.png, Bron.png). `floating` — rasm ustida soya bilan.
 */
export function BackAction({ fallback = '/', floating, className }: { fallback?: string; floating?: boolean; className?: string }) {
  const tg = backButton()
  const goBack = useGoBack(fallback)
  const handler = useRef(goBack)
  handler.current = goBack

  useEffect(() => {
    if (!tg) return
    const run = () => {
      haptic('light')
      handler.current()
    }
    tg.onClick(run)
    tg.show()
    return () => {
      tg.offClick(run)
      tg.hide()
    }
  }, [tg])

  if (tg) return null
  return (
    <button
      type="button"
      aria-label="Orqaga"
      onClick={() => {
        haptic('light')
        goBack()
      }}
      className={cn(
        'inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-surface text-ink',
        floating ? 'shadow-[0_2px_8px_rgba(30,36,22,0.15)]' : 'border border-line',
        className,
      )}
    >
      <ChevronLeft size={20} strokeWidth={2.4} aria-hidden />
    </button>
  )
}
