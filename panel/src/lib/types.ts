export type Booking = {
  id: number
  code: string | null
  client_id: number
  group_id: number
  agent_id: number | null
  passengers_count: number
  room_type: string
  total_price: string
  paid_amount: string
  balance: string
  currency: string
  status: string
  payment_status: string
  hold_until: string | null
  payment_due_date: string
  cancel_reason: string | null
  notes: string | null
  created_at: string
  client_name: string
  client_phone: string | null
  package_name: string
  departure_date: string
  agent_name: string | null
}

export type Payment = {
  id: number
  booking_id: number
  kind: 'payment' | 'refund'
  amount: string
  currency: string
  usd_rate: string | null
  booking_amount: string
  method: string
  status: 'pending' | 'confirmed' | 'rejected'
  received_by: number | null
  confirmed_by: number | null
  reject_reason: string | null
  comment: string | null
  created_at: string
  booking_code: string | null
  booking_currency: string
  client_name: string
  received_by_name: string | null
}

export type BookingDetail = Booking & {
  return_date: string
  group_status: string
  payments: Payment[]
  commission: { amount: string; status: string } | null
  prepayment_required: string | null
}

export type Group = {
  id: number
  package_id: number
  package_name: string
  prices: Record<string, string>
  currency: string
  departure_date: string
  return_date: string
  total_seats: number
  reserved_seats: number
  free_seats: number
  status: string
  flight_info: string | null
  room_prices: Record<string, string> | null
}

export type Client = {
  id: number
  full_name: string
  phone: string | null
  agent_id: number | null
  source: string
  notes: string | null
  telegram_linked: boolean
  consent_at: string | null
  created_at: string
  bookings_count: number
}

export type Package = {
  id: number
  name: string
  description: string | null
  hotel_makkah: string | null
  hotel_madinah: string | null
  nights_makkah: number
  nights_madinah: number
  includes: string[]
  room_prices: Record<string, string>
  currency: string
  photos: string[]
  is_active: boolean
}

export type DocItem = {
  id: number
  type: string
  status: 'pending' | 'accepted' | 'rejected'
  reject_reason: string | null
  content_type: string
  size_bytes: number
  uploaded_by_client: boolean
  created_at: string
  reviewed_at: string | null
}

export type Passenger = {
  id: number
  full_name: string
  birth_date: string | null
  gender: 'male' | 'female' | null
  passport_number: string | null
  passport_expiry: string | null
  passport_valid: boolean | null
  visa_status: string
  visa_number: string | null
  room_no: string | null
  documents: DocItem[]
}

export type BookingPassengers = {
  passengers: Passenger[]
  passengers_count: number
  departure_date: string
  passport_valid_until: string
  required_documents: string[]
  missing: string[]
  next_statuses: string[]
}

export type QueueItem = DocItem & {
  passenger_id: number
  passenger_name: string
  birth_date: string | null
  gender: 'male' | 'female' | null
  passport_number: string | null
  passport_expiry: string | null
  passport_valid: boolean | null
  booking_id: number
  booking_code: string | null
  client_name: string
  package_name: string
  departure_date: string
}

export type Money = { currency: string; amount: string }

export type Agent = {
  id: number
  user_id: number
  full_name: string
  phone: string
  referral_code: string
  referral_link: string | null
  commission_type: 'percent' | 'fixed'
  commission_value: string
  is_active: boolean
  clients_count: number
  bookings_count: number
  sales: Money[]
  commission_due: Money[]
  commission_paid: Money[]
}

/** GET /agents/me — agent bosh sahifasi */
export type AgentHome = {
  agent: Agent
  new_clients_month: number
  month_bookings: number
  month_passengers: number
  month_sales: Money[]
  month_paid: Money[]
}

export type Commission = {
  id: number
  agent_id: number
  agent_name: string
  booking_id: number
  booking_code: string | null
  booking_status: string
  booking_payment_status: string
  client_name: string
  package_name: string
  departure_date: string
  amount: string
  currency: string
  status: 'calculated' | 'approved' | 'paid' | 'cancelled'
  created_at: string
  approved_at: string | null
  paid_at: string | null
}

export type Settings = {
  hold_hours: number
  prepayment_mode: 'percent' | 'per_passenger'
  prepayment_value: string
  full_payment_days: number
  usd_rate: string | null
}

export type Staff = {
  id: number
  full_name: string
  phone: string
  role: 'director' | 'manager' | 'cashier'
  is_active: boolean
  locked: boolean
}

export type Story = {
  id: number
  media_type: 'image' | 'video'
  file: string
  size_bytes: number
  caption: string | null
  package_id: number | null
  is_active: boolean
  expires_at: string | null
  created_at: string
  likes_count: number
  comments_count: number
}

export type StoryReaction = {
  id: number
  story_id: number
  story_file: string
  story_media_type: 'image' | 'video'
  telegram_id: number
  author_name: string
  username: string | null
  text: string | null
  created_at: string
  client_id: number | null
  client_name: string | null
  client_phone: string | null
}
