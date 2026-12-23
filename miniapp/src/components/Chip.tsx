import type { ButtonHTMLAttributes, HTMLAttributes } from 'react'
import { cn } from '../lib/cn'
import { haptic } from '../lib/telegram'

/**
 * Holat chipi (DESIGN.md, 4 va 5-bo'limlar): radius 8px, 4px 8px, 12px / 700.
 * Rang hech qachon yolg'iz ma'no tashimaydi — chip ichida doim matn bor.
 */
export type ChipTone = 'neutral' | 'muted' | 'warn' | 'success' | 'info' | 'solid' | 'danger' | 'white'

const TONE: Record<ChipTone, string> = {
  neutral: 'bg-neutral-bg text-ink-2',
  muted: 'bg-neutral-bg text-ink-muted',
  warn: 'bg-warn-bg text-warn',
  success: 'bg-primary-tint text-primary-dark',
  info: 'bg-info-bg text-info',
  solid: 'bg-primary text-white',
  danger: 'bg-danger-bg text-danger',
  white: 'bg-surface text-primary', // rasm ustidagi "12 ta joy qoldi"
}

type Props = HTMLAttributes<HTMLSpanElement> & { tone?: ChipTone }

export function Chip({ tone = 'neutral', className, ...rest }: Props) {
  return (
    <span
      className={cn('inline-flex items-center whitespace-nowrap rounded-chip px-2 py-1 text-[13px] font-bold', TONE[tone], className)}
      {...rest}
    />
  )
}

/* ---------- Holatlar → chip (backend qiymatlari, DESIGN.md 5-bo'lim) ---------- */

const BOOKING: Record<string, [string, ChipTone]> = {
  new: ['Yangi', 'neutral'],
  confirmed: ['Tasdiqlandi', 'neutral'],
  documents: ['Hujjatlar', 'warn'],
  visa_processing: ['Viza jarayonida', 'success'],
  visa_ready: ['Viza tayyor', 'info'],
  ticket_ready: ['Chipta tayyor', 'info'],
  traveling: ['Safarda', 'solid'],
  completed: ['Yakunlandi', 'muted'],
  cancelled: ['Bekor qilindi', 'danger'],
}

const PAYMENT: Record<string, [string, ChipTone]> = {
  pending: ['Kassir tasdiqlashi kutilmoqda', 'warn'],
  confirmed: ['Tasdiqlandi', 'success'],
  rejected: ['Rad etildi', 'danger'],
}

const COMMISSION: Record<string, [string, ChipTone]> = {
  calculated: ['Hisoblandi', 'warn'],
  approved: ['Tasdiqlandi', 'info'],
  paid: ["To'landi", 'success'],
  cancelled: ['Bekor', 'danger'],
}

const DOCUMENT: Record<string, [string, ChipTone]> = {
  pending: ['Tekshirilmoqda', 'warn'],
  accepted: ['Qabul qilindi', 'success'],
  rejected: ['Rad etildi', 'danger'],
}

function statusChip(map: Record<string, [string, ChipTone]>) {
  return function StatusChip({ status, className }: { status: string; className?: string }) {
    const [label, tone] = map[status] ?? [status, 'neutral']
    return <Chip tone={tone} className={className}>{label}</Chip>
  }
}

export const BookingStatusChip = statusChip(BOOKING)
export const PaymentStatusChip = statusChip(PAYMENT)
export const CommissionStatusChip = statusChip(COMMISSION)
export const DocumentStatusChip = statusChip(DOCUMENT)

/** To'lov muddati: 3 kundan kam — danger, 14 kundan kam — warn, boshqa — neutral (DESIGN.md 5). */
export function dueTone(daysLeft: number): ChipTone {
  if (daysLeft < 3) return 'danger'
  if (daysLeft < 14) return 'warn'
  return 'neutral'
}

/* ---------- Filtr chipi (katalogdagi oylar) ---------- */

type FilterProps = ButtonHTMLAttributes<HTMLButtonElement> & { active?: boolean }

/** 36px balandlik, radius 18px; aktiv — yashil fon + oq matn, oddiy — oq + chegara. */
export function FilterChip({ active, className, onClick, type = 'button', ...rest }: FilterProps) {
  return (
    <button
      type={type}
      aria-pressed={active}
      onClick={(e) => {
        haptic('light')
        onClick?.(e)
      }}
      className={cn(
        // relative: ichidagi sr-only (absolute) yozuv sahifani yonga kengaytirmasin
        'relative h-9 shrink-0 rounded-[18px] px-4 text-[15px] font-semibold transition',
        active ? 'border border-primary bg-primary text-white' : 'border border-line bg-surface text-ink',
        className,
      )}
      {...rest}
    />
  )
}
