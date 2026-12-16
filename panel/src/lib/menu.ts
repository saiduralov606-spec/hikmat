import type { Role } from './api'

export type MenuItem = { path: string; label: string; ready: boolean; roles: Role[] }

// Rejadagi 8.7: menyu rolga qarab o'zgaradi. Ruxsatni baribir backend tekshiradi.
export const MENU: MenuItem[] = [
  { path: '/', label: 'Dashboard', ready: true, roles: ['director', 'manager', 'cashier'] },
  { path: '/', label: 'Bosh sahifa', ready: true, roles: ['agent'] },
  { path: '/bookings', label: 'Bronlar', ready: true, roles: ['director', 'manager', 'cashier', 'agent'] },
  { path: '/clients', label: 'Mijozlar', ready: true, roles: ['director', 'manager', 'cashier', 'agent'] },
  { path: '/payments', label: "To'lovlar", ready: true, roles: ['director', 'cashier'] },
  { path: '/groups', label: 'Paketlar va guruhlar', ready: true, roles: ['director', 'manager'] },
  { path: '/stories', label: 'Istoriyalar', ready: true, roles: ['director', 'manager'] },
  { path: '/documents', label: 'Hujjatlar', ready: true, roles: ['director', 'manager'] },
  { path: '/agents', label: 'Agentlar', ready: true, roles: ['director'] },
  { path: '/commissions', label: 'Komissiyalar', ready: true, roles: ['director', 'cashier', 'agent'] },
  { path: '/reports', label: 'Hisobotlar', ready: true, roles: ['director', 'manager', 'cashier'] },
  { path: '/settings', label: 'Sozlamalar', ready: true, roles: ['director'] },
]

export function menuFor(role: Role): MenuItem[] {
  return MENU.filter((m) => m.roles.includes(role))
}

// Hamma rolning bosh sahifasi '/' (agentga — AgentHomePage, qolganlarga — Dashboard)
export function homeFor(_role: Role): string {
  return '/'
}
