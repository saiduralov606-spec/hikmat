/** Backend qiymatlarining o'zbekcha nomlari. */

export const BOOKING_STATUS: Record<string, string> = {
  new: 'Yangi',
  confirmed: 'Tasdiqlandi',
  documents: 'Hujjatlar',
  visa_processing: 'Viza jarayonida',
  visa_ready: 'Viza tayyor',
  ticket_ready: 'Chipta tayyor',
  traveling: 'Safarda',
  completed: 'Yakunlandi',
  cancelled: 'Bekor qilingan',
}

export const PAYMENT_STATUS: Record<string, string> = {
  unpaid: "To'lanmagan",
  partial: "Qisman to'langan",
  paid: "To'liq to'langan",
}

export const PAYMENT_RECORD_STATUS: Record<string, string> = {
  pending: 'Tasdiq kutilmoqda',
  confirmed: 'Tasdiqlangan',
  rejected: 'Rad etilgan',
}

export const PAYMENT_METHOD: Record<string, string> = {
  cash: 'Naqd',
  card: 'Karta',
  transfer: "O'tkazma",
  click: 'Click',
  payme: 'Payme',
}

export const ROOM_TYPE: Record<string, string> = {
  quad: '4 kishilik',
  triple: '3 kishilik',
  double: '2 kishilik',
}

export const ROOM_ORDER = ['quad', 'triple', 'double']

export const GROUP_STATUS: Record<string, string> = {
  open: 'Ochiq',
  full: "To'ldi",
  closed: 'Yopiq',
  departed: 'Ketdi',
  finished: 'Qaytdi',
}

export const CLIENT_SOURCE: Record<string, string> = {
  bot: 'Telegram bot',
  agent: 'Agent',
  office: 'Ofis',
  instagram: 'Instagram',
  other: 'Boshqa',
}

export const DOC_TYPE: Record<string, string> = {
  passport: 'Pasport',
  photo: 'Rasm (3×4)',
  vaccine: 'Emlash sertifikati',
  visa: 'Viza',
  ticket: 'Chipta',
  other: 'Boshqa',
}

export const DOC_STATUS: Record<string, string> = {
  pending: 'Tekshirilmoqda',
  accepted: 'Qabul qilindi',
  rejected: 'Rad etildi',
}

export const VISA_STATUS: Record<string, string> = {
  not_started: 'Topshirilmagan',
  submitted: 'Topshirildi',
  issued: 'Berildi',
  rejected: 'Rad etildi',
}

export const GENDER: Record<string, string> = {
  male: 'Erkak',
  female: 'Ayol',
}

/** Bosqichga o'tkazish tugmasi matni */
export const STATUS_ACTION: Record<string, string> = {
  documents: "Hujjat yig'ishni boshlash",
  visa_processing: "Viza jarayoniga o'tkazish",
  visa_ready: 'Viza tayyor',
  ticket_ready: 'Chipta tayyor',
}

export const COMMISSION_STATUS: Record<string, string> = {
  calculated: 'hisoblangan',
  approved: 'tasdiqlangan',
  paid: "to'langan",
  cancelled: 'bekor qilingan',
}

export const COMMISSION_TITLE: Record<string, string> = {
  calculated: 'Tasdiq kutmoqda',
  approved: "To'lash kerak",
  paid: "To'langan",
  cancelled: 'Bekor qilingan',
}

export const ROLE: Record<string, string> = {
  director: 'Direktor',
  manager: 'Menejer',
  cashier: 'Kassir',
  agent: 'Agent',
}
