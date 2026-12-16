import { Heart, MapPin, MessageCircle, Phone, PhoneCall } from 'lucide-react'
import type { ReactNode } from 'react'
import { useApi } from '../lib/api'
import { cn } from '../lib/cn'
import { haptic, openExternal, openTelegram } from '../lib/telegram'
import type { Contacts } from '../lib/types'
import { Skeleton } from './States'

/**
 * "Biz bilan bog'laning" — katalog oxirida (va Yordam sahifasida).
 * Ma'lumot panel → Sozlamalar → Aloqa dan keladi (GET /public/contacts).
 */
export function ContactBlock({ className }: { className?: string }) {
  const { data, error } = useApi<Contacts>('/public/contacts')
  if (error && !data) return null
  if (!data) return <Skeleton className={cn('h-72 w-full rounded-card-lg', className)} />

  const phones = data.phones ?? (data.phone ? [data.phone] : [])
  const bot = data.bot_username

  const socials: { key: string; tile: ReactNode; label: string; sub: string; open: () => void }[] = []
  if (data.instagram)
    socials.push({
      key: 'ig',
      tile: (
        <Tile className="bg-gradient-to-tr from-ig-from via-ig-via to-ig-to shadow-[0_8px_18px_-8px_rgba(221,42,123,0.8)]">
          <InstagramGlyph />
        </Tile>
      ),
      label: 'Instagram',
      sub: `@${data.instagram}`,
      open: () => openExternal(`https://instagram.com/${data.instagram}`),
    })
  if (data.telegram_channel)
    socials.push({
      key: 'tg',
      tile: (
        <Tile className="bg-gradient-to-b from-tg-light to-tg shadow-[0_8px_18px_-8px_rgba(34,158,217,0.9)]">
          <TelegramGlyph />
        </Tile>
      ),
      label: 'Telegram',
      sub: 'Kanal',
      open: () => openTelegram(`https://t.me/${data.telegram_channel}`),
    })
  if (bot)
    socials.push({
      key: 'bot',
      tile: (
        <Tile className="bg-gradient-to-br from-sand to-sand-dark shadow-[0_8px_18px_-8px_rgba(169,119,63,0.9)]">
          <MessageCircle size={22} strokeWidth={2.2} className="fill-white/20" aria-hidden />
        </Tile>
      ),
      label: 'Bot',
      sub: 'Savol yozish',
      open: () => openTelegram(`https://t.me/${bot}`),
    })

  return (
    <section className={cn('flex flex-col gap-3', className)} aria-labelledby="contact-title">
      <div className="flex flex-col items-center gap-1 pb-1 text-center">
        <span className="flex items-center gap-2 text-[12px] font-extrabold uppercase tracking-[3px] text-sand-dark">
          <span aria-hidden className="h-px w-6 bg-sand" />
          Aloqa
          <span aria-hidden className="h-px w-6 bg-sand" />
        </span>
        <h2 id="contact-title" className="m-0 text-[22px] font-extrabold tracking-[-0.3px]">
          Biz bilan bog'laning
        </h2>
        <p className="m-0 text-[14px] text-ink-muted">Savolingiz bo'lsa — qo'ng'iroq qiling yoki yozing</p>
      </div>

      {/* Telefonlar: har biri alohida karta, o'ngda katta qo'ng'iroq tugmasi */}
      {phones.map((p, i) => (
        <a
          key={p}
          href={`tel:${p.replace(/[^\d+]/g, '')}`}
          aria-label={`Qo'ng'iroq qilish: ${p}`}
          onClick={() => haptic('light')}
          className="flex items-center gap-3.5 rounded-card-lg bg-surface p-3.5 shadow-card transition-transform active:scale-[0.98]"
        >
          <Tile className="bg-gradient-to-br from-primary to-primary-dark shadow-[0_8px_18px_-8px_rgba(42,62,18,0.8)]">
            <Phone size={21} strokeWidth={2.2} className="fill-white/20" aria-hidden />
          </Tile>
          <span className="flex min-w-0 flex-1 flex-col gap-0.5">
            <span className="whitespace-nowrap text-[12px] font-bold uppercase tracking-[0.6px] text-ink-muted">{i === 0 ? 'Asosiy raqam' : "Qo'shimcha raqam"}</span>
            <span className="whitespace-nowrap text-[18px] font-extrabold tracking-[-0.2px] text-ink">{p}</span>
          </span>
          <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-primary-tint text-primary-dark" aria-hidden>
            <PhoneCall size={20} strokeWidth={2.4} />
          </span>
        </a>
      ))}

      {/* Ijtimoiy tarmoqlar: bir qatorda plitkalar */}
      {socials.length > 0 && (
        <div className={cn('grid gap-3', socials.length === 1 ? 'grid-cols-1' : socials.length === 2 ? 'grid-cols-2' : 'grid-cols-3')}>
          {socials.map((x) => (
            <button
              key={x.key}
              type="button"
              onClick={() => {
                haptic('light')
                x.open()
              }}
              className="flex min-w-0 flex-col items-center gap-2 rounded-card-lg bg-surface px-2 pb-3.5 pt-4 shadow-card transition-transform active:scale-[0.97]"
            >
              {x.tile}
              <span className="flex w-full min-w-0 flex-col items-center">
                <span className="text-[15px] font-extrabold text-ink">{x.label}</span>
                <span className="w-full truncate text-[13px] text-ink-muted">{x.sub}</span>
              </span>
            </button>
          ))}
        </div>
      )}

      {data.address && (
        <div className="flex items-center gap-3.5 rounded-card-lg bg-surface p-3.5 shadow-card">
          <Tile className="bg-primary-tint !text-primary">
            <MapPin size={21} strokeWidth={2.2} aria-hidden />
          </Tile>
          <span className="flex min-w-0 flex-col gap-0.5">
            <span className="text-[13px] font-bold uppercase tracking-[0.6px] text-ink-muted">Ofis manzili</span>
            <span className="text-[15px] font-bold text-ink">{data.address}</span>
          </span>
        </div>
      )}

      {data.note && (
        <div className="flex flex-col items-center gap-2 px-6 pb-1 pt-4 text-center">
          <img src="/logo.png" alt="" aria-hidden className="h-9 w-9 rounded-full object-cover opacity-90" />
          <span className="text-[13px] font-extrabold uppercase tracking-[3px] text-primary">Hikmat Travel</span>
          <p className="m-0 max-w-[300px] text-[15px] font-semibold leading-[1.45] text-ink-2">
            {data.note}{' '}
            <Heart size={15} strokeWidth={2.2} className="-mt-0.5 inline fill-sand text-sand" aria-hidden />
          </p>
        </div>
      )}
    </section>
  )
}

