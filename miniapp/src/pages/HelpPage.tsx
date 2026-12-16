import { ChevronDown, ChevronRight, Heart, MapPin, MessageCircle, Phone, PhoneCall, Send } from 'lucide-react'
import { QuoteCard } from '../components/QuoteCard'
import { MOTTO } from '../lib/quotes'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { buttonClass } from '../components/Button'
import { Skeleton } from '../components/States'
import { useApi } from '../lib/api'
import { haptic, openExternal, openTelegram } from '../lib/telegram'
import type { BookingRules, Contacts } from '../lib/types'

type Faq = { q: string; a: ReactNode }

/**
 * Yordam: ofis bilan bog'lanish va ko'p beriladigan savollar (rejadagi 11-bo'lim, Mini App 7-ekran).
 * Javoblardagi raqamlar (joy band turish muddati, oldindan to'lov) backend sozlamalaridan olinadi,
 * shuning uchun direktor ularni panelda o'zgartirsa, bu yerda ham o'zgaradi.
 * AI yordamchi keyingi bosqichda qo'shiladi.
 */
export function HelpPage() {
  const contacts = useApi<Contacts>('/public/contacts')
  const rules = useApi<BookingRules>('/public/booking-rules')

  return (
    <div className="mx-auto flex max-w-[480px] flex-col gap-5 px-screen pb-5 pt-[18px]">
      <header className="flex min-h-11 flex-col justify-center gap-0.5">
        <h1 className="m-0 text-[22px] font-extrabold tracking-[-0.4px]">Yordam</h1>
        <p className="m-0 text-sm text-ink-muted">Savolingiz bo'lsa, biz bilan bog'laning</p>
      </header>

      <ContactCard data={contacts.data} loading={!contacts.data && !contacts.error} />

      <section className="flex flex-col gap-2.5" aria-labelledby="faq-title">
        <h2 id="faq-title" className="m-0 text-base font-extrabold">
          Ko'p beriladigan savollar
        </h2>
        <div className="flex flex-col overflow-hidden rounded-card bg-surface">
          {faqs(rules.data).map((f) => (
            <details key={f.q} className="group border-t border-line-soft first:border-t-0" onToggle={() => haptic('light')}>
              <summary className="flex min-h-[52px] cursor-pointer list-none items-center gap-3 px-4 py-3 text-[15px] font-bold [&::-webkit-details-marker]:hidden">
                <span className="flex-1">{f.q}</span>
                <ChevronDown size={18} strokeWidth={2.2} className="shrink-0 text-ink-muted transition-transform group-open:rotate-180" aria-hidden />
              </summary>
              <div className="px-4 pb-4 text-sm leading-[1.5] text-ink-2">{f.a}</div>
            </details>
          ))}
        </div>
      </section>

      <QuoteCard text={MOTTO} />

      <Link to="/" className={buttonClass('tonal', 'md', true)}>
        Paketlarni ko'rish
      </Link>
    </div>
  )
}

function ContactCard({ data, loading }: { data?: Contacts; loading: boolean }) {
  if (loading) return <Skeleton className="h-72 w-full rounded-card" />
  const phones = data?.phones ?? (data?.phone ? [data.phone] : [])
  const bot = data?.bot_username

  return (
    <section className="flex flex-col gap-2.5" aria-labelledby="contact-title">
      <h2 id="contact-title" className="m-0 text-base font-extrabold">
        Biz bilan bog'laning
      </h2>
      <div className="flex flex-col overflow-hidden rounded-card bg-surface shadow-card">
        {phones.map((p) => (
          <ContactRow
            key={p}
            href={`tel:${p.replace(/[^\d+]/g, '')}`}
            icon={<Phone size={20} strokeWidth={2.2} aria-hidden />}
            iconClass="bg-primary text-white"
            title={p}
            subtitle="Qo'ng'iroq qilish"
            action={<PhoneCall size={18} strokeWidth={2.2} aria-hidden />}
          />
        ))}
        {data?.instagram && (
          <ContactRow
            onClick={() => openExternal(`https://instagram.com/${data.instagram}`)}
            icon={<InstagramIcon />}
            iconClass="bg-gradient-to-tr from-ig-from via-ig-via to-ig-to text-white"
            title={`@${data.instagram}`}
            subtitle="Instagram"
          />
        )}
        {data?.telegram_channel && (
          <ContactRow
            onClick={() => openTelegram(`https://t.me/${data.telegram_channel}`)}
            icon={<Send size={19} strokeWidth={2.2} className="-ml-0.5 mt-0.5" aria-hidden />}
            iconClass="bg-tg text-white"
            title="Telegram kanal"
            subtitle={data.telegram_channel_title ?? `@${data.telegram_channel}`}
          />
        )}
        {bot && (
          <ContactRow
            onClick={() => openTelegram(`https://t.me/${bot}`)}
            icon={<MessageCircle size={20} strokeWidth={2.2} aria-hidden />}
            iconClass="bg-primary-tint text-primary"
            title="Botga yozish"
            subtitle="Savolingizni shu yerda qoldiring"
          />
        )}
        {data?.address && (
          <ContactRow
            icon={<MapPin size={20} strokeWidth={2.2} aria-hidden />}
            iconClass="bg-primary-tint text-primary"
            title={data.address}
            subtitle="Ofis manzili"
          />
        )}
      </div>

      {data?.note && (
        <div className="flex flex-col items-center gap-1.5 px-6 pt-3 text-center">
          <span className="text-[12px] font-extrabold uppercase tracking-[3px] text-primary">Hikmat Travel</span>
          <p className="m-0 text-[15px] font-semibold leading-[1.45] text-ink-2">
            {data.note}{' '}
            <Heart size={16} strokeWidth={2.2} className="-mt-0.5 inline fill-sand text-sand" aria-hidden />
          </p>
        </div>
      )}
    </section>
  )
}

