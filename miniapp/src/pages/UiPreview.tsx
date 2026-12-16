import { Calendar, ChevronRight, CircleAlert, Copy } from 'lucide-react'
import { useState } from 'react'
import { BottomNav, BottomNavSpacer } from '../components/BottomNav'
import { Button } from '../components/Button'
import { Card, CardTitle, HeroTile } from '../components/Card'
import { BookingStatusChip, Chip, CommissionStatusChip, DocumentStatusChip, FilterChip, PaymentStatusChip } from '../components/Chip'
import { ProgressBar } from '../components/ProgressBar'
import { money } from '../lib/format'
import { NAV } from '../lib/nav'

/**
 * Faqat ishlab chiqish uchun: komponentlarni dizayn rasmlari bilan solishtirish.
 * Ma'lumotlar namuna — haqiqiy sahifalarda API'dan keladi.
 */
export function UiPreview() {
  const [month, setMonth] = useState('all')
  const [role, setRole] = useState<keyof typeof NAV>('client')
  return (
    <div className="mx-auto flex min-h-screen max-w-[480px] flex-col">
      <header className="px-screen pb-3.5 pt-1.5">
        <h1 className="m-0 text-2xl font-extrabold tracking-[-0.4px]">Komponentlar</h1>
        <p className="m-0 text-[15px] text-ink-muted">Dizayn bilan solishtirish uchun namuna</p>
      </header>

      <div className="no-scrollbar flex gap-2 overflow-x-auto px-screen pb-3.5">
        {[['all', 'Barchasi'], ['jan', 'Yanvar'], ['feb', 'Fevral'], ['ram', 'Ramazon']].map(([k, l]) => (
          <FilterChip key={k} active={month === k} onClick={() => setMonth(k)}>{l}</FilterChip>
        ))}
      </div>

      <main className="flex flex-col gap-4 px-screen pb-4">
        {/* Katalog kartasi (screens/Main.png) */}
        <Card as="article" variant="raised" padding="none">
          <div className="relative">
            <div className="flex aspect-[350/150] items-center justify-center bg-neutral-bg text-[14px] text-ink-muted">Makka surati</div>
            <Chip tone="white" className="absolute left-3 top-3 rounded-input px-2.5 py-1.5">12 ta joy qoldi</Chip>
          </div>
          <div className="flex flex-col gap-2.5 px-4 pb-4 pt-[14px]">
            <div className="flex flex-col gap-1">
              <h2 className="m-0 text-lg font-extrabold">Standart 14 kun</h2>
              <div className="flex items-center gap-1.5 text-[14px] text-ink-muted">
                <Calendar size={16} aria-hidden />
                <span>15–28-yanvar</span>
                <span className="text-sand">•</span>
                <span>Makka 9 · Madina 4 kecha</span>
              </div>
            </div>
            <div className="flex items-center justify-between">
              <div className="flex items-baseline gap-1">
                <span className="text-xl font-extrabold text-primary">{money(1450, 'USD')}</span>
                <span className="text-[14px] text-ink-muted">/ kishi</span>
              </div>
              <Button variant="tonal" iconRight={<ChevronRight size={16} strokeWidth={2.4} aria-hidden />}>Batafsil</Button>
            </div>
          </div>
        </Card>

        {/* Safar hero kartasi (screens/Safar.png) */}
        <Card variant="hero" className="flex flex-col gap-3 p-[18px]">
          <div className="flex items-start justify-between">
            <div className="flex flex-col gap-1">
              <span className="text-lg font-extrabold">Standart 14 kun</span>
              <span className="text-[14px] text-primary-onDark">15-yanvar · Toshkent → Jidda</span>
            </div>
            <div className="flex flex-col items-center rounded-input bg-sand px-2.5 py-2 text-sand-on">
              <span className="text-xl font-extrabold leading-none">31</span>
              <span className="text-[12px] font-bold">kun qoldi</span>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-2">
            <HeroTile><div className="text-[13px] text-primary-onDark">Naqd</div><div className="font-extrabold">$1 800</div></HeroTile>
            <HeroTile><div className="text-[13px] text-primary-onDark">Karta</div><div className="font-extrabold">$1 600</div></HeroTile>
            <HeroTile><div className="text-[13px] text-primary-onDark">O'tkazma</div><div className="font-extrabold">$800</div></HeroTile>
          </div>
        </Card>

        {/* Ogohlantirish qatori (Alert row) */}
        <div className="flex items-center gap-3 rounded-card border border-warn-border bg-warn-bg p-3.5">
          <CircleAlert size={22} className="shrink-0 text-warn" aria-hidden />
          <div className="min-w-0 flex-1">
            <div className="text-[15px] font-extrabold text-warn-strong">1 ta pasportni qayta yuklang</div>
            <div className="text-[14px] text-warn">Sardor — rasm xira chiqqan</div>
          </div>
          <button className="h-11 rounded-input bg-warn px-3.5 text-[15px] font-extrabold text-white">Yuklash</button>
        </div>

        {/* To'lov progressi (screens/Safar.png) */}
        <Card className="flex flex-col gap-3">
          <div className="flex items-baseline justify-between">
            <CardTitle>To'lov</CardTitle>
            <span className="text-[14px] text-ink-muted">Jami $4 350</span>
          </div>
          <ProgressBar value={2000} max={4350} size="lg" label="To'langan: 46%" />
          <div className="grid grid-cols-2 gap-2.5">
            <div><div className="text-[13px] text-ink-muted">To'langan</div><div className="text-lg font-extrabold text-primary">$2 000</div></div>
            <div><div className="text-[13px] text-ink-muted">Qoldiq</div><div className="text-lg font-extrabold">$2 350</div></div>
          </div>
        </Card>

        {/* Guruh to'lishi (screens/DirektorApp.png): 85% dan keyin qum rang */}
        <Card className="flex flex-col gap-3">
          <CardTitle>Guruhlarning to'lishi</CardTitle>
          {[['Standart · 15-yanvar', 38, 45], ['Premium · 22-yanvar', 18, 20], ['Standart · 5-fevral', 15, 45]].map(([n, v, m]) => (
            <div key={n as string} className="flex flex-col gap-1.5">
              <div className="flex justify-between text-[14px] font-bold">
                <span>{n}</span>
                <span className={(v as number) / (m as number) >= 0.85 ? 'text-warn' : 'text-primary'}>{v} / {m}</span>
              </div>
              <ProgressBar value={v as number} max={m as number} warnAt={0.85} label={`${n}: ${v} / ${m}`} />
            </div>
          ))}
        </Card>

        {/* Tugmalar */}
        <Card className="flex flex-col gap-3">
          <CardTitle>Tugmalar</CardTitle>
          <div className="grid grid-cols-2 gap-2">
            <Button variant="accent" icon={<Copy size={18} aria-hidden />}>Nusxa olish</Button>
            <Button variant="tonal">Batafsil</Button>
            <Button variant="outline">Ulashish</Button>
            <Button variant="danger-outline">Rad etish</Button>
            <Button loading>Saqlanmoqda</Button>
            <Button disabled>O'chirilgan</Button>
          </div>
          <Button size="lg" block>Bron qilish · 15-yanvar</Button>
        </Card>

        {/* Holat chiplari */}
        <Card className="flex flex-col gap-2.5">
          <CardTitle>Holatlar</CardTitle>
          <div className="flex flex-wrap gap-1.5">
            {['new', 'confirmed', 'documents', 'visa_processing', 'visa_ready', 'ticket_ready', 'traveling', 'completed', 'cancelled'].map((s) => <BookingStatusChip key={s} status={s} />)}
          </div>
          <div className="flex flex-wrap gap-1.5">
            {['pending', 'confirmed', 'rejected'].map((s) => <PaymentStatusChip key={s} status={s} />)}
            {['calculated', 'approved', 'paid', 'cancelled'].map((s) => <CommissionStatusChip key={s} status={s} />)}
            {['pending', 'accepted', 'rejected'].map((s) => <DocumentStatusChip key={`d${s}`} status={s} />)}
          </div>
          <div className="flex flex-wrap gap-2">
            {(Object.keys(NAV) as (keyof typeof NAV)[]).map((r) => (
              <FilterChip key={r} active={role === r} onClick={() => setRole(r)}>{r}</FilterChip>
            ))}
          </div>
        </Card>
      </main>
      <BottomNavSpacer />
      <BottomNav items={NAV[role]} />
    </div>
  )
}
