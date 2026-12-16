from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import aliased

from app.core.permissions import SessionDep, agent_id_of, require_roles
from app.models import Agent, Booking, Client, Commission, Group, Package, Payment, User
from app.models.enums import (
    BookingPaymentStatus,
    BookingStatus,
    PaymentStatus,
    UserRole,
)
from app.schemas.common import (
    BookingCreateStaff,
    BookingDetail,
    BookingListItem,
    BookingOut,
    CommissionBrief,
    CancelIn,
    CancelOut,
    PaymentIn,
    PaymentListItem,
    PaymentOut,
    RefundIn,
    RejectIn,
)
from app.services import booking_service, payment_service
from app.services.settings_service import get_booking_settings

router = APIRouter(tags=["bookings"])

Viewer = Annotated[
    User,
    Depends(require_roles(UserRole.director, UserRole.manager, UserRole.cashier, UserRole.agent)),
]
Creator = Annotated[
    User, Depends(require_roles(UserRole.director, UserRole.manager, UserRole.agent))
]
Manager = Annotated[User, Depends(require_roles(UserRole.director, UserRole.manager))]
PaymentAdder = Annotated[
    User, Depends(require_roles(UserRole.director, UserRole.cashier, UserRole.agent))
]
Cashier = Annotated[User, Depends(require_roles(UserRole.director, UserRole.cashier))]


async def _get_visible_booking(session, booking_id: int, user: User) -> Booking:
    booking = await session.get(Booking, booking_id)
    agent_id = agent_id_of(user)
    if booking is None or (agent_id is not None and booking.agent_id != agent_id):
        raise HTTPException(404, "Bron topilmadi")
    return booking


AgentUser = aliased(User)


def _booking_rows():
    """Bron + mijoz + paket + agent ismi — ro'yxat va bron sahifasi uchun."""
    return (
        select(Booking, Client, Package.name, Group, AgentUser.full_name)
        .join(Client, Client.id == Booking.client_id)
        .join(Group, Group.id == Booking.group_id)
        .join(Package, Package.id == Group.package_id)
        .outerjoin(Agent, Agent.id == Booking.agent_id)
        .outerjoin(AgentUser, AgentUser.id == Agent.user_id)
    )


def _list_item(row) -> dict:
    booking, client, package_name, group, agent_name = row
    return {
        **BookingOut.model_validate(booking).model_dump(),
        "client_name": client.full_name,
        "client_phone": client.phone,
        "package_name": package_name,
        "departure_date": group.departure_date,
        "agent_name": agent_name,
    }


@router.get("/bookings", response_model=list[BookingListItem])
async def list_bookings(
    session: SessionDep,
    user: Viewer,
    response: Response,
    q: str | None = None,
    group_id: int | None = None,
    client_id: int | None = None,
    status: BookingStatus | None = None,
    payment_status: BookingPaymentStatus | None = None,
    limit: int = 50,
    offset: int = 0,
):
    """q — bron kodi, mijoz ismi yoki telefoni bo'yicha qidiruv. Jami soni X-Total-Count da."""
    query = _booking_rows()
    agent_id = agent_id_of(user)
    if agent_id is not None:
        query = query.where(Booking.agent_id == agent_id)
    for col, val in (
        (Booking.group_id, group_id),
        (Booking.client_id, client_id),
        (Booking.status, status),
        (Booking.payment_status, payment_status),
    ):
        if val is not None:
            query = query.where(col == val)
    if q and q.strip():
        like = f"%{q.strip()}%"
        digits = "".join(ch for ch in q if ch.isdigit())
        conds = [Booking.code.ilike(like), Client.full_name.ilike(like)]
        if len(digits) >= 3:
            conds.append(Client.phone.ilike(f"%{digits}%"))
        query = query.where(or_(*conds))

    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    response.headers["X-Total-Count"] = str(total or 0)
    rows = await session.execute(
        query.order_by(Booking.id.desc()).limit(min(limit, 200)).offset(offset)
    )
    return [_list_item(r) for r in rows]


async def _payment_items(session, where, limit: int | None = None) -> list[dict]:
    Receiver = aliased(User)
    rows = await session.execute(
        select(Payment, Booking.code, Booking.currency, Client.full_name, Receiver.full_name)
        .join(Booking, Booking.id == Payment.booking_id)
        .join(Client, Client.id == Booking.client_id)
        .outerjoin(Receiver, Receiver.id == Payment.received_by)
        .where(where)
        .order_by(Payment.id.desc())
        .limit(limit)
    )
    return [
        {
            **PaymentOut.model_validate(p).model_dump(),
            "booking_code": code,
            "booking_currency": currency,
            "client_name": client_name,
            "received_by_name": receiver,
        }
        for p, code, currency, client_name, receiver in rows
    ]


