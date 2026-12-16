import { CircleAlert } from 'lucide-react'
import type { ReactNode } from 'react'
import { cn } from '../lib/cn'

/**
 * Alert row (DESIGN.md 4, Safar.png): `warn-bg` + `warn-border`, ikonka, sarlavha + izoh, o'ngda ixtiyoriy tugma.
 * `danger` — bron bekor qilingan kabi jiddiy holat.
 */
type Props = { title: ReactNode; sub?: ReactNode; action?: ReactNode; tone?: 'warn' | 'danger' }

export function AlertRow({ title, sub, action, tone = 'warn' }: Props) {
  const danger = tone === 'danger'
  return (
    <section
      role="status"
      className={cn('flex items-center gap-3 rounded-card border px-[14px] py-3', danger ? 'border-danger/30 bg-danger-bg' : 'border-warn-border bg-warn-bg')}
    >
      <CircleAlert size={22} strokeWidth={2} aria-hidden className={cn('shrink-0', danger ? 'text-danger' : 'text-warn')} />
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className={cn('text-[15px] font-bold', danger ? 'text-danger' : 'text-warn-strong')}>{title}</span>
        {sub && <span className={cn('text-[13px]', danger ? 'text-danger' : 'text-warn')}>{sub}</span>}
      </div>
      {action}
    </section>
  )
}
