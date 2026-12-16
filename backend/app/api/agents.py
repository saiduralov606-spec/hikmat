"""Agentlar (faqat direktor) va komissiyalar (direktor, kassir, agent)."""

import re
import secrets
from collections import defaultdict
from datetime import datetime, time
from decimal import Decimal
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.core.audit import audit
from app.core.permissions import SessionDep, agent_id_of, require_roles
from app.core.phone import InvalidPhone, normalize_phone
from app.core.security import hash_password
from app.models import Agent, Booking, Client, Commission, Group, Package, User
from app.models.enums import BookingStatus, CommissionStatus, CommissionType, UserRole
from app.schemas.common import (
    AgentHomeOut,
    AgentIn,
    AgentOut,
    AgentUpdate,
    CommissionItem,
    IdsIn,
    MoneyOut,
    _check_commission,
)
from app.services import commission_service

router = APIRouter(tags=["agents"])

Director = Annotated[User, Depends(require_roles(UserRole.director))]
CommissionViewer = Annotated[
    User, Depends(require_roles(UserRole.director, UserRole.cashier, UserRole.agent))
]
Payer = Annotated[User, Depends(require_roles(UserRole.director, UserRole.cashier))]
AgentUser = Annotated[User, Depends(require_roles(UserRole.agent))]

CODE_RE = re.compile(r"^[a-z0-9_]{3,32}$")
CENT = Decimal("0.01")


def _phone(raw: str) -> str:
    try:
        return normalize_phone(raw)
    except InvalidPhone as e:
        raise HTTPException(400, str(e)) from None


def _link(code: str) -> str | None:
    bot = get_settings().bot_username.lstrip("@")
    return f"https://t.me/{bot}?start=ag_{code}" if bot else None


def _money(d: dict) -> list[MoneyOut]:
    return [MoneyOut(currency=c, amount=a) for c, a in sorted(d.items()) if a]


async def _agents_out(session, agents: list[Agent]) -> list[AgentOut]:
    ids = [a.id for a in agents]
    clients = dict(
        (await session.execute(
            select(Client.agent_id, func.count()).where(Client.agent_id.in_(ids)).group_by(Client.agent_id)
        )).all()
    ) if ids else {}
    counts: dict[int, int] = defaultdict(int)
    sales: dict[int, dict] = defaultdict(lambda: defaultdict(Decimal))
    due: dict[int, dict] = defaultdict(lambda: defaultdict(Decimal))
    paid: dict[int, dict] = defaultdict(lambda: defaultdict(Decimal))
    if ids:
        for agent_id, cur, n, total in await session.execute(
            select(Booking.agent_id, Booking.currency, func.count(), func.sum(Booking.total_price))
            .where(Booking.agent_id.in_(ids), Booking.status != BookingStatus.cancelled)
            .group_by(Booking.agent_id, Booking.currency)
        ):
            counts[agent_id] += n
            sales[agent_id][cur] += total
        for agent_id, cur, status, total in await session.execute(
            select(Commission.agent_id, Booking.currency, Commission.status, func.sum(Commission.amount))
            .join(Booking, Booking.id == Commission.booking_id)
            .where(Commission.agent_id.in_(ids))
            .group_by(Commission.agent_id, Booking.currency, Commission.status)
        ):
            if status in (CommissionStatus.calculated, CommissionStatus.approved):
                due[agent_id][cur] += total
            elif status == CommissionStatus.paid:
                paid[agent_id][cur] += total
    return [
        AgentOut(
            id=a.id, user_id=a.user_id, full_name=a.user.full_name, phone=a.user.phone,
            referral_code=a.referral_code, referral_link=_link(a.referral_code),
            commission_type=a.commission_type, commission_value=a.commission_value,
            is_active=a.is_active and a.user.is_active,
            clients_count=clients.get(a.id, 0), bookings_count=counts[a.id],
            sales=_money(sales[a.id]), commission_due=_money(due[a.id]),
            commission_paid=_money(paid[a.id]),
        )
        for a in agents
    ]


