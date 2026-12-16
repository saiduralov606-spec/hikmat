"""Testlar uchun ma'lumot yaratish yordamchilari."""

import hashlib
import hmac
import json
import time
from datetime import date, timedelta
from decimal import Decimal
from urllib.parse import urlencode

from app.core.security import TokenType, create_token, hash_password
from app.models import Agent, Client, Group, Package, User
from app.models.enums import ClientSource, CommissionType, Currency, UserRole

PASSWORD = "parol12345"
# Testlarda hash bir marta hisoblanadi (bcrypt sekin)
_HASH = hash_password(PASSWORD)

_phone_counter = 0


def _next_phone() -> str:
    global _phone_counter
    _phone_counter += 1
    return f"+99890{_phone_counter:07d}"


async def make_user(session, role: UserRole = UserRole.director, phone: str | None = None) -> User:
    user = User(full_name=f"{role.value} test", phone=phone or _next_phone(), role=role,
                password_hash=_HASH)
    session.add(user)
    await session.flush()
    return user


async def make_agent(session, *, percent: Decimal | None = Decimal("5"),
                     fixed: Decimal | None = None, code: str | None = None) -> User:
    user = await make_user(session, UserRole.agent)
    agent = Agent(
        user_id=user.id,
        referral_code=code or f"code{user.id}",
        commission_type=CommissionType.fixed if fixed is not None else CommissionType.percent,
        commission_value=fixed if fixed is not None else percent,
    )
    session.add(agent)
    await session.flush()
    await session.refresh(user, ["agent"])
    return user


async def make_client(session, *, agent_id: int | None = None, phone: str | None = None,
                      telegram_id: int | None = None, consent: bool = False) -> Client:
    from datetime import UTC, datetime

    from app.api.me import CURRENT_CONSENT_VERSION

    client = Client(
        full_name="Karim aka", phone=phone or _next_phone(), agent_id=agent_id,
        telegram_id=telegram_id,
        source=ClientSource.agent if agent_id else ClientSource.office,
        consent_at=datetime.now(UTC) if consent else None,
        consent_version=CURRENT_CONSENT_VERSION if consent else None,
    )
    session.add(client)
    await session.flush()
    return client


async def make_group(session, *, seats: int = 45, prices: dict | None = None,
                     days_ahead: int = 90, currency: Currency = Currency.USD) -> Group:
    package = Package(
        name="Standart 14 kun", nights_makkah=7, nights_madinah=7, currency=currency,
        room_prices=prices or {"quad": "1450", "triple": "1550", "double": "1750"},
    )
    session.add(package)
    await session.flush()
    dep = date.today() + timedelta(days=days_ahead)
    group = Group(package_id=package.id, departure_date=dep, return_date=dep + timedelta(days=14),
                  total_seats=seats)
    session.add(group)
    await session.flush()
    return group


def staff_headers(user: User) -> dict:
    token = create_token(user.id, TokenType.staff, extra={"role": user.role.value})
    return {"Authorization": f"Bearer {token}"}


def client_headers(client: Client) -> dict:
    return {"Authorization": f"Bearer {create_token(client.id, TokenType.client)}"}


def make_init_data(bot_token: str, user_id: int, *, auth_date: int | None = None,
                   start_param: str | None = None) -> str:
    """Telegram imzolagandek initData satri."""
    fields = {
        "auth_date": str(auth_date or int(time.time())),
        "query_id": "AAH-test",
        "user": json.dumps({"id": user_id, "first_name": "Karim"}, separators=(",", ":")),
    }
    if start_param:
        fields["start_param"] = start_param
    dcs = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, dcs.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)
