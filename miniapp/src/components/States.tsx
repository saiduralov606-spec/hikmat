import type { ReactNode } from 'react'
import { CloudOff } from 'lucide-react'
import { Button } from './Button'

/** Yuklanmadi: sabab + "Qayta urinish". */
export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-center gap-3 rounded-card bg-surface px-5 py-8 text-center">
      <CloudOff size={28} strokeWidth={2} className="text-ink-muted" aria-hidden />
      <p className="m-0 text-[15px] font-semibold text-ink-2">{message}</p>
      {onRetry && (
        <Button variant="tonal" onClick={onRetry}>
          Qayta urinish
        </Button>
      )}
    </div>
  )
}

/** Bo'sh ro'yxat. */
export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-1.5 rounded-card bg-surface px-5 py-8 text-center">
      <p className="m-0 text-base font-extrabold">{title}</p>
      {children && <p className="m-0 text-[15px] text-ink-muted">{children}</p>}
    </div>
  )
}

/** Yuklanayotgan joy o'rnida xira blok. */
export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={`animate-pulse rounded-chip bg-line-soft ${className ?? ''}`} />
}
