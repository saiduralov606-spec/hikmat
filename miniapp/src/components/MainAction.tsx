import { useEffect, useRef } from 'react'
import { haptic, mainButton, mainButtonParams } from '../lib/telegram'
import { tr, useScript } from '../lib/translit'
import { Button } from './Button'

/**
 * Ekran pastidagi asosiy tugma ("Bron qilish", "Tasdiqlash"), DESIGN.md 7-bo'lim:
 * Telegram ichida — `WebApp.MainButton` (o'zi hech narsa chizmaydi),
 * brauzerda — oq panel ichida 52px tugma (padding 12/16/16, tepada `line` chegara).
 */
type Props = {
  text: string
  onClick: () => void
  disabled?: boolean
  loading?: boolean
}

export function MainAction({ text, onClick, disabled, loading }: Props) {
  const tg = mainButton()
  const scriptMode = useScript() // MainButton DOM'dan tashqarida — matnni o'zimiz o'giramiz
  const handler = useRef(onClick)
  handler.current = onClick

  useEffect(() => {
    if (!tg) return
    const run = () => {
      haptic('light')
      handler.current()
    }
    tg.onClick(run)
    return () => {
      tg.offClick(run)
      tg.hideProgress()
      tg.hide()
    }
  }, [tg])

  useEffect(() => {
    if (!tg) return
    tg.setParams(mainButtonParams(tr(text), !disabled && !loading))
    if (loading) tg.showProgress(false)
    else tg.hideProgress()
  }, [tg, text, disabled, loading, scriptMode])

  if (tg) return null
  return (
    <>
      <div aria-hidden className="h-[81px] pb-safe" />
      <div className="fixed inset-x-0 bottom-0 z-20 border-t border-line bg-surface pb-safe">
        <div className="mx-auto max-w-[480px] px-4 pb-4 pt-3">
          <Button size="lg" block disabled={disabled} loading={loading} onClick={onClick}>
            {text}
          </Button>
        </div>
      </div>
    </>
  )
}