async def _load_agent(session, agent_id: int) -> Agent:
    agent = await session.get(Agent, agent_id, options=[selectinload(Agent.user)])
    if agent is None:
        raise HTTPException(404, "Agent topilmadi")
    return agent


async def _phone_taken(session, phone: str, except_user: int | None = None) -> bool:
    q = select(User.id).where(User.phone == phone)
    if except_user is not None:
        q = q.where(User.id != except_user)
    return (await session.execute(q)).first() is not None


@router.get("/agents/me", response_model=AgentHomeOut)
async def my_agent_home(session: SessionDep, user: AgentUser):
    """Agent bosh sahifasi: referal havola va shu oy natijalari. Faqat o'zining ma'lumoti."""
    agent_id = agent_id_of(user)
    agent = await _load_agent(session, agent_id)
    tz = ZoneInfo(get_settings().timezone)
    start_month = datetime.combine(datetime.now(tz).date().replace(day=1), time.min, tz)

    new_clients = await session.scalar(
        select(func.count()).where(Client.agent_id == agent_id, Client.created_at >= start_month)
    )
    bookings = passengers = 0
    sales: dict = defaultdict(Decimal)
    paid: dict = defaultdict(Decimal)
    for cur, n, pax, total, paid_sum in await session.execute(
        select(Booking.currency, func.count(), func.sum(Booking.passengers_count),
               func.sum(Booking.total_price), func.sum(Booking.paid_amount))
        .where(Booking.agent_id == agent_id, Booking.status != BookingStatus.cancelled,
               Booking.created_at >= start_month)
        .group_by(Booking.currency)
    ):
        bookings += n
        passengers += pax or 0
        sales[cur] += total or 0
        paid[cur] += paid_sum or 0

    return AgentHomeOut(
        agent=(await _agents_out(session, [agent]))[0],
        new_clients_month=new_clients or 0,
        month_bookings=bookings,
        month_passengers=passengers,
        month_sales=_money(sales),
        month_paid=_money(paid),
    )


@router.get("/agents", response_model=list[AgentOut])
async def list_agents(session: SessionDep, _: Director):
    agents = list((await session.execute(
        select(Agent).options(selectinload(Agent.user)).order_by(Agent.id)
    )).scalars())
    return await _agents_out(session, agents)


@router.post("/agents", response_model=AgentOut, status_code=201)
async def create_agent(data: AgentIn, session: SessionDep, user: Director):
    phone = _phone(data.phone)
    if await _phone_taken(session, phone):
        raise HTTPException(409, "Bu telefon raqami bilan foydalanuvchi bor")
    code = (data.referral_code or "").strip().lower()
    if code:
        if not CODE_RE.match(code):
            raise HTTPException(400, "Referal kod: 3–32 ta lotin harfi, raqam yoki _")
    else:
        code = f"ag{secrets.token_hex(3)}"
    if (await session.execute(select(Agent.id).where(Agent.referral_code == code))).first():
        raise HTTPException(409, "Bu referal kod band")

    u = User(full_name=data.full_name.strip(), phone=phone, role=UserRole.agent,
             password_hash=hash_password(data.password))
    session.add(u)
    await session.flush()
    agent = Agent(user_id=u.id, referral_code=code, commission_type=data.commission_type,
                  commission_value=data.commission_value.quantize(CENT))
    session.add(agent)
    await session.flush()
    audit(session, action="agent.create", entity="agent", entity_id=agent.id, user_id=user.id,
          new={"full_name": u.full_name, "commission_type": agent.commission_type,
               "commission_value": agent.commission_value})
    await session.commit()
    agent = await _load_agent(session, agent.id)
    return (await _agents_out(session, [agent]))[0]


