import { useLocation } from 'react-router-dom'
import { MENU } from '../lib/menu'

export function ComingSoon() {
  const { pathname } = useLocation()
  const item = MENU.find((m) => m.path === pathname)
  return (
    <section className="page">
      <h1 className="page-title">{item?.label ?? 'Sahifa'}</h1>
      <div className="card empty">
        <p>Bu bo'lim keyingi bosqichda qo'shiladi.</p>
        <p className="muted">Backend API tayyor — sahifa interfeysi yozilmoqda.</p>
      </div>
    </section>
  )
}
