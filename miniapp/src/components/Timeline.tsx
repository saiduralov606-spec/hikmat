import { Check } from 'lucide-react'
import type { ReactNode } from 'react'
import { cn } from '../lib/cn'

/**
 * Timeline (DESIGN.md 4, Safar.png): 22px doiralar — bajarilgan `primary` + oq ✓,
 * joriy `sand` halqa, keyingilar kulrang halqa; orasida 2px chiziq.
 */
export type Step = { label: string; sub?: ReactNode; state: 'done' | 'current' | 'todo' }

export function Timeline({ steps }: { steps: Step[] }) {
  return (
    <ol className="m-0 flex list-none flex-col p-0">
      {steps.map((s, i) => {
        const last = i === steps.length - 1
        return (
          <li key={s.label} className={cn('flex gap-3', last ? 'min-h-6' : s.sub ? 'min-h-12' : 'min-h-9')} aria-current={s.state === 'current' ? 'step' : undefined}>
            <div className="flex w-[22px] shrink-0 flex-col items-center">
              {s.state === 'done' ? (
                <span className="flex h-[22px] w-[22px] items-center justify-center rounded-full bg-primary text-white">
                  <Check size={12} strokeWidth={3.5} aria-hidden />
                </span>
              ) : (
                <span className={cn('h-[22px] w-[22px] rounded-full bg-surface', s.state === 'current' ? 'border-[6px] border-sand' : 'border-2 border-line')} />
              )}
              {!last && <span aria-hidden className={cn('w-0.5 flex-1', s.state === 'done' ? 'bg-primary' : 'bg-line')} />}
            </div>
            <div className={cn('flex min-w-0 flex-col gap-0.5 pt-px', !last && 'pb-2')}>
              <span className={cn('text-[15px]', s.state === 'current' ? 'font-extrabold' : s.state === 'done' ? 'font-semibold' : 'text-ink-muted')}>
                {s.label}
                <span className="sr-only">{s.state === 'done' ? ' — bajarildi' : s.state === 'current' ? ' — hozirgi bosqich' : ''}</span>
              </span>
              {s.sub && <span className="text-[13px] text-ink-muted">{s.sub}</span>}
            </div>
          </li>
        )
      })}
    </ol>
  )
}
