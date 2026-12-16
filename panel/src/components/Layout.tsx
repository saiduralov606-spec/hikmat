import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { ROLE_LABEL, useAuth } from '../lib/auth'
import { menuFor } from '../lib/menu'
import { TelegramLink } from './TelegramLink'
import { ThemeToggle } from './ThemeToggle'

export function Layout() {
  const { me, logout } = useAuth()
  const [open, setOpen] = useState(false)
  const location = useLocation()

  // Telefonda sahifa almashganda menyu yopiladi
  useEffect(() => setOpen(false), [location.pathname])

  if (!me) return null
  const items = menuFor(me.role)

  return (
    <div className="shell">
      <header className="topbar">
        <button
          className="icon-btn menu-toggle"
          aria-label="Menyu"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
        >
          <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden>
            <path d="M3 5h14M3 10h14M3 15h14" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          </svg>
        </button>
        <div className="brand">
          <span className="brand-mark" aria-hidden>
            <img src="/logo-mark.svg" alt="" />
          </span>
          <span>Hikmat Travel</span>
        </div>
      </header>

      <aside className={`sidebar ${open ? 'is-open' : ''}`}>
        <div className="brand sidebar-brand">
          <span className="brand-mark" aria-hidden>
            <img src="/logo-mark.svg" alt="" />
          </span>
          <span>Hikmat Travel</span>
        </div>
        <nav>
          {items.map((item) => (
            <NavLink
              key={`${item.path}-${item.label}`}
              to={item.path}
              end={item.path === '/'}
              // /bookings/123 ochiq bo'lsa ham "Bronlar" belgilanib turadi
              className={({ isActive }) => `nav-link ${isActive ? 'is-active' : ''}`}
            >
              <span>{item.label}</span>
              {!item.ready && <span className="soon">tez orada</span>}
            </NavLink>
          ))}
        </nav>
        <TelegramLink />
        <ThemeToggle />
        <div className="sidebar-user">
          <div>
            <div className="user-name">{me.full_name}</div>
            <div className="user-role">{ROLE_LABEL[me.role]}</div>
          </div>
          <button className="btn btn-ghost" onClick={logout}>
            Chiqish
          </button>
        </div>
      </aside>
      {open && <div className="scrim" onClick={() => setOpen(false)} aria-hidden />}

      <main className="content">
        <Outlet />
      </main>
    </div>
  )
}
