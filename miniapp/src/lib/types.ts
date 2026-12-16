/** Backend javoblari (backend/app/schemas/common.py). Pul summalari JSON'da satr bo'lib keladi. */

export type Currency = 'USD' | 'UZS'
export type RoomType = 'quad' | 'triple' | 'double'

export type PublicGroup = {
  id: number
  departure_date: string
  return_date: string
  free_seats: number
  room_prices: Partial<Record<RoomType, string>>
  status: 'open' | 'full'
}

export type PublicPackage = {
  id: number
  name: string
  description: string | null
  hotel_makkah: string | null
  hotel_madinah: string | null
  nights_makkah: number
  nights_madinah: number
  includes: string[]
  currency: Currency
  photos: string[]
  min_price: string | null
  groups: PublicGroup[]
}

export type Me = {
  id: number
  full_name: string
  phone: string | null
  consent_required: boolean
  consent_version: string
  consent_text: string
}

export type BookingRules = {
  hold_hours: number
  prepayment_mode: 'percent' | 'per_passenger'
  prepayment_value: string
  full_payment_days: number
  /** 1 USD necha so'm (panel → Sozlamalar). Kiritilmagan bo'lsa null. */
  usd_rate?: string | null
}

/** To'lov rekvizitlari (panel → Sozlamalar → To'lov). Kiritilmagan bo'lsa null. */
export type PaymentInfo = {
  card_number: string | null
  card_holder: string | null
  bank_details: string | null
  note: string | null
}

export type Contacts = {
  phone: string | null
  phones?: string[]
  address: string | null
  bot_username: string | null
  instagram?: string | null
  telegram_channel?: string | null
  telegram_channel_title?: string | null
  note?: string | null
}

export type Booking = {
  id: number
  code: string | null
  group_id: number
  passengers_count: number
  room_type: RoomType
  total_price: string
  paid_amount: string
  balance: string
  currency: Currency
  status: string
  payment_status: string
  hold_until: string | null
  payment_due_date: string
  cancel_reason: string | null
  notes: string | null
  created_at: string
}

export type BookingListItem = Booking & {
  package_name: string
  departure_date: string
  return_date: string
}

export type DocumentType = 'passport' | 'photo' | 'vaccine' | 'visa' | 'ticket' | 'other'

export type ClientDocument = {
  id: number
  type: DocumentType
  status: 'pending' | 'accepted' | 'rejected'
  reject_reason: string | null
  created_at: string
}

export type ClientPassenger = {
  id: number
  full_name: string
  visa_status: 'not_started' | 'submitted' | 'issued' | 'rejected'
  documents: ClientDocument[]
}

export type ClientPayment = {
  id: number
  kind: 'payment' | 'refund'
  amount: string
  currency: Currency
  booking_amount: string
  method: 'cash' | 'card' | 'transfer' | 'click' | 'payme'
  created_at: string
  confirmed_at: string | null
}

export type Trip = BookingListItem & {
  nights_makkah: number
  nights_madinah: number
  flight_info: string | null
  required_documents: DocumentType[]
  payments: ClientPayment[]
  passengers: ClientPassenger[]
}
