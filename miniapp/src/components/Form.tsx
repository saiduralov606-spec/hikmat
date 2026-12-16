import { Minus, Plus } from 'lucide-react'
import type { InputHTMLAttributes, ReactNode, TextareaHTMLAttributes } from 'react'
import { useId } from 'react'
import { cn } from '../lib/cn'
import { haptic } from '../lib/telegram'

/** Input (DESIGN.md 4): 48px, radius 12px, `line` chegara, fokusda `primary`; label tepada 13px / 700 `ink-2`. */
const CONTROL =
  'w-full rounded-input border border-line bg-surface px-[14px] text-[15px] font-medium text-ink outline-none transition placeholder:text-ink-muted/70 focus:border-primary disabled:bg-surface-muted disabled:text-ink-2'

type FieldProps = { label: ReactNode; hint?: ReactNode; children: (id: string) => ReactNode }

export function Field({ label, hint, children }: FieldProps) {
  const id = useId()
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-[14px] font-bold text-ink-2">
        {label}
      </label>
      {children(id)}
      {hint && <span className="text-[13px] text-ink-muted">{hint}</span>}
    </div>
  )
}

export function Input({ className, ...rest }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cn(CONTROL, 'h-12', className)} {...rest} />
}

export function Textarea({ className, ...rest }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea className={cn(CONTROL, 'h-[72px] resize-none py-3', className)} {...rest} />
}

/** Stepper (DESIGN.md 4): − (`bg` fon, chegarali) · son · + (`primary`), har biri 44×44. */
export function Stepper({ value, min, max, onChange, label }: { value: number; min: number; max: number; onChange: (v: number) => void; label: string }) {
  const btn = 'inline-flex h-11 w-11 items-center justify-center rounded-input transition disabled:cursor-not-allowed disabled:opacity-40'
  const set = (v: number) => {
    haptic('light')
    onChange(Math.min(max, Math.max(min, v)))
  }
  return (
    <div className="flex items-center gap-1" role="group" aria-label={label}>
      <button type="button" aria-label="Kamaytirish" disabled={value <= min} onClick={() => set(value - 1)} className={cn(btn, 'border border-line bg-bg text-ink')}>
        <Minus size={20} strokeWidth={2.4} aria-hidden />
      </button>
      <output aria-live="polite" className="min-w-8 text-center text-lg font-extrabold">
        {value}
      </output>
      <button type="button" aria-label="Ko'paytirish" disabled={value >= max} onClick={() => set(value + 1)} className={cn(btn, 'bg-primary text-white')}>
        <Plus size={20} strokeWidth={2.4} aria-hidden />
      </button>
    </div>
  )
}

/**
 * Radio-karta (DESIGN.md 4): tanlanganda 2px `primary` chegara, o'ngda 20px doira
 * (tanlangan: 6px `primary` chegara); bosib bo'lmaydigani — kulrang fon.
 * Ota element `role="radiogroup"` bo'lishi kerak.
 */
type RadioCardProps = {
  checked: boolean
  disabled?: boolean
  onPick: () => void
  title: ReactNode
  sub?: ReactNode
  aside?: ReactNode
}

export function RadioCard({ checked, disabled, onPick, title, sub, aside }: RadioCardProps) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={checked}
      disabled={disabled}
      onClick={() => {
        haptic('light')
        onPick()
      }}
      className={cn(
        'flex min-h-[60px] w-full items-center justify-between gap-3 rounded-btn text-left transition',
        // 2px chegarada ichki joy 1px kamayadi — tanlanganda matn siljimaydi
        checked ? 'border-2 border-primary px-[15px] py-[9px]' : 'border border-line px-4 py-2.5',
        disabled ? 'cursor-not-allowed bg-neutral-bg' : 'bg-surface',
      )}
    >
      <span className="flex min-w-0 flex-col gap-0.5">
        <span className={cn('text-[15px] font-bold', disabled ? 'text-ink-muted' : 'text-ink')}>{title}</span>
        {sub && <span className="text-[14px] text-ink-muted">{sub}</span>}
      </span>
      <span className="flex shrink-0 items-center gap-3">
        {aside}
        <span aria-hidden className={cn('h-5 w-5 rounded-full bg-surface', checked ? 'border-[6px] border-primary' : 'border-2 border-ink-muted/40')} />
      </span>
    </button>
  )
}
