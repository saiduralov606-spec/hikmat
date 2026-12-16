"""Sozlamalar (bron qoidalari, kurs) va xodimlar. O'zgartirish — faqat direktor."""

import re
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.core.audit import audit
from app.core.permissions import SessionDep, StaffDep, require_roles
from app.core.phone import InvalidPhone, normalize_phone
from app.core.security import hash_password
from app.models import User
from app.models.enums import UserRole
from app.services.settings_service import (
    BookingSettings,
    ContactSettings,
    PaymentInfo,
    get_booking_settings,
    get_payment_info,
    save_payment_info,
    get_contact_settings,
    save_contact_settings,
    get_usd_rate,
    save_booking_settings,
    save_usd_rate,
)

router = APIRouter(tags=["settings"])

Director = Annotated[User, Depends(require_roles(UserRole.director))]
STAFF_ROLES = (UserRole.director, UserRole.manager, UserRole.cashier)


class SettingsOut(BaseModel):
    hold_hours: int
    prepayment_mode: Literal["percent", "per_passenger"]
    prepayment_value: Decimal
    full_payment_days: int
    usd_rate: Decimal | None


class SettingsIn(BaseModel):
    hold_hours: int = Field(ge=1, le=336)  # 2 haftagacha
    prepayment_mode: Literal["percent", "per_passenger"]
    prepayment_value: Decimal = Field(ge=0)
    full_payment_days: int = Field(ge=0, le=180)
    usd_rate: Decimal | None = Field(default=None, gt=0)


async def _out(session) -> SettingsOut:
    cfg = await get_booking_settings(session)
    return SettingsOut(
        hold_hours=cfg.hold_hours,
        prepayment_mode=cfg.prepayment_mode,  # type: ignore[arg-type]
        prepayment_value=cfg.prepayment_value,
        full_payment_days=cfg.full_payment_days,
        usd_rate=await get_usd_rate(session),
    )


@router.get("/settings", response_model=SettingsOut)
async def read_settings(session: SessionDep, _: StaffDep):
    """Hamma xodim o'qiydi: kassir formasida kurs, agentga oldindan to'lov qoidasi kerak."""
    return await _out(session)


@router.put("/settings", response_model=SettingsOut)
async def update_settings(data: SettingsIn, session: SessionDep, user: Director):
    if data.prepayment_mode == "percent" and data.prepayment_value > 100:
        raise HTTPException(400, "Foiz 100 dan oshmaydi")
    old = (await _out(session)).model_dump()
    await save_booking_settings(session, BookingSettings(
        hold_hours=data.hold_hours,
        prepayment_mode=data.prepayment_mode,
        prepayment_value=data.prepayment_value,
        full_payment_days=data.full_payment_days,
    ))
    await save_usd_rate(session, data.usd_rate)
    audit(session, action="settings.update", entity="settings", entity_id=None, user_id=user.id,
          old=old, new=data.model_dump())
    await session.commit()
    return await _out(session)


# ---------- Aloqa (Mini App "Yordam") ----------
class ContactSettingsIO(BaseModel):
    phones: list[str] = Field(default_factory=list, max_length=4)
    instagram: str = Field(default="", max_length=120)
    telegram_channel: str = Field(default="", max_length=120)
    telegram_channel_title: str = Field(default="", max_length=64)
    address: str = Field(default="", max_length=200)
    note: str = Field(default="", max_length=200)


_USERNAME = re.compile(r"^[A-Za-z0-9._]{1,32}$")


def _username(raw: str, hosts: tuple[str, ...], label: str) -> str:
    """'@nom', 'nom' yoki to'liq havola (instagram.com/nom, t.me/nom) — faqat nomi saqlanadi."""
    v = raw.strip()
    for h in hosts:
        v = re.sub(rf"^(https?://)?(www\.)?{re.escape(h)}/", "", v, flags=re.IGNORECASE)
    v = v.split("?")[0].strip("/").lstrip("@")
    if v and not _USERNAME.fullmatch(v):
        raise HTTPException(400, f"{label} nomi noto'g'ri: faqat lotin harflari, raqam, nuqta va _")
    return v


