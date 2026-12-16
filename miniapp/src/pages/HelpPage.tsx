import { ChevronDown } from 'lucide-react'
import { ContactBlock } from '../components/ContactBlock'
import { QuoteCard } from '../components/QuoteCard'
import { ScriptToggle } from '../components/ScriptToggle'
import { MOTTO } from '../lib/quotes'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { buttonClass } from '../components/Button'
import { useApi } from '../lib/api'
import { haptic } from '../lib/telegram'
import type { BookingRules } from '../lib/types'

type Faq = { q: string; a: ReactNode }

/**
 * Yordam: ofis bilan bog'lanish va ko'p beriladigan savollar (rejadagi 11-bo'lim, Mini App 7-ekran).
 * Javoblardagi raqamlar (joy band turish muddati, oldindan to'lov) backend sozlamalaridan olinadi,
 * shuning uchun direktor ularni panelda o'zgartirsa, bu yerda ham o'zgaradi.
 * AI yordamchi keyingi bosqichda qo'shiladi.
 */
export function HelpPage() {
  const rules = useApi<BookingRules>('/public/booking-rules')

  return (
    <div className="mx-auto flex max-w-[480px] flex-col gap-5 px-screen pb-5 pt-[18px]">
      <header className="flex min-h-11 flex-col justify-center gap-0.5">
        <h1 className="m-0 text-[22px] font-extrabold tracking-[-0.4px]">Yordam</h1>
        <p className="m-0 text-[15px] text-ink-muted">Savolingiz bo'lsa, biz bilan bog'laning</p>
      </header>

      <section className="flex flex-col gap-2.5" aria-labelledby="script-title">
        <h2 id="script-title" className="m-0 text-base font-extrabold">
          Yozuv
        </h2>
        <ScriptToggle />
      </section>

      <ContactBlock />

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
              <div className="px-4 pb-4 text-[15px] leading-[1.5] text-ink-2">{f.a}</div>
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