/** Ikonka plitkasi: yumaloq kvadrat, gradient, ichida oq belgi. */
function Tile({ className, children }: { className: string; children: ReactNode }) {
  return (
    <span className={cn('relative flex h-[52px] w-[52px] shrink-0 items-center justify-center overflow-hidden rounded-[16px] text-white', className)}>
      {/* yuqoridan yengil yaltiroq */}
      <span aria-hidden className="pointer-events-none absolute inset-x-0 top-0 h-1/2 bg-gradient-to-b from-white/25 to-transparent" />
      <span className="relative">{children}</span>
    </span>
  )
}

/** Instagram belgisi (lucide'da brend belgilari yo'q). */
function InstagramGlyph() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden>
      <rect x="3" y="3" width="18" height="18" rx="5.2" stroke="currentColor" strokeWidth="2.1" />
      <circle cx="12" cy="12" r="4.1" stroke="currentColor" strokeWidth="2.1" />
      <circle cx="17.4" cy="6.6" r="1.25" fill="currentColor" />
    </svg>
  )
}

/** Telegram qog'oz samolyoti (rasmiy shakl). */
function TelegramGlyph() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden className="-ml-0.5 mt-0.5">
      <path
        fill="currentColor"
        d="M9.78 18.65l.28-4.23 7.68-6.92c.34-.31-.07-.46-.52-.19L7.74 13.3 3.64 12c-.88-.25-.89-.86.2-1.3l15.97-6.16c.73-.33 1.43.18 1.15 1.3l-2.72 12.81c-.19.91-.74 1.13-1.5.71L12.6 16.3l-1.99 1.93c-.23.23-.42.42-.83.42z"
      />
    </svg>
  )
}
