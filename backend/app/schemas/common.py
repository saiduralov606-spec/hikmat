from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import (
    BookingPaymentStatus,
    BookingStatus,
    ClientSource,
    CommissionStatus,
    CommissionType,
    Currency,
    DocumentStatus,
    DocumentType,
    Gender,
    GroupStatus,
    PaymentKind,
    PaymentMethod,
    PaymentStatus,
    RoomType,
    UserRole,
    VisaStatus,
)


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Auth ----------
class LoginIn(BaseModel):
    phone: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class StaffTokenOut(TokenOut):
    role: UserRole
    full_name: str


class RefreshIn(BaseModel):
    refresh_token: str


class TelegramAuthIn(BaseModel):
    init_data: str


class TelegramAuthOut(BaseModel):
    # "ok" — token berildi; "contact_required" — Mini App requestContact chaqirishi kerak
    status: str
    tokens: TokenOut | None = None


class TelegramContactIn(BaseModel):
    """Bot -> backend. Bot `contact.user_id == from_user.id` ni tekshirgandan keyingina yuboradi."""

    telegram_id: int
    phone: str
    full_name: str = ""
    referral_code: str | None = None


class StaffMeOut(ORM):
    id: int
    full_name: str
    phone: str
    role: UserRole
    # Ish xabarlari bot orqali keladimi (Telegram id o'zi panelga berilmaydi)
    telegram_linked: bool = False


class StaffTelegramLinkOut(BaseModel):
    url: str
    expires_in: int


class BotSeenIn(BaseModel):
    """Bot -> backend: shu Telegram akkaunt botga yozdi yoki tugma bosdi."""

    telegram_id: int
    first_name: str = Field(default="", max_length=256)
    username: str | None = Field(default=None, max_length=64)


class StaffTelegramIn(BaseModel):
    """Bot -> backend: /start st_<kod> bosgan Telegram akkaunt."""

    telegram_id: int
    code: str = Field(max_length=64)


# ---------- Packages / groups ----------
RoomPrices = dict[RoomType, Decimal]


def _check_prices(v: RoomPrices | None) -> RoomPrices | None:
    if v is not None and any(p <= 0 for p in v.values()):
        raise ValueError("Narx musbat bo'lishi kerak")
    return v


class PackageIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str | None = None
    hotel_makkah: str | None = None
    hotel_madinah: str | None = None
    nights_makkah: int = Field(0, ge=0)
    nights_madinah: int = Field(0, ge=0)
    includes: list[str] = []
    room_prices: RoomPrices = Field(min_length=1)
    currency: Currency = Currency.USD
    is_active: bool = True

    _prices = field_validator("room_prices")(_check_prices)


class PackageUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=200)
    description: str | None = None
    hotel_makkah: str | None = None
    hotel_madinah: str | None = None
    nights_makkah: int | None = Field(None, ge=0)
    nights_madinah: int | None = Field(None, ge=0)
    includes: list[str] | None = None
    room_prices: RoomPrices | None = None
    is_active: bool | None = None

    _prices = field_validator("room_prices")(_check_prices)


class PackageOut(ORM):
    id: int
    name: str
    description: str | None
    hotel_makkah: str | None
    hotel_madinah: str | None
    nights_makkah: int
    nights_madinah: int
    includes: list
    room_prices: dict
    currency: Currency
    photos: list
    is_active: bool


class GroupIn(BaseModel):
    package_id: int
    departure_date: date
    return_date: date
    flight_info: str | None = None
    total_seats: int = Field(gt=0, le=1000)
    room_prices: RoomPrices | None = None

    _prices = field_validator("room_prices")(_check_prices)


class GroupUpdate(BaseModel):
    departure_date: date | None = None
    return_date: date | None = None
    flight_info: str | None = None
    total_seats: int | None = Field(None, gt=0, le=1000)
    room_prices: RoomPrices | None = None
    status: GroupStatus | None = None

    _prices = field_validator("room_prices")(_check_prices)


