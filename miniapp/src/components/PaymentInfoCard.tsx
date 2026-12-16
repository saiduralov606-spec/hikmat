import { Check, Copy, CreditCard } from 'lucide-react'
import { useState } from 'react'
import { useApi } from '../lib/api'
import { cn } from '../lib/cn'
import { haptic, notify } from '../lib/telegram'
import type { PaymentInfo } from '../lib/types'

async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    // Eski WebView: vaqtinchalik textarea orqali
    const ta = document.createElement('textarea')
    ta.value = text
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    const ok = document.execCommand('copy')
    ta.remove()
    return ok
  }
}

/**
 * To'lov rekvizitlari (panel → Sozlamalar → To'lov): karta raqami nusxalash tugmasi bilan,
 * bank rekvizitlari va izoh. Hech narsa kiritilmagan bo'lsa — ko'rinmaydi.
 */
export function PaymentInfoCard({ amountText, className }: { amountText?: string; className?: string }) {
  const { data } = useApi<PaymentInfo | null>('/public/payment-info')
  const [copied, setCopied] = useState(false)
  if (!data) return null

  const copy = async () => {
    if (!data.card_number) return
    haptic('light')
    if (await copyText(data.card_number.replace(/\s/g, ''))) {
      notify('success')
      setCopied(true)
      window.setTimeout(() => setCopied(false), 2000)
    }
  }

  return (
    <section className={cn('flex flex-col gap-3 rounded-card-lg bg-surface p-4', className)} aria-labelledby="payinfo-title">
      <div className="flex items-center gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-input bg-primary-tint text-primary">
          <CreditCard size={20} strokeWidth={2} aria-hidden />
        </span>
        <div className="flex min-w-0 flex-col">
          <h2 id="payinfo-title" className="m-0 text-base font-extrabold">
            To'lov rekvizitlari
          </h2>
          {amountText && <span className="text-[15px] text-ink-muted">To'lanadigan summa: {amountText}</span>}
        </div>
      </div>

      {data.card_number && (
        <div className="flex flex-col gap-2.5 rounded-input bg-surface-muted px-4 py-3">
          <span data-latin className="whitespace-nowrap text-[20px] font-extrabold tracking-[0.5px] tabular-nums">
            {data.card_number}
          </span>
          <div className="flex items-center justify-between gap-3">
            <span data-latin className="min-w-0 text-[14px] font-semibold uppercase text-ink-muted">
              {data.card_holder}
            </span>
            <button
              type="button"
              onClick={copy}
              className={cn(
                'inline-flex h-11 shrink-0 items-center gap-1.5 rounded-btn px-3.5 text-[14px] font-extrabold transition',
                copied ? 'bg-primary text-white' : 'bg-primary-tint text-primary-dark',
              )}
            >
              {copied ? <Check size={17} strokeWidth={2.6} aria-hidden /> : <Copy size={17} strokeWidth={2.2} aria-hidden />}
              {copied ? 'Nusxalandi' : 'Nusxalash'}
            </button>
          </div>
        </div>
      )}

      {data.bank_details && <p className="m-0 whitespace-pre-line text-[15px] leading-[1.5] text-ink-2">{data.bank_details}</p>}
      {data.note && <p className="m-0 whitespace-pre-line text-[15px] leading-[1.5] text-ink-muted">{data.note}</p>}
    </section>
  )
}
