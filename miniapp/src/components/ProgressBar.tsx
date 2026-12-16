import { cn } from '../lib/cn'

/**
 * Progress (DESIGN.md, 4-bo'lim): orqa `line-soft`, to'ldirish `primary`.
 * `warnAt` berilsa (masalan guruh to'lishi uchun 0.85), shu ulushdan keyin `sand` rangga o'tadi.
 * Ekran o'quvchilar uchun `label` majburiy: "To'langan: 46%" kabi o'qiladi.
 */
type Size = 'sm' | 'md' | 'lg'

const HEIGHT: Record<Size, string> = { sm: 'h-1.5', md: 'h-2', lg: 'h-2.5' }

type Props = {
  value: number
  max?: number
  label: string
  size?: Size
  warnAt?: number
  className?: string
}

export function ProgressBar({ value, max = 1, label, size = 'md', warnAt, className }: Props) {
  const ratio = max > 0 ? Math.min(1, Math.max(0, value / max)) : 0
  const pct = Math.round(ratio * 100)
  const warn = warnAt !== undefined && ratio >= warnAt
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={pct}
      className={cn('w-full overflow-hidden rounded-full bg-line-soft', HEIGHT[size], className)}
    >
      <div
        className={cn('h-full rounded-full transition-[width] duration-500', warn ? 'bg-sand' : 'bg-primary')}
        style={{ width: `${pct}%` }}
      />
    </div>
  )
}
