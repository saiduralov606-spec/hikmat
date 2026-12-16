import { ArrowUpRight, Heart, MapPin, MessageCircle, Phone } from 'lucide-react'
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

  return (
    <section className={cn('flex flex-col gap-3', className)} aria-labelledby="contact-title">
      <div className="flex flex-col gap-0.5 px-1">
        <h2 id="contact-title" className="m-0 text-lg font-extrabold tracking-[-0.2px]">
          Biz bilan bog'laning
        </h2>
        <p className="m-0 text-[13px] text-ink-muted">Savolingiz bo'lsa — qo'ng'iroq qiling yoki yozing</p>
      </div>

      <div className="flex flex-col overflow-hidden rounded-card-lg bg-surface shadow-card">
        {phones.map((p, i) => (
          <ContactRow
            key={p}
            href={`tel:${p.replace(/[^\d+]/g, '')}`}
            tile={
              <Tile className="bg-gradient-to-br from-primary to-primary-dark shadow-[0_6px_14px_-6px_rgba(42,62,18,0.7)]">
                <Phone size={20} strokeWidth={2.2} className="fill-white/20" aria-hidden />
              </Tile>
            }
            title={p}
            subtitle={i === 0 ? 'Asosiy raqam' : "Qo'shimcha raqam"}
            action={<span className="rounded-full bg-primary-tint px-3 py-1.5 text-[13px] font-extrabold text-primary-dark">Qo'ng'iroq</span>}
          />
        ))}
        {data.instagram && (
          <ContactRow
            onClick={() => openExternal(`https://instagram.com/${data.instagram}`)}
            tile={
              <Tile className="bg-gradient-to-tr from-ig-from via-ig-via to-ig-to shadow-[0_6px_14px_-6px_rgba(221,42,123,0.7)]">
                <InstagramGlyph />
              </Tile>
            }
            title={`@${data.instagram}`}
            subtitle="Instagram"
          />
        )}
        {data.telegram_channel && (
          <ContactRow
            onClick={() => openTelegram(`https://t.me/${data.telegram_channel}`)}
            tile={
              <Tile className="bg-gradient-to-b from-tg-light to-tg shadow-[0_6px_14px_-6px_rgba(34,158,217,0.8)]">
                <TelegramGlyph />
              </Tile>
            }
            title="Telegram kanal"
            subtitle={data.telegram_channel_title ?? `@${data.telegram_channel}`}
          />
        )}
        {bot && (
          <ContactRow
            onClick={() => openTelegram(`https://t.me/${bot}`)}
            tile={
              <Tile className="bg-gradient-to-br from-sand to-sand-dark shadow-[0_6px_14px_-6px_rgba(169,119,63,0.8)]">
                <MessageCircle size={20} strokeWidth={2.2} className="fill-white/20" aria-hidden />
              </Tile>
            }
            title="Botga yozish"
            subtitle="Savolingizni shu yerda qoldiring"
          />
        )}
        {data.address && (
          <ContactRow
            tile={
              <Tile className="bg-primary-tint !text-primary">
                <MapPin size={20} strokeWidth={2.2} aria-hidden />
              </Tile>
            }
            title={data.address}
            subtitle="Ofis manzili"
          />
        )}
      </div>

      {data.note && (
        <div className="flex flex-col items-center gap-1.5 px-6 pt-2 text-center">
          <span className="flex items-center gap-2 text-[12px] font-extrabold uppercase tracking-[3px] text-primary">
            <span aria-hidden className="h-px w-5 bg-sand" />
            Hikmat Travel
            <span aria-hidden className="h-px w-5 bg-sand" />
          </span>
          <p className="m-0 text-[15px] font-semibold leading-[1.45] text-ink-2">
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
    <span className={cn('relative flex h-12 w-12 shrink-0 items-center justify-center overflow-hidden rounded-[15px] text-white', className)}>
      {/* yuqoridan yengil yaltiroq */}
      <span aria-hidden className="pointer-events-none absolute inset-x-0 top-0 h-1/2 bg-gradient-to-b from-white/25 to-transparent" />
      <span className="relative">{children}</span>
    </span>
  )
}

function ContactRow(props: {
  tile: ReactNode
  title: string
  subtitle: string
  href?: string
  onClick?: () => void
  action?: ReactNode
}) {
  const body = (
    <>
      {props.tile}
      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="truncate text-[16px] font-extrabold tracking-[-0.1px] text-ink">{props.title}</span>
        <span className="truncate text-[13px] text-ink-muted">{props.subtitle}</span>
      </span>
      {(props.href || props.onClick) &&
        (props.action ?? (
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-neutral-bg text-ink-2">
            <ArrowUpRight size={17} strokeWidth={2.4} aria-hidden />
          </span>
        ))}
    </>
  )
  const cls = 'flex min-h-[72px] w-full items-center gap-3.5 border-t border-line-soft px-4 py-3 text-left first:border-t-0 transition-colors'
  if (props.href)
    return (
      <a href={props.href} onClick={() => haptic('light')} className={cn(cls, 'active:bg-surface-muted')}>
        {body}
      </a>
    )
  if (props.onClick)
    return (
      <button
        type="button"
        onClick={() => {
          haptic('light')
          props.onClick!()
        }}
        className={cn(cls, 'active:bg-surface-muted')}
      >
        {body}
      </button>
    )
  return <div className={cls}>{body}</div>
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
