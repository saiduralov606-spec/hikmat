import {
  ChartNoAxesColumn,
  CircleHelp,
  CirclePlus,
  Clock,
  DollarSign,
  House,
  LayoutGrid,
  Plane,
  SquareCheck,
  Users,
  Wallet,
} from 'lucide-react'
import type { NavItem } from '../components/BottomNav'

/** Har bir rol uchun pastki menyu (docs/design/screens/*.png). */
export const NAV: Record<'client' | 'agent' | 'cashier' | 'director', NavItem[]> = {
  client: [
    { to: '/', label: 'Paketlar', icon: LayoutGrid, end: true },
    { to: '/trip', label: 'Mening safarim', icon: Plane },
    { to: '/help', label: 'Yordam', icon: CircleHelp },
  ],
  agent: [
    { to: '/agent', label: 'Asosiy', icon: House, end: true },
    { to: '/agent/clients', label: 'Mijozlarim', icon: Users },
    { to: '/agent/commission', label: 'Komissiya', icon: DollarSign },
    { to: '/', label: 'Paketlar', icon: LayoutGrid, end: true },
  ],
  cashier: [
    { to: '/cashier', label: 'Kassa', icon: Wallet, end: true },
    { to: '/cashier/payment/new', label: 'Qabul qilish', icon: CirclePlus },
    { to: '/cashier/history', label: 'Tarix', icon: Clock },
    { to: '/cashier/report', label: 'Hisobot', icon: ChartNoAxesColumn },
  ],
  director: [
    { to: '/director', label: 'Asosiy', icon: House, end: true },
    { to: '/director/approvals', label: 'Tasdiqlash', icon: SquareCheck },
    { to: '/director/clients', label: 'Mijozlar', icon: Users },
    { to: '/director/report', label: 'Hisobot', icon: ChartNoAxesColumn },
  ],
}