def _contacts_out(c: ContactSettings) -> ContactSettingsIO:
    return ContactSettingsIO(phones=list(c.phones), instagram=c.instagram, telegram_channel=c.telegram_channel,
                             telegram_channel_title=c.telegram_channel_title, address=c.address, note=c.note)


@router.get("/settings/contacts", response_model=ContactSettingsIO)
async def read_contacts(session: SessionDep, _: StaffDep):
    return _contacts_out(await get_contact_settings(session))


@router.put("/settings/contacts", response_model=ContactSettingsIO)
async def update_contacts(data: ContactSettingsIO, session: SessionDep, user: Director):
    phones = []
    for p in data.phones:
        if not p.strip():
            continue
        digits = re.sub(r"\D", "", p)
        if not 9 <= len(digits) <= 15:
            raise HTTPException(400, f"Telefon raqami noto'g'ri: {p}")
        if len(digits) == 9:  # 93 655 09 23 -> +998 93 655 09 23
            digits = "998" + digits
        d = digits
        phones.append(f"+{d[:3]} {d[3:5]} {d[5:8]} {d[8:10]} {d[10:]}".strip() if d.startswith("998") and len(d) == 12 else f"+{d}")
    cfg = ContactSettings(
        phones=tuple(phones),
        instagram=_username(data.instagram, ("instagram.com",), "Instagram"),
        telegram_channel=_username(data.telegram_channel, ("t.me", "telegram.me"), "Telegram kanal"),
        telegram_channel_title=data.telegram_channel_title.strip(),
        address=data.address.strip(),
        note=data.note.strip(),
    )
    old = _contacts_out(await get_contact_settings(session)).model_dump()
    await save_contact_settings(session, cfg)
    audit(session, action="settings.contacts", entity="settings", entity_id=None, user_id=user.id,
          old=old, new=_contacts_out(cfg).model_dump())
    await session.commit()
    return _contacts_out(cfg)


# ---------- To'lov rekvizitlari ----------
class PaymentInfoIO(BaseModel):
    card_number: str = Field(default="", max_length=40)
    card_holder: str = Field(default="", max_length=120)
    bank_details: str = Field(default="", max_length=1000)
    note: str = Field(default="", max_length=300)


@router.get("/settings/payment-info", response_model=PaymentInfoIO)
async def read_payment_info(session: SessionDep, _: StaffDep):
    info = await get_payment_info(session)
    return PaymentInfoIO(**info.__dict__)


@router.put("/settings/payment-info", response_model=PaymentInfoIO)
async def update_payment_info(data: PaymentInfoIO, session: SessionDep, user: Director):
    card = re.sub(r"\D", "", data.card_number)
    if card and not 16 <= len(card) <= 19:
        raise HTTPException(400, "Karta raqami 16 xonali bo'lishi kerak")
    info = PaymentInfo(
        card_number=" ".join(card[i:i + 4] for i in range(0, len(card), 4)),
        card_holder=data.card_holder.strip(),
        bank_details=data.bank_details.strip(),
        note=data.note.strip(),
    )
    old = (await get_payment_info(session)).__dict__
    await save_payment_info(session, info)
    audit(session, action="settings.payment_info", entity="settings", entity_id=None, user_id=user.id,
          old=old, new=info.__dict__)
    await session.commit()
    return PaymentInfoIO(**info.__dict__)


# ---------- Xodimlar ----------
class StaffOut(BaseModel):
    id: int
    full_name: str
    phone: str
    role: UserRole
    is_active: bool
    locked: bool


class StaffIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    phone: str
    role: UserRole
    password: str = Field(min_length=8, max_length=100)


class StaffUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    phone: str | None = None
    role: UserRole | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=100)


def _staff_out(u: User) -> StaffOut:
    return StaffOut(id=u.id, full_name=u.full_name, phone=u.phone, role=u.role, is_active=u.is_active,
                    locked=bool(u.locked_until and u.locked_until > datetime.now(UTC)))


def _phone(raw: str) -> str:
    try:
        return normalize_phone(raw)
    except InvalidPhone as e:
        raise HTTPException(400, str(e)) from None


async def _phone_taken(session, phone: str, except_id: int | None = None) -> bool:
    q = select(User.id).where(User.phone == phone)
    if except_id is not None:
        q = q.where(User.id != except_id)
    return (await session.execute(q)).first() is not None


@router.get("/users", response_model=list[StaffOut])
async def list_staff(session: SessionDep, _: Director):
    """Xodimlar (agentlar alohida — /agents)."""
    rows = await session.execute(select(User).where(User.role.in_(STAFF_ROLES)).order_by(User.id))
    return [_staff_out(u) for u in rows.scalars()]


@router.post("/users", response_model=StaffOut, status_code=201)
async def create_staff(data: StaffIn, session: SessionDep, user: Director):
    if data.role not in STAFF_ROLES:
        raise HTTPException(400, "Agent 'Agentlar' bo'limida qo'shiladi")
    phone = _phone(data.phone)
    if await _phone_taken(session, phone):
        raise HTTPException(409, "Bu telefon raqami bilan foydalanuvchi bor")
    u = User(full_name=data.full_name.strip(), phone=phone, role=data.role,
             password_hash=hash_password(data.password))
    session.add(u)
    await session.flush()
    audit(session, action="user.create", entity="user", entity_id=u.id, user_id=user.id,
          new={"full_name": u.full_name, "role": u.role})
    await session.commit()
    return _staff_out(u)


@router.patch("/users/{user_id}", response_model=StaffOut)
async def update_staff(user_id: int, data: StaffUpdate, session: SessionDep, user: Director):
    u = await session.get(User, user_id)
    if u is None or u.role not in STAFF_ROLES:
        raise HTTPException(404, "Xodim topilmadi")
    changes = data.model_dump(exclude_unset=True)
    if "role" in changes and changes["role"] not in STAFF_ROLES:
        raise HTTPException(400, "Xodimni agentga aylantirib bo'lmaydi")

    demoting = changes.get("role") not in (None, UserRole.director) or changes.get("is_active") is False
    if u.role == UserRole.director and demoting:
        if u.id == user.id:
            raise HTTPException(400, "O'zingizni o'chira yoki rolingizni o'zgartira olmaysiz")
        others = await session.scalar(
            select(func.count()).select_from(User)
            .where(User.role == UserRole.director, User.is_active.is_(True), User.id != u.id)
        )
        if not others:
            raise HTTPException(400, "Kamida bitta faol direktor qolishi kerak")

    old = {"role": u.role, "is_active": u.is_active, "phone": u.phone}
    if changes.get("full_name"):
        u.full_name = changes["full_name"].strip()
    if changes.get("phone"):
        phone = _phone(changes["phone"])
        if await _phone_taken(session, phone, u.id):
            raise HTTPException(409, "Bu telefon raqami bilan foydalanuvchi bor")
        u.phone = phone
    if changes.get("role"):
        u.role = changes["role"]
    if changes.get("is_active") is not None:
        u.is_active = changes["is_active"]
    if changes.get("password"):
        u.password_hash = hash_password(changes["password"])
        u.failed_logins = 0
        u.locked_until = None  # parol almashtirilsa blok ham ochiladi
    audit(session, action="user.update", entity="user", entity_id=u.id, user_id=user.id, old=old,
          new={"role": u.role, "is_active": u.is_active, "phone": u.phone,
               **({"password": "changed"} if changes.get("password") else {})})
    await session.commit()
    return _staff_out(u)
