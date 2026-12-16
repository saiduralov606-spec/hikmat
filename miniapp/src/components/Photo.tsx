import { useState } from 'react'
import { cn } from '../lib/cn'

/** Paket rasmi: panelda yuklangan rasm nomi yoki (eski ma'lumotda) to'liq https havola. */
export function photoUrl(name: string): string {
  return /^https?:\/\//.test(name) ? name : `/api/public/photos/${encodeURIComponent(name)}`
}

/**
 * Paket rasmi (DESIGN.md 4: Picture slot): `object-fit: cover`.
 * Rasm yo'q yoki yuklanmasa — iliq fon ustida xira logotip (dizayndagi bo'sh slot o'rniga).
 * `tone` — ketma-ket kartalar bir xil ko'rinmasligi uchun (Main.png: qum / yashil-och).
 */
type Props = {
  src?: string
  alt: string
  tone?: 'sand' | 'green'
  className?: string
}

export function Photo({ src, alt, tone = 'sand', className }: Props) {
  const [failed, setFailed] = useState(false)
  if (src && !failed) {
    return <img src={photoUrl(src)} alt={alt} loading="lazy" onError={() => setFailed(true)} className={cn('block w-full object-cover', className)} />
  }
  return (
    <div role="img" aria-label={alt} className={cn('flex w-full items-center justify-center', tone === 'sand' ? 'bg-line-soft' : 'bg-primary-tint', className)}>
      <img src="/logo.png" alt="" aria-hidden className="h-14 w-14 rounded-full opacity-40 mix-blend-multiply" />
    </div>
  )
}