class GroupOut(ORM):
    id: int
    package_id: int
    package_name: str
    # Amaldagi narxlar: guruhniki bo'lmasa paketniki
    prices: dict
    currency: str
    departure_date: date
    return_date: date
    flight_info: str | None
    total_seats: int
    reserved_seats: int
    free_seats: int
    room_prices: dict | None
    status: GroupStatus


class PublicGroupOut(BaseModel):
    id: int
    departure_date: date
    return_date: date
    free_seats: int
    room_prices: dict
    status: GroupStatus


class BookingRulesOut(BaseModel):
    hold_hours: int
    prepayment_mode: str  # "percent" yoki "per_passenger"
    prepayment_value: Decimal
    full_payment_days: int  # to'liq to'lov jo'nashdan necha kun oldin
    # Mini App'da dollar narx yonida "≈ 18,6 mln so'm" ko'rsatish uchun (panel → Sozlamalar → kurs)
    usd_rate: Decimal | None = None


class PaymentInfoOut(BaseModel):
    card_number: str | None
    card_holder: str | None
    bank_details: str | None
    note: str | None


class ContactsOut(BaseModel):
    phone: str | None  # birinchi raqam (eski Mini App versiyasi uchun)
    phones: list[str] = []
    address: str | None
    bot_username: str | None
    instagram: str | None = None
    telegram_channel: str | None = None
    telegram_channel_title: str | None = None
    note: str | None = None


class PublicPackageOut(BaseModel):
    id: int
    name: str
    description: str | None
    hotel_makkah: str | None
    hotel_madinah: str | None
    nights_makkah: int
    nights_madinah: int
    includes: list
    currency: Currency
    photos: list
    min_price: Decimal | None
    groups: list[PublicGroupOut] = []


# ---------- Clients ----------
class ClientIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    phone: str
    source: ClientSource = ClientSource.office
    notes: str | None = None


class ClientUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=2, max_length=200)
    phone: str | None = None
    notes: str | None = None


class ClientOut(ORM):
    id: int
    full_name: str
    phone: str | None
    agent_id: int | None
    source: ClientSource
    notes: str | None = None
    telegram_linked: bool = False
    consent_at: datetime | None
    created_at: datetime
    bookings_count: int = 0

    @classmethod
    def of(cls, c, bookings_count: int = 0) -> "ClientOut":
        out = cls.model_validate(c)
        out.telegram_linked = c.telegram_id is not None
        out.bookings_count = bookings_count
        return out


# ---------- Bookings ----------
class BookingCreateStaff(BaseModel):
    client_id: int
    group_id: int
    room_type: RoomType
    passengers_count: int = Field(gt=0, le=20)
    notes: str | None = Field(None, max_length=500)


class BookingCreateClient(BaseModel):
    group_id: int
    room_type: RoomType
    passengers_count: int = Field(gt=0, le=20)
    # Berilsa mijoz kartasidagi ism yangilanadi (Telegram'dagi ism pasportdagidek bo'lmasligi mumkin)
    full_name: str | None = Field(None, min_length=2, max_length=200)
    notes: str | None = Field(None, max_length=500)


class CancelIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class BookingOut(ORM):
    id: int
    code: str | None
    client_id: int
    group_id: int
    agent_id: int | None
    passengers_count: int
    room_type: RoomType
    total_price: Decimal
    paid_amount: Decimal
    balance: Decimal
    currency: Currency
    status: BookingStatus
    payment_status: BookingPaymentStatus
    hold_until: datetime | None
    payment_due_date: date
    cancel_reason: str | None
    notes: str | None = None
    created_at: datetime


class CancelOut(BaseModel):
    booking: BookingOut
    warnings: list[str]


# ---------- Payments ----------
class PaymentIn(BaseModel):
    amount: Decimal = Field(gt=0)
    currency: Currency
    method: PaymentMethod
    # Kurs: 1 USD = N so'm. To'lov va bron valyutasi bir xil bo'lsa kerak emas.
    usd_rate: Decimal | None = Field(None, gt=0)
    comment: str | None = None


class RefundIn(PaymentIn):
    refund_of: int | None = None
    comment: str = Field(min_length=3)


class RejectIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class PaymentOut(ORM):
    id: int
    booking_id: int
    kind: PaymentKind
    amount: Decimal
    currency: Currency
    usd_rate: Decimal | None
    booking_amount: Decimal
    method: PaymentMethod
    status: PaymentStatus
    received_by: int | None
    confirmed_by: int | None
    reject_reason: str | None
    comment: str | None
    created_at: datetime


class ClientPaymentOut(ORM):
    """Mijozga: faqat tasdiqlangan kirim va qaytarishlar, xodimlar izohisiz."""

    id: int
    kind: PaymentKind
    amount: Decimal
    currency: Currency
    booking_amount: Decimal
    method: PaymentMethod
    created_at: datetime
    confirmed_at: datetime | None


class ClientDocumentOut(ORM):
    id: int
    type: DocumentType
    status: DocumentStatus
    reject_reason: str | None
    created_at: datetime


class ClientPassengerOut(ORM):
    """Mijozga: pasport raqami va boshqa shaxsiy maydonlarsiz — faqat holat."""

    id: int
    full_name: str
    visa_status: VisaStatus
    documents: list[ClientDocumentOut] = []


class ClientPassengerIn(BaseModel):
    """Mijoz qo'shadigan yo'lovchi: pasport ma'lumotlarini menejer pasport rasmidan to'ldiradi."""

    full_name: str = Field(min_length=3, max_length=200)
    gender: Gender


class ClientBookingListItem(BookingOut):
    package_name: str
    departure_date: date
    return_date: date


class ClientBookingOut(ClientBookingListItem):
    """"Mening safarim": bron, safar, to'lovlar va yo'lovchilar hujjatlari holati."""

    nights_makkah: int
    nights_madinah: int
    flight_info: str | None
    required_documents: list[DocumentType] = []
    payments: list[ClientPaymentOut] = []
    passengers: list[ClientPassengerOut] = []


class BookingListItem(BookingOut):
    client_name: str
    client_phone: str | None
    package_name: str
    departure_date: date
    agent_name: str | None


class PaymentListItem(PaymentOut):
    booking_code: str | None
    booking_currency: Currency
    client_name: str
    received_by_name: str | None


class CommissionBrief(BaseModel):
    amount: Decimal
    status: str


class BookingDetail(BookingListItem):
    return_date: date
    group_status: GroupStatus
    payments: list[PaymentListItem]
    commission: CommissionBrief | None
    # YANGI bron uchun: tasdiqlanish uchun kerakli oldindan to'lov (jami, bron valyutasida)
    prepayment_required: Decimal | None = None


# ---------- Yo'lovchilar va hujjatlar ----------
class PassengerIn(BaseModel):
    full_name: str = Field(min_length=3, max_length=200)
    birth_date: date | None = None
    gender: Gender | None = None
    passport_number: str | None = Field(default=None, max_length=30)
    passport_expiry: date | None = None


class PassengerUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=3, max_length=200)
    birth_date: date | None = None
    gender: Gender | None = None
    passport_number: str | None = Field(default=None, max_length=30)
    passport_expiry: date | None = None
    # Faqat direktor va menejer
    visa_status: VisaStatus | None = None
    visa_number: str | None = Field(default=None, max_length=50)
    room_no: str | None = Field(default=None, max_length=20)


class DocumentOut(ORM):
    id: int
    type: DocumentType
    status: DocumentStatus
    reject_reason: str | None
    content_type: str
    size_bytes: int
    uploaded_by_client: bool
    created_at: datetime
    reviewed_at: datetime | None


class PassengerOut(ORM):
    id: int
    full_name: str
    birth_date: date | None
    gender: Gender | None
    passport_number: str | None
    passport_expiry: date | None
    passport_valid: bool | None = None
    visa_status: VisaStatus
    visa_number: str | None
    room_no: str | None
    documents: list[DocumentOut] = []


class BookingPassengersOut(BaseModel):
    passengers: list[PassengerOut]
    passengers_count: int
    departure_date: date
    # Pasport shu sanagacha amal qilishi kerak (ketish + 6 oy)
    passport_valid_until: date
    required_documents: list[DocumentType]
    # Viza bosqichiga o'tish uchun nima yetishmaydi
    missing: list[str]
    next_statuses: list[BookingStatus]