@router.get("/bookings/{booking_id}", response_model=BookingDetail)
async def get_booking(booking_id: int, session: SessionDep, user: Viewer):
    booking = await _get_visible_booking(session, booking_id, user)
    cfg = await get_booking_settings(session)
    row = (await session.execute(_booking_rows().where(Booking.id == booking_id))).one()
    group = row[3]
    commission = (
        await session.execute(select(Commission).where(Commission.booking_id == booking_id))
    ).scalar_one_or_none()
    payments = await _payment_items(session, Payment.booking_id == booking_id)
    return {
        **_list_item(row),
        "return_date": group.return_date,
        "group_status": group.status,
        "payments": payments[::-1],  # eski -> yangi
        "commission": CommissionBrief(amount=commission.amount, status=commission.status.value)
        if commission
        else None,
        "prepayment_required": cfg.prepayment_required(booking.total_price, booking.passengers_count)
        if booking.status == BookingStatus.new
        else None,
    }


@router.post("/bookings", response_model=BookingOut, status_code=201)
async def create_booking(data: BookingCreateStaff, session: SessionDep, user: Creator):
    client = await session.get(Client, data.client_id)
    agent_id = agent_id_of(user)
    if client is None or (agent_id is not None and client.agent_id != agent_id):
        raise HTTPException(404, "Mijoz topilmadi")
    booking = await booking_service.create_booking(
        session,
        client_id=client.id,
        group_id=data.group_id,
        room_type=data.room_type,
        passengers_count=data.passengers_count,
        # Agent yaratsa — o'ziga; xodim yaratsa — mijozni olib kelgan agentga yoziladi
        agent_id=agent_id if agent_id is not None else client.agent_id,
        created_by=user.id,
        notes=data.notes,
    )
    await session.commit()
    return booking


@router.post("/bookings/{booking_id}/cancel", response_model=CancelOut)
async def cancel_booking(booking_id: int, data: CancelIn, session: SessionDep, user: Manager):
    result = await booking_service.cancel_booking(
        session, booking_id, reason=data.reason, user_id=user.id
    )
    assert result is not None
    await session.commit()
    return CancelOut(booking=BookingOut.model_validate(result.booking), warnings=result.warnings)


# ---------- To'lovlar ----------
@router.get("/bookings/{booking_id}/payments", response_model=list[PaymentOut])
async def list_booking_payments(booking_id: int, session: SessionDep, user: Viewer):
    await _get_visible_booking(session, booking_id, user)
    q = select(Payment).where(Payment.booking_id == booking_id).order_by(Payment.id)
    return (await session.execute(q)).scalars().all()


@router.post("/bookings/{booking_id}/payments", response_model=PaymentOut, status_code=201)
async def add_payment(booking_id: int, data: PaymentIn, session: SessionDep, user: PaymentAdder):
    payment = await payment_service.add_payment(
        session,
        booking_id=booking_id,
        actor=user,
        amount=data.amount,
        currency=data.currency,
        method=data.method,
        usd_rate=data.usd_rate,
        comment=data.comment,
    )
    await session.commit()
    return payment


@router.post("/bookings/{booking_id}/refunds", response_model=PaymentOut, status_code=201)
async def add_refund(booking_id: int, data: RefundIn, session: SessionDep, user: Cashier):
    refund = await payment_service.add_refund(
        session,
        booking_id=booking_id,
        actor=user,
        amount=data.amount,
        currency=data.currency,
        method=data.method,
        usd_rate=data.usd_rate,
        refund_of=data.refund_of,
        comment=data.comment,
    )
    await session.commit()
    return refund


@router.get("/payments", response_model=list[PaymentListItem])
async def list_payments(
    session: SessionDep, _: Cashier, status: PaymentStatus | None = None, limit: int = 100
):
    where = Payment.status == status if status is not None else Payment.id > 0
    return await _payment_items(session, where, min(limit, 500))


@router.post("/payments/{payment_id}/confirm", response_model=PaymentOut)
async def confirm_payment(payment_id: int, session: SessionDep, user: Cashier):
    payment = await payment_service.confirm_payment(session, payment_id, user)
    await session.commit()
    return payment


@router.post("/payments/{payment_id}/reject", response_model=PaymentOut)
async def reject_payment(payment_id: int, data: RejectIn, session: SessionDep, user: Cashier):
    payment = await payment_service.reject_payment(session, payment_id, user, data.reason)
    await session.commit()
    return payment
