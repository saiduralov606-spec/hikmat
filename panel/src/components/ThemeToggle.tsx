import { useState, type ReactNode } from 'react'
import { currentTheme, setTheme, type Theme } from '../lib/theme'

const OPTIONS: { value: Theme; label: string; icon: ReactNode }[] = [
  {
    value: 'light',
    label: 'Yorug\u2019',
    icon: (
      <svg width="15" height="15" viewBox="0 0 24 24" aria-hidden>
        <circle cx="12" cy="12" r="4.2" fill="none" stroke="currentColor" strokeWidth="1.8" />
        <path
          d="M12 2.5v2.2M12 19.3v2.2M4.6 4.6l1.6 1.6M17.8 17.8l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.6 19.4l1.6-1.6M17.8 6.2l1.6-1.6"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
      </svg>
    ),
  },
  {
    value: 'dark',
    label: 'Qorong\u2019i',
    icon: (
      <svg width="15" height="15" viewBox="0 0 24 24" aria-hidden>
        <path
          d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5Z"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinejoin="round"
        />
      </svg>
    ),
  },
]

/** Yorug' / qorong'i rejim almashtirgich (yon menyuda va kirish sahifasida). */
export function ThemeToggle({ className = '' }: { className?: string }) {
  const [theme, set] = useState<Theme>(currentTheme)
  return (
    <div className={`theme-toggle ${className}`} role="radiogroup" aria-label="Ko\u2019rinish rejimi">
      {OPTIONS.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={theme === o.value}
          className={theme === o.value ? 'is-on' : ''}
          onClick={() => {
            setTheme(o.value)
            set(o.value)
          }}
        >
          {o.icon}
          <span>{o.label}</span>
        </button>
      ))}
    </div>
  )
}
