import type { LucideIcon } from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { cn } from '../lib/cn'
import { haptic } from '../lib/telegram'

/**
 * Pastki menyu (DESIGN.md, 3 va 4-bo'limlar): 68px, oq fon, tepada `line` chegara,
 * 3–4 element (ikonka 22px + yozuv 12px). Aktiv — `primary`, 700. iPhone'ning pastki chizig'i
 * uchun `safe-area-inset-bottom` qo'shiladi. Jami balandlik 68px: 1px chegara + 67px ro'yxat.
 */
export type NavItem = { to: string; label: string; icon: LucideIcon; end?: boolean }

export function BottomNav({ items }: { items: NavItem[] }) {
  return (
    <nav
      aria-label="Asosiy menyu"
      className="fixed inset-x-0 bottom-0 z-20 border-t border-line bg-surface pb-safe"
    >
      <ul className="mx-auto flex h-[67px] max-w-[480px] items-center justify-around px-1 pb-1">
        {items.map(({ to, label, icon: Icon, end }) => (
          <li key={to} className="min-w-0 flex-1">
            <NavLink
              to={to}
              end={end}
              onClick={() => haptic('light')}
              className={({ isActive }) =>
                cn(
                  'flex min-h-11 w-full flex-col items-center gap-[3px] px-1 py-1.5 text-center text-xs',
                  isActive ? 'font-bold text-primary' : 'font-semibold text-ink-muted',
                )
              }
            >
              <Icon size={22} strokeWidth={2} aria-hidden />
              {label}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  )
}

/** Sahifa pastida menyu ostida kontent qolib ketmasligi uchun bo'sh joy. */
export function BottomNavSpacer() {
  return <div aria-hidden className="h-nav pb-safe" />
}