@router.patch("/agents/{agent_id}", response_model=AgentOut)
async def update_agent(agent_id: int, data: AgentUpdate, session: SessionDep, user: Director):
    agent = await _load_agent(session, agent_id)
    changes = data.model_dump(exclude_unset=True)
    try:
        _check_commission(changes.get("commission_type", agent.commission_type),
                          changes.get("commission_value", agent.commission_value))
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    old = {"commission_type": agent.commission_type, "commission_value": agent.commission_value,
           "is_active": agent.is_active}
    if "full_name" in changes and changes["full_name"]:
        agent.user.full_name = changes["full_name"].strip()
    if changes.get("phone"):
        phone = _phone(changes["phone"])
        if await _phone_taken(session, phone, agent.user_id):
            raise HTTPException(409, "Bu telefon raqami bilan foydalanuvchi bor")
        agent.user.phone = phone
    if changes.get("password"):
        agent.user.password_hash = hash_password(changes["password"])
        agent.user.failed_logins = 0
        agent.user.locked_until = None
    if changes.get("commission_type"):
        agent.commission_type = CommissionType(changes["commission_type"])
    if changes.get("commission_value") is not None:
        agent.commission_value = changes["commission_value"].quantize(CENT)
    if changes.get("is_active") is not None:
        # O'chirilgan agent panelga kira olmaydi; mijozlari va bronlari saqlanib qoladi
        agent.is_active = agent.user.is_active = changes["is_active"]
    new = {"commission_type": agent.commission_type, "commission_value": agent.commission_value,
           "is_active": agent.is_active}
    audit(session, action="agent.update", entity="agent", entity_id=agent.id, user_id=user.id,
          old=old, new={**new, **({"password": "changed"} if changes.get("password") else {})})
    await session.commit()
    agent = await _load_agent(session, agent.id)
    return (await _agents_out(session, [agent]))[0]


# ---------- Komissiyalar ----------
async def _commission_items(session, where, limit: int = 500) -> list[CommissionItem]:
    rows = await session.execute(
        select(Commission, Booking, User.full_name, Client.full_name, Package.name, Group.departure_date)
        .join(Booking, Booking.id == Commission.booking_id)
        .join(Agent, Agent.id == Commission.agent_id)
        .join(User, User.id == Agent.user_id)
        .join(Client, Client.id == Booking.client_id)
        .join(Group, Group.id == Booking.group_id)
        .join(Package, Package.id == Group.package_id)
        .where(*where)
        .order_by(Commission.id.desc())
        .limit(limit)
    )
    return [
        CommissionItem(
            id=c.id, agent_id=c.agent_id, agent_name=agent_name, booking_id=b.id,
            booking_code=b.code, booking_status=b.status, booking_payment_status=b.payment_status,
            client_name=client_name, package_name=package_name, departure_date=dep,
            amount=c.amount, currency=b.currency, status=c.status, created_at=c.created_at,
            approved_at=c.approved_at, paid_at=c.paid_at,
        )
        for c, b, agent_name, client_name, package_name, dep in rows
    ]


@router.get("/commissions", response_model=list[CommissionItem])
async def list_commissions(
    session: SessionDep,
    user: CommissionViewer,
    status: CommissionStatus | None = None,
    agent_id: int | None = None,
    limit: int = 500,
):
    where = []
    own = agent_id_of(user)
    if own is not None:
        where.append(Commission.agent_id == own)  # agent faqat o'zinikini ko'radi
    elif agent_id is not None:
        where.append(Commission.agent_id == agent_id)
    if status is not None:
        where.append(Commission.status == status)
    return await _commission_items(session, where, min(limit, 1000))


@router.post("/commissions/approve", response_model=list[CommissionItem])
async def approve_commissions(data: IdsIn, session: SessionDep, user: Director):
    rows = await commission_service.approve(session, data.ids, user)
    await session.commit()
    return await _commission_items(session, [Commission.id.in_([c.id for c in rows])])


@router.post("/commissions/pay", response_model=list[CommissionItem])
async def pay_commissions(data: IdsIn, session: SessionDep, user: Payer):
    rows = await commission_service.mark_paid(session, data.ids, user)
    await session.commit()
    return await _commission_items(session, [Commission.id.in_([c.id for c in rows])])
