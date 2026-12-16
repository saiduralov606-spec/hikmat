import { backButton } from '../lib/telegram'
import { cn } from '../lib/cn'
import { BackAction } from './BackAction'

/**
 * Ichki sahifa sarlavhasi (Bron.png): orqaga tugmasi + sarlavha.
 * Brauzerda sahifadagi doira tugma 16px chetdan turadi. Telegram ichida u Telegram'ning
 * o'z BackButton'i bilan almashadi, shunda sarlavha kontent bilan bir chiziqda (20px) bo'lishi kerak.
 */
export function ScreenHeader({ title, fallback }: { title: string; fallback: string }) {
  const native = backButton() !== null
  return (
    <header className={cn('flex min-h-[68px] items-center gap-3 pb-2.5 pt-[14px]', native ? 'px-screen' : 'px-4')}>
      <BackAction fallback={fallback} />
      <h1 className="m-0 text-xl font-extrabold">{title}</h1>
    </header>
  )
}
