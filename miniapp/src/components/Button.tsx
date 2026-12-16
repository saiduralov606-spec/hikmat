import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { cn } from '../lib/cn'
import { haptic } from '../lib/telegram'

/**
 * Tugma (DESIGN.md, 4-bo'lim):
 * - primary: asosiy harakat, sahifada bittadan
 * - accent: qum rangli urg'u (Nusxa olish, To'lov qabul qilish)
 * - tonal: ikkinchi darajali (Batafsil, + To'lov kiritish)
 * - outline, danger-outline (Rad etish)
 * O'lcham: md — 44px (karta ichida), lg — 52px (ekran pastidagi asosiy tugma).
 */
export type ButtonVariant = 'primary' | 'accent' | 'tonal' | 'outline' | 'danger-outline'
type Size = 'md' | 'lg'

const VARIANT: Record<ButtonVariant, string> = {
  primary: 'bg-primary text-white active:bg-primary-dark',
  accent: 'bg-sand text-sand-on active:brightness-95',
  tonal: 'bg-primary-tint text-primary-dark active:brightness-95',
  outline: 'bg-surface text-primary border border-primary active:bg-primary-tint',
  'danger-outline': 'bg-surface text-danger border border-line active:bg-danger-bg',
}

const SIZE: Record<Size, string> = {
  md: 'h-11 px-[18px] rounded-btn text-[15px] font-bold gap-1.5',
  lg: 'h-[52px] px-5 rounded-btn text-base font-extrabold gap-2',
}

/** Tugma ko'rinishidagi havola uchun ham (<Link className={buttonClass('tonal')}>). */
export function buttonClass(variant: ButtonVariant = 'primary', size: Size = 'md', block?: boolean): string {
  return cn(
    'inline-flex select-none items-center justify-center whitespace-nowrap transition',
    'disabled:cursor-not-allowed disabled:opacity-50',
    VARIANT[variant],
    SIZE[size],
    block && 'w-full',
  )
}

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant
  size?: Size
  block?: boolean
  loading?: boolean
  icon?: ReactNode
  iconRight?: ReactNode
}

export function Button({
  variant = 'primary',
  size = 'md',
  block,
  loading,
  icon,
  iconRight,
  className,
  children,
  disabled,
  onClick,
  type = 'button',
  ...rest
}: Props) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      onClick={(e) => {
        haptic('light')
        onClick?.(e)
      }}
      className={cn(buttonClass(variant, size, block), className)}
      {...rest}
    >
      {loading ? <Spinner /> : icon && <span className="inline-flex shrink-0">{icon}</span>}
      <span className="min-w-0 truncate">{children}</span>
      {!loading && iconRight && <span className="inline-flex shrink-0">{iconRight}</span>}
    </button>
  )
}

function Spinner() {
  return (
    <span
      aria-hidden
      className="h-4 w-4 shrink-0 animate-spin rounded-full border-2 border-current border-r-transparent"
    />
  )
}
