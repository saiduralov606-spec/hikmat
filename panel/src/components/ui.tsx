import { useEffect, useRef, type ReactNode } from 'react'
import { BOOKING_STATUS, DOC_STATUS, PAYMENT_RECORD_STATUS, PAYMENT_STATUS } from '../lib/labels'

/** Holat yorlig'i. Rang yolg'iz ma'no tashimaydi — har doim matn bilan. */
export function Badge({ tone = 'neutral', children }: { tone?: 'neutral' | 'muted' | 'accent' | 'good' | 'critical'; children: ReactNode }) {
  return <span className={`badge badge-${tone}`}>{children}</span>
}

export function BookingStatusBadge({ status }: { status: string }) {
  const tone = status === 'cancelled' ? 'muted' : status === 'new' ? 'accent' : 'neutral'
  return <Badge tone={tone}>{BOOKING_STATUS[status] ?? status}</Badge>
}

export function PaymentStatusBadge({ status }: { status: string }) {
  const tone = status === 'paid' ? 'good' : status === 'unpaid' ? 'muted' : 'neutral'
  return <Badge tone={tone}>{PAYMENT_STATUS[status] ?? status}</Badge>
}

export function PaymentRecordBadge({ status }: { status: string }) {
  const tone = status === 'pending' ? 'accent' : status === 'rejected' ? 'muted' : 'neutral'
  return <Badge tone={tone}>{PAYMENT_RECORD_STATUS[status] ?? status}</Badge>
}

/** Brauzerning o'z <dialog> elementi: Esc bilan yopiladi, fokus ichida qoladi. */
export function Dialog(props: { open: boolean; title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current
    if (!d) return
    if (props.open && !d.open) d.showModal()
    if (!props.open && d.open) d.close()
  }, [props.open])
  return (
    <dialog ref={ref} className={props.wide ? 'dialog dialog-wide' : 'dialog'} onClose={props.onClose}>
      <div className="dialog-head">
        <h2>{props.title}</h2>
        <button className="icon-btn" aria-label="Yopish" onClick={props.onClose}>
          <svg width="18" height="18" viewBox="0 0 20 20" aria-hidden>
            <path d="M5 5l10 10M15 5 5 15" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          </svg>
        </button>
      </div>
      {props.open && props.children}
    </dialog>
  )
}

/** Hujjat holati: rad etilgani "!" belgisi bilan — faqat rangga tayanmaydi */
export function DocStatusBadge({ status }: { status: string }) {
  const tone = status === 'accepted' ? 'good' : status === 'pending' ? 'accent' : 'critical'
  return <Badge tone={tone}>{DOC_STATUS[status] ?? status}</Badge>
}

export function ErrorText({ error }: { error: string | null }) {
  if (!error) return null
  return (
    <p className="form-error" role="alert">
      {error}
    </p>
  )
}

/** Dashboard ko'rsatkichi: nomi, katta raqam, izoh. */
export function StatTile(props: { label: string; value: string; extra?: string[]; note?: string; alert?: string }) {
  return (
    <div className="card tile">
      <div className="tile-label">{props.label}</div>
      <div className="tile-value">{props.value}</div>
      {props.extra?.map((l) => (
        <div key={l} className="tile-extra">+ {l}</div>
      ))}
      {props.note && <div className="tile-note">{props.note}</div>}
      {props.alert && <StatusCritical text={props.alert} />}
    </div>
  )
}

/** Holat rangi hech qachon yolg'iz kelmaydi: belgi + matn bilan. */
export function StatusCritical({ text }: { text: string }) {
  return (
    <span className="status status-critical">
      <svg width="14" height="14" viewBox="0 0 16 16" aria-hidden>
        <path d="M8 1.5 15 14H1L8 1.5Z" fill="currentColor" />
        <path d="M8 6v3.5M8 11.5v.5" stroke="var(--surface-1)" strokeWidth="1.6" strokeLinecap="round" />
      </svg>
      {text}
    </span>
  )
}
