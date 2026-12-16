import { Navigate, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { useAuth } from './lib/auth'
import { homeFor, MENU } from './lib/menu'
import { BookingDetailPage } from './pages/BookingDetailPage'
import { AgentHomePage } from './pages/AgentHomePage'
import { AgentsPage } from './pages/AgentsPage'
import { BookingsPage } from './pages/BookingsPage'
import { CommissionsPage } from './pages/CommissionsPage'
import { ClientDetailPage } from './pages/ClientDetailPage'
import { ClientsPage } from './pages/ClientsPage'
import { GroupsPage } from './pages/GroupsPage'
import { ComingSoon } from './pages/ComingSoon'
import { DashboardPage } from './pages/DashboardPage'
import { DocumentsPage } from './pages/DocumentsPage'
import { LoginPage } from './pages/LoginPage'
import { NewBookingPage } from './pages/NewBookingPage'
import { PaymentsPage } from './pages/PaymentsPage'
import { ReportsPage } from './pages/ReportsPage'
import { SettingsPage } from './pages/SettingsPage'
import { StoriesPage } from './pages/StoriesPage'

export function App() {
  const { me, loading } = useAuth()

  if (loading) return <div className="splash muted">Yuklanmoqda…</div>
  if (!me) return <LoginPage />

  const can = (path: string) => MENU.find((m) => m.path === path)?.roles.includes(me.role) ?? false
  const canCreateBooking = ['director', 'manager', 'agent'].includes(me.role)

  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={me.role === 'agent' ? <AgentHomePage /> : can('/') ? <DashboardPage /> : <Navigate to={homeFor(me.role)} replace />} />
        <Route path="/bookings" element={<BookingsPage />} />
        {canCreateBooking && <Route path="/bookings/new" element={<NewBookingPage />} />}
        <Route path="/bookings/:id" element={<BookingDetailPage />} />
        {can('/payments') && <Route path="/payments" element={<PaymentsPage />} />}
        <Route path="/clients" element={<ClientsPage />} />
        <Route path="/clients/:id" element={<ClientDetailPage />} />
        {can('/groups') && <Route path="/groups" element={<GroupsPage />} />}
        {can('/stories') && <Route path="/stories" element={<StoriesPage />} />}
        {can('/documents') && <Route path="/documents" element={<DocumentsPage />} />}
        {can('/agents') && <Route path="/agents" element={<AgentsPage />} />}
        {can('/commissions') && <Route path="/commissions" element={<CommissionsPage />} />}
        {can('/reports') && <Route path="/reports" element={<ReportsPage />} />}
        {can('/settings') && <Route path="/settings" element={<SettingsPage />} />}
        {MENU.filter((m) => !m.ready && m.roles.includes(me.role)).map((m) => (
          <Route key={m.path} path={m.path} element={<ComingSoon />} />
        ))}
        <Route path="*" element={<Navigate to={homeFor(me.role)} replace />} />
      </Route>
    </Routes>
  )
}
