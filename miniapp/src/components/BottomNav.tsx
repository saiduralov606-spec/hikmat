import type { LucideIcon } from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { cn } from '../lib/cn'
import { haptic } from '../lib/telegram'

/**
 * Pastki menyu (DESIGN.md, 3 va 4-bo'limlar): 68px, oq fon, tepada `line` chegara,
 * 3–4 element (ikonka 22px + yozuv 12px). Aktiv — `primary`, 700, ikonka orqasida `primary-tint` kapsula. iPhone'ning pastki chizig'i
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
                  'flex min-h-11 w-full flex-col items-center gap-1 px-1 py-1 text-center text-[13px] transition-colors',
                  isActive ? 'font-bold text-primary' : 'font-semibold text-ink-muted',
                )
              }
            >
              {({ isActive }) => (
                <>
                  {/* Faol bo'lim: ikonka orqasida primary-tint kapsula — rangdan tashqari shakl bilan ham ajraladi */}
                  <span
                    className={cn(
                      'flex h-8 w-14 items-center justify-center rounded-full transition-colors duration-200',
                      isActive && 'bg-primary-tint',
                    )}
                  >
                    <Icon size={22} strokeWidth={isActive ? 2.4 : 2} aria-hidden />
                  </span>
                  {label}
                </>
              )}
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
