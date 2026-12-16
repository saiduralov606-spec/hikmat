import { cn } from '../lib/cn'

/**
 * Ruhiy jumla kartasi (DESIGN.md 4: Hero card — fon primary, oq matn).
 * Orqada xira logotip, tepada qum rangli qo'shtirnoq.
 */
export function QuoteCard({ text, className }: { text: string; className?: string }) {
  return (
    <figure className={cn('relative m-0 overflow-hidden rounded-card-lg bg-primary px-5 pb-5 pt-4 text-white shadow-card', className)}>
      <img src="/logo-mark.svg" alt="" aria-hidden className="pointer-events-none absolute -bottom-10 -right-8 h-40 w-40 opacity-[0.08] brightness-0 invert" />
      <span aria-hidden className="block h-9 text-[56px] font-extrabold leading-none text-sand">“</span>
      <blockquote className="m-0 text-[19px] font-extrabold leading-[1.35] tracking-[-0.2px]">{text}</blockquote>
      <figcaption className="mt-3 flex items-center gap-2 text-[12px] font-bold uppercase tracking-[1.5px] text-primary-onDark">
        <span aria-hidden className="h-px w-6 bg-sand" />
        Hikmat Travel
      </figcaption>
    </figure>
  )
}

/** Ixcham variant: sahifa ichida, matn orasida (yashil chiziq bilan). */
export function QuoteLine({ text, className }: { text: string; className?: string }) {
  return (
    <p className={cn('m-0 border-l-[3px] border-sand pl-3 text-left text-[15px] font-bold italic leading-[1.4] text-primary-dark', className)}>
      {text}
    </p>
  )
}
