import { cn } from '../lib/cn'
import { haptic } from '../lib/telegram'
import { applyScript, useScript, type Script } from '../lib/translit'

const OPTIONS: { value: Script; label: string; short: string }[] = [
  { value: 'lat', label: 'Lotin', short: 'Lot' },
  { value: 'cyr', label: 'Кирилл', short: 'Кир' },
]

/**
 * Lotin / Kirill almashtirgich. Yorliqlar o'zgarmaydi (data-latin), har biri o'z yozuvida.
 * `compact` — katalog sarlavhasidagi kichik ko'rinish.
 */
export function ScriptToggle({ compact, className }: { compact?: boolean; className?: string }) {
  const current = useScript()
  if (compact) {
    // Sarlavha yonida joy kam: bitta kichik tugma, bosilganda boshqa yozuvga o'tadi
    const target = OPTIONS.find((o) => o.value !== current)!
    return (
      <button
        data-latin
        type="button"
        onClick={() => {
          haptic('light')
          applyScript(target.value)
        }}
        aria-label={target.value === 'cyr' ? "Kirill yozuviga o'tish" : "Lotin yozuviga o'tish"}
        className={cn('inline-flex h-9 shrink-0 items-center rounded-full border border-line bg-surface px-3 text-[14px] font-extrabold text-primary-dark shadow-card', className)}
      >
        {target.short}
      </button>
    )
  }
  return (
    <div
      data-latin
      role="radiogroup"
      aria-label="Yozuv: lotin yoki kirill"
      className={cn('inline-flex shrink-0 rounded-full bg-line-soft p-1', !compact && 'w-full', className)}
    >
      {OPTIONS.map((o) => {
        const active = o.value === current
        return (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => {
              if (active) return
              haptic('light')
              applyScript(o.value)
            }}
            className={cn(
              'rounded-full font-extrabold transition',
              compact ? 'h-9 px-3 text-[14px]' : 'h-11 flex-1 text-[15px]',
              active ? 'bg-surface text-primary-dark shadow-card' : 'text-ink-muted',
            )}
          >
            {compact ? o.short : o.label}
          </button>
        )
      })}
    </div>
  )
}
