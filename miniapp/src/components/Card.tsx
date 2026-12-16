import type { HTMLAttributes } from 'react'
import { cn } from '../lib/cn'

/**
 * Karta (DESIGN.md, 4-bo'lim):
 * - default: oq fon, radius 16px — oddiy bo'limlar (To'lov, Safar holati)
 * - raised: oq fon, radius 20px, soya — katalogdagi paket kartasi
 * - hero: yashil fon, oq matn — asosiy karta (safar, tushum); ichida <HeroTile>
 * - tint: yashil-och fon — ikkinchi darajali KPI (Komissiya), bron xulosasi
 */
type Variant = 'default' | 'raised' | 'hero' | 'tint'
type Padding = 'none' | 'sm' | 'md'

const VARIANT: Record<Variant, string> = {
  default: 'bg-surface text-ink rounded-card',
  raised: 'bg-surface text-ink rounded-card-lg shadow-card overflow-hidden',
  hero: 'bg-primary text-white rounded-card-lg',
  tint: 'bg-primary-tint text-primary-dark rounded-card',
}

const PADDING: Record<Padding, string> = {
  none: '',
  sm: 'p-[14px]',
  md: 'p-4',
}

type Props = HTMLAttributes<HTMLElement> & {
  variant?: Variant
  padding?: Padding
  as?: 'section' | 'article' | 'div'
}

export function Card({ variant = 'default', padding = 'md', as: Tag = 'section', className, ...rest }: Props) {
  return <Tag className={cn(VARIANT[variant], PADDING[padding], className)} {...rest} />
}

/** Hero karta ichidagi yarim shaffof mini-karta (Naqd / Karta / O'tkazma). */
export function HeroTile({ className, ...rest }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn('rounded-input bg-white/[0.12] px-3 py-2.5', className)} {...rest} />
}

/** Karta sarlavhasi: 16px / 800 */
export function CardTitle({ className, ...rest }: HTMLAttributes<HTMLHeadingElement>) {
  return <h2 className={cn('m-0 text-base font-extrabold', className)} {...rest} />
}
