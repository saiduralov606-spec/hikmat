import { useUsdRate } from '../lib/api'
import { cn } from '../lib/cn'
import { approxUzs } from '../lib/format'

/** Dollar narx ostida so'mdagi taxminiy qiymat: "≈ 15,8 mln so'm". Kurs kiritilmagan bo'lsa — hech narsa. */
export function UzsHint({ amount, currency, className }: { amount: number | string | null | undefined; currency: string; className?: string }) {
  const text = approxUzs(amount, currency, useUsdRate())
  if (!text) return null
  return <span className={cn('text-[15px] font-semibold text-ink-muted', className)}>{text}</span>
}
