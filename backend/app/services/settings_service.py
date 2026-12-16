"""Panelda o'zgartiriladigan sozlamalar.

⚠️ Standart qiymatlar vaqtinchalik — boshliq bilan kelishiladi (rejadagi 18-bo'lim, 6 va 9-savollar).
"""

from dataclasses import asdict, dataclass
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AppSetting

BOOKING_KEY = "booking"


@dataclass(frozen=True)
class BookingSettings:
    hold_hours: int = 48  # joy necha soat band turadi
    prepayment_mode: str = "percent"  # "percent" yoki "per_passenger"
    prepayment_value: Decimal = Decimal("30")  # 30% yoki har yo'lovchiga summa
    full_payment_days: int = 30  # to'liq to'lov ketishdan necha kun oldin

    def prepayment_required(self, total_price: Decimal, passengers: int) -> Decimal:
        if self.prepayment_mode == "per_passenger":
            return min(self.prepayment_value * passengers, total_price)
        return (total_price * self.prepayment_value / 100).quantize(Decimal("0.01"))


async def get_booking_settings(session: AsyncSession) -> BookingSettings:
    row = await session.get(AppSetting, BOOKING_KEY)
    if row is None:
        return BookingSettings()
    v = row.value
    d = BookingSettings()
    return BookingSettings(
        hold_hours=int(v.get("hold_hours", d.hold_hours)),
        prepayment_mode=v.get("prepayment_mode", d.prepayment_mode),
        prepayment_value=Decimal(str(v.get("prepayment_value", d.prepayment_value))),
        full_payment_days=int(v.get("full_payment_days", d.full_payment_days)),
    )


async def save_booking_settings(session: AsyncSession, cfg: BookingSettings) -> None:
    value = {k: (str(v) if isinstance(v, Decimal) else v) for k, v in asdict(cfg).items()}
    row = await session.get(AppSetting, BOOKING_KEY)
    if row is None:
        session.add(AppSetting(key=BOOKING_KEY, value=value))
    else:
        row.value = value


FINANCE_KEY = "finance"


async def get_usd_rate(session: AsyncSession) -> Decimal | None:
    """Kassir formasida oldindan qo'yiladigan kurs (1 USD = N so'm). Har to'lovda baribir o'zgartirsa bo'ladi."""
    row = await session.get(AppSetting, FINANCE_KEY)
    if row is None or not row.value.get("usd_rate"):
        return None
    return Decimal(str(row.value["usd_rate"]))


async def save_usd_rate(session: AsyncSession, rate: Decimal | None) -> None:
    value = {"usd_rate": str(rate) if rate is not None else None}
    row = await session.get(AppSetting, FINANCE_KEY)
    if row is None:
        session.add(AppSetting(key=FINANCE_KEY, value=value))
    else:
        row.value = value


# ---------- Aloqa (Mini App "Yordam" sahifasi) ----------
CONTACTS_KEY = "contacts"


@dataclass(frozen=True)
class ContactSettings:
    """Mini App "Biz bilan bog'laning" bloki. Direktor panelda (Sozlamalar) o'zgartiradi."""

    phones: tuple[str, ...] = ("+998 93 655 09 23", "+998 94 406 50 70")
    instagram: str = "saidmuborak"  # @ siz
    telegram_channel: str = ""  # kanal username'i, @ siz (bo'sh — ko'rsatilmaydi)
    telegram_channel_title: str = "Hikmat Travel yangiliklari"
    address: str = ""
    note: str = "Qalbingizdagi eng go'zal niyatlar ijobat bo'lsin."


async def get_contact_settings(session: AsyncSession) -> ContactSettings:
    row = await session.get(AppSetting, CONTACTS_KEY)
    d = ContactSettings()
    if row is None:
        return d
    v = row.value
    return ContactSettings(
        phones=tuple(v.get("phones", d.phones)),
        instagram=v.get("instagram", d.instagram),
        telegram_channel=v.get("telegram_channel", d.telegram_channel),
        telegram_channel_title=v.get("telegram_channel_title", d.telegram_channel_title),
        address=v.get("address", d.address),
        note=v.get("note", d.note),
    )


async def save_contact_settings(session: AsyncSession, cfg: ContactSettings) -> None:
    value = {**asdict(cfg), "phones": list(cfg.phones)}
    row = await session.get(AppSetting, CONTACTS_KEY)
    if row is None:
        session.add(AppSetting(key=CONTACTS_KEY, value=value))
    else:
        row.value = value


# ---------- To'lov rekvizitlari (Mini App: bron qilingach, "Mening safarim") ----------
PAYMENT_KEY = "payment_info"


@dataclass(frozen=True)
class PaymentInfo:
    """Mijoz oldindan to'lovni qayerga qiladi. Bo'sh bo'lsa Mini App'da ko'rsatilmaydi."""

    card_number: str = ""
    card_holder: str = ""
    bank_details: str = ""  # bank rekvizitlari (yuridik shaxslar uchun), erkin matn
    note: str = ""  # masalan: "To'lov chekini botga yuboring"

    def is_empty(self) -> bool:
        return not (self.card_number or self.bank_details)


async def get_payment_info(session: AsyncSession) -> PaymentInfo:
    row = await session.get(AppSetting, PAYMENT_KEY)
    if row is None:
        return PaymentInfo()
    v = row.value
    return PaymentInfo(**{k: str(v.get(k, "")) for k in ("card_number", "card_holder", "bank_details", "note")})


async def save_payment_info(session: AsyncSession, info: PaymentInfo) -> None:
    row = await session.get(AppSetting, PAYMENT_KEY)
    if row is None:
        session.add(AppSetting(key=PAYMENT_KEY, value=asdict(info)))
    else:
        row.value = asdict(info)