class ReviewIn(BaseModel):
    accept: bool
    reason: str | None = Field(default=None, max_length=500)


class FileLinkOut(BaseModel):
    url: str
    expires_in: int


class StatusIn(BaseModel):
    status: BookingStatus


class DocumentQueueItem(DocumentOut):
    passenger_id: int
    passenger_name: str
    # Menejer pasport rasmiga qarab shu yerning o'zida to'ldiradi (navbat faqat menejerga)
    birth_date: date | None
    gender: Gender | None
    passport_number: str | None
    passport_expiry: date | None
    passport_valid: bool | None
    booking_id: int
    booking_code: str | None
    client_name: str
    package_name: str
    departure_date: date


# ---------- Agentlar va komissiyalar ----------
class MoneyOut(BaseModel):
    currency: Currency
    amount: Decimal


def _check_commission(t: CommissionType | None, v: Decimal | None) -> None:
    if v is not None and v <= 0:
        raise ValueError("Komissiya musbat bo'lishi kerak")
    if t == CommissionType.percent and v is not None and v > 50:
        raise ValueError("Foiz 50 dan oshmasin")


class AgentIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    phone: str
    password: str = Field(min_length=8, max_length=100)
    commission_type: CommissionType
    commission_value: Decimal
    referral_code: str | None = Field(default=None, max_length=32)

    @model_validator(mode="after")
    def _check(self):
        _check_commission(self.commission_type, self.commission_value)
        return self


class AgentUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    phone: str | None = None
    password: str | None = Field(default=None, min_length=8, max_length=100)
    commission_type: CommissionType | None = None
    commission_value: Decimal | None = None
    is_active: bool | None = None


class AgentOut(BaseModel):
    id: int
    user_id: int
    full_name: str
    phone: str
    referral_code: str
    referral_link: str | None
    commission_type: CommissionType
    commission_value: Decimal
    is_active: bool
    clients_count: int = 0
    bookings_count: int = 0
    sales: list[MoneyOut] = []
    # Hisoblangan + tasdiqlangan, hali to'lanmagan
    commission_due: list[MoneyOut] = []
    commission_paid: list[MoneyOut] = []


class CommissionItem(BaseModel):
    id: int
    agent_id: int
    agent_name: str
    booking_id: int
    booking_code: str | None
    booking_status: BookingStatus
    booking_payment_status: BookingPaymentStatus
    client_name: str
    package_name: str
    departure_date: date
    amount: Decimal
    currency: Currency
    status: CommissionStatus
    created_at: datetime
    approved_at: datetime | None
    paid_at: datetime | None


class IdsIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)


class AgentHomeOut(BaseModel):
    """Agent bosh sahifasi: o'z referal havolasi va shu oydagi natijalari (Toshkent vaqti)."""

    agent: AgentOut
    new_clients_month: int
    month_bookings: int
    month_passengers: int
    month_sales: list[MoneyOut]
    month_paid: list[MoneyOut]


# ---------- Istoriyalar ----------
class StoryOut(ORM):
    id: int
    media_type: str
    file: str
    size_bytes: int
    caption: str | None
    package_id: int | None
    is_active: bool
    expires_at: datetime | None
    created_at: datetime
    likes_count: int = 0
    comments_count: int = 0


class StoryUpdate(BaseModel):
    caption: str | None = None
    package_id: int | None = None
    is_active: bool | None = None
    expires_hours: int | None = None


class PublicStoryOut(ORM):
    id: int
    media_type: str
    file: str
    caption: str | None
    package_id: int | None
    created_at: datetime
    # So'rovda haqiqiy Telegram initData bo'lsa — shu odam like bosganmi
    liked: bool = False


class StoryLikeIn(BaseModel):
    liked: bool


class StoryCommentIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class StoryReactionOut(BaseModel):
    id: int
    story_id: int
    story_file: str
    story_media_type: str
    telegram_id: int
    author_name: str
    username: str | None
    text: str | None = None
    created_at: datetime
    client_id: int | None
    client_name: str | None
    client_phone: str | None
