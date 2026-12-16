"""Xodim va agentni Telegram'ga ulash: ish xabarlari (yangi bron, tasdiq kutayotgan to'lov,
kunlik hisobot) bot orqali keladi.

Jarayon: xodim panelda "Telegram'ni ulash" bosadi -> backend qisqa muddatli imzolangan kod beradi ->
t.me/<bot>?start=st_<kod> ochiladi -> bot kodni Telegram id bilan birga /internal/staff-telegram ga
yuboradi -> shu yerda tekshirilib, `users.telegram_id` yoziladi.

Kod bazada saqlanmaydi: `st_<user_id>_<muddat>_<imzo>`, imzo JWT siri bilan HMAC. Telegram start
parametri 64 belgigacha bo'ladi, JWT sig'maydi. Kodni ikkinchi marta ishlatib bo'lmaydi: akkaunt
allaqachon ulangan bo'lsa, avval panelda uziladi.
"""

import hashlib
import hmac
import time
from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.audit import audit
from app.models import User
from app.services.errors import ServiceError

PREFIX = "st_"
LINK_TTL_SECONDS = 10 * 60
_SIG_LEN = 20  # 80 bit — 10 daqiqalik kod uchun yetarli


class LinkResult(StrEnum):
    linked = "linked"
    already = "already"  # shu Telegram allaqachon shu akkauntga ulangan
    expired = "expired"
    invalid = "invalid"
    busy = "busy"  # akkauntga boshqa Telegram ulangan — avval panelda uzish kerak
    taken = "taken"  # bu Telegram boshqa xodimga ulangan


def _sign(user_id: int, exp: int) -> str:
    key = get_settings().jwt_secret.encode()
    msg = f"staff-telegram:{user_id}:{exp}".encode()
    return hmac.new(key, msg, hashlib.sha256).hexdigest()[:_SIG_LEN]


def _b36(n: int) -> str:
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    out = ""
    while n:
        n, r = divmod(n, 36)
        out = digits[r] + out
    return out or "0"


def make_code(user_id: int, now: float | None = None) -> str:
    exp = int(now if now is not None else time.time()) + LINK_TTL_SECONDS
    return f"{PREFIX}{user_id}_{_b36(exp)}_{_sign(user_id, exp)}"


@dataclass
class LinkInfo:
    url: str
    expires_in: int


def link_url(user: User) -> LinkInfo:
    username = get_settings().bot_username.lstrip("@")
    if not username:
        raise ServiceError("Bot sozlanmagan (BOT_USERNAME). Administratorga murojaat qiling.")
    return LinkInfo(url=f"https://t.me/{username}?start={make_code(user.id)}", expires_in=LINK_TTL_SECONDS)


def _parse(code: str, now: float) -> tuple[int | None, LinkResult | None]:
    if not code.startswith(PREFIX):
        return None, LinkResult.invalid
    parts = code[len(PREFIX):].split("_")
    if len(parts) != 3 or not parts[0].isdigit():
        return None, LinkResult.invalid
    try:
        user_id, exp = int(parts[0]), int(parts[1], 36)
    except ValueError:
        return None, LinkResult.invalid
    if not hmac.compare_digest(parts[2], _sign(user_id, exp)):
        return None, LinkResult.invalid
    if exp < now:
        return None, LinkResult.expired
    return user_id, None


@dataclass
class Linked:
    result: LinkResult
    user: User | None = None


async def link(session: AsyncSession, telegram_id: int, code: str, now: float | None = None) -> Linked:
    user_id, error = _parse(code, now if now is not None else time.time())
    if error:
        return Linked(error)
    user = (
        await session.execute(select(User).where(User.id == user_id).with_for_update())
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        return Linked(LinkResult.invalid)
    if user.telegram_id == telegram_id:
        return Linked(LinkResult.already, user)
    if user.telegram_id is not None:
        return Linked(LinkResult.busy, user)
    other = (
        await session.execute(select(User.id).where(User.telegram_id == telegram_id))
    ).scalar_one_or_none()
    if other is not None:
        return Linked(LinkResult.taken, user)
    user.telegram_id = telegram_id
    audit(session, action="user.telegram_link", entity="user", entity_id=user.id, user_id=user.id,
          new={"telegram_id": telegram_id})
    return Linked(LinkResult.linked, user)


async def unlink(session: AsyncSession, user: User) -> None:
    if user.telegram_id is None:
        return
    audit(session, action="user.telegram_unlink", entity="user", entity_id=user.id, user_id=user.id,
          old={"telegram_id": user.telegram_id})
    user.telegram_id = None