/** Aloqa qatori: butun qator bosiladi (telefon — tel: havola, tarmoqlar — tashqi havola). */
function ContactRow(props: {
  icon: ReactNode
  iconClass: string
  title: string
  subtitle: string
  href?: string
  onClick?: () => void
  action?: ReactNode
}) {
  const body = (
    <>
      <span className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full ${props.iconClass}`}>{props.icon}</span>
      <span className="flex min-w-0 flex-1 flex-col">
        <span className="truncate text-[16px] font-extrabold tracking-[-0.1px] text-ink">{props.title}</span>
        <span className="text-[13px] text-ink-muted">{props.subtitle}</span>
      </span>
      {(props.href || props.onClick) && (
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary-tint text-primary-dark">
          {props.action ?? <ChevronRight size={18} strokeWidth={2.4} aria-hidden />}
        </span>
      )}
    </>
  )
  const cls = 'flex min-h-[68px] w-full items-center gap-3 border-t border-line-soft px-4 py-3 text-left first:border-t-0'
  if (props.href)
    return (
      <a href={props.href} onClick={() => haptic('light')} className={`${cls} active:bg-surface-muted`}>
        {body}
      </a>
    )
  if (props.onClick)
    return (
      <button type="button" onClick={() => { haptic('light'); props.onClick!() }} className={`${cls} active:bg-surface-muted`}>
        {body}
      </button>
    )
  return <div className={cls}>{body}</div>
}

/** Instagram belgisi (lucide'da brend ikonkalari yo'q). */
function InstagramIcon() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden>
      <rect x="3" y="3" width="18" height="18" rx="5" />
      <circle cx="12" cy="12" r="4" />
      <circle cx="17.5" cy="6.5" r="0.6" fill="currentColor" />
    </svg>
  )
}

const TRIP = <Link to="/trip" className="font-bold text-primary-dark">«Mening safarim»</Link>

function prepayText(r: BookingRules): string {
  const v = Number(r.prepayment_value)
  return r.prepayment_mode === 'per_passenger' ? `har bir yo'lovchi uchun ${v} (paket valyutasida)` : `narxning ${v}%`
}

function faqs(r?: BookingRules): Faq[] {
  return [
    {
      q: 'Qanday bron qilaman?',
      a: (
        <>
          Paketni tanlang, sana va xona turini belgilab «Bron qilish» tugmasini bosing.{' '}
          {r ? (
            <>
              Joy <b>{r.hold_hours} soat</b> band turadi. Shu vaqt ichida oldindan to'lov ({prepayText(r)}) qilinmasa, bron avtomatik
              bekor bo'ladi va joy bo'shaydi.
            </>
          ) : (
            "Joy qisqa muddat band turadi. Shu vaqt ichida oldindan to'lov qilinmasa, bron avtomatik bekor bo'ladi."
          )}
        </>
      ),
    },
    {
      q: "Qanday to'lov qilaman?",
      a: (
        <>
          Bron qilganingizdan keyin menejer siz bilan bog'lanib, to'lov tartibini tushuntiradi. To'lov naqd, karta, bank o'tkazmasi, Click
          yoki Payme orqali qabul qilinadi. Kassir tasdiqlagach, to'lov {TRIP} bo'limida ko'rinadi va botga xabar keladi.
          {r && r.full_payment_days > 0 && <> To'liq to'lov jo'nashdan {r.full_payment_days} kun oldin qilinadi, aniq sana {TRIP} bo'limida yozilgan.</>}
        </>
      ),
    },
    {
      q: 'Qanday hujjatlar kerak?',
      a: (
        <>
          Har bir yo'lovchining pasporti va fotosurati. Paketga qarab vaksina guvohnomasi ham so'ralishi mumkin, aniq ro'yxat {TRIP} →
          «Hujjatlar» bo'limida. Pasport jo'nash sanasidan keyin kamida <b>6 oy</b> amal qilishi kerak. Fayl JPG, PNG, WEBP yoki PDF
          bo'lishi va 10 MB dan oshmasligi kerak.
        </>
      ),
    },
    {
      q: 'Hujjatim qabul qilinmasa nima qilaman?',
      a: (
        <>
          Sababi {TRIP} → «Hujjatlar» bo'limida ko'rsatiladi va botga xabar keladi. Kamchilikni tuzatib, hujjatni o'sha yerdan qayta
          yuklang.
        </>
      ),
    },
    {
      q: 'Viza va aviachiptani qayerdan olaman?',
      a: <>Tayyor bo'lgach botga xabar keladi. Fayllarni {TRIP} → «Hujjatlar» bo'limidan ochasiz.</>,
    },
    {
      q: "Bronni bekor qilsam, pul qaytariladimi?",
      a: (
        <>
          Bekor qilish va pulni qaytarish menejer orqali bo'ladi: qo'ng'iroq qiling yoki botga yozing. Qaytarilgan summa {TRIP} dagi
          to'lovlar tarixida ko'rinadi va botga xabar keladi.
        </>
      ),
    },
  ]
}
