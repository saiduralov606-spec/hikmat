from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import audit
from app.models import Agent, Booking, Commission, User
from app.models.enums import BookingPaymentStatus, BookingStatus, CommissionStatus, CommissionType
from app.services.errors import Conflict, NotFound


def calculate_amount(agent: Agent, booking: Booking) -> Decimal:
    """Rejadagi 8.4 formulasi."""
    if agent.commission_type == CommissionType.percent:
        amount = booking.total_price * agent.commission_value / 100
    else:
        amount = agent.commission_value * booking.passengers_count
    return amount.quantize(Decimal("0.01"))


async def ensure_commission(session: AsyncSession, booking: Booking) -> Commission | None:
    """Bron to'liq to'langanda agentga komissiya hisoblaydi. Takror chaqirilsa, qayta yaratmaydi."""
    if booking.agent_id is None:
        return None
    existing = (
        await session.execute(select(Commission).where(Commission.booking_id == booking.id))
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    agent = await session.get(Agent, booking.agent_id)
    if agent is None:
        return None
    commission = Commission(
        agent_id=agent.id,
        booking_id=booking.id,
        amount=calculate_amount(agent, booking),
        status=CommissionStatus.calculated,
    )
    session.add(commission)
    await session.flush()
    audit(
        session,
        action="create",
        entity="commission",
        entity_id=commission.id,
        new={"booking_id": booking.id, "agent_id": agent.id, "amount": commission.amount},
    )
    return commission


async def _lock_many(session: AsyncSession, ids: list[int]) -> list[Commission]:
    unique = sorted(set(ids))
    rows = list(
        (
            await session.execute(
                select(Commission).where(Commission.id.in_(unique)).order_by(Commission.id)
                .with_for_update()
            )
        ).scalars()
    )
    if len(rows) != len(unique):
        raise NotFound("Komissiya topilmadi")
    return rows


async def approve(session: AsyncSession, ids: list[int], user: User) -> list[Commission]:
    """Direktor tasdiqlaydi. Faqat to'liq to'langan va bekor qilinmagan bronlar uchun."""
    rows = await _lock_many(session, ids)
    now = datetime.now(UTC)
    for c in rows:
        if c.status != CommissionStatus.calculated:
            raise Conflict("Faqat hisoblangan (tasdiqlanmagan) komissiyani tasdiqlash mumkin")
        booking = await session.get(Booking, c.booking_id)
        assert booking is not None
        if booking.status == BookingStatus.cancelled or booking.payment_status != BookingPaymentStatus.paid:
            raise Conflict(f"{booking.code}: bron to'liq to'lanmagan yoki bekor qilingan")
        c.status = CommissionStatus.approved
        c.approved_by = user.id
        c.approved_at = now
        audit(session, action="commission.approve", entity="commission", entity_id=c.id,
              user_id=user.id, new={"amount": c.amount})
    return rows


async def mark_paid(session: AsyncSession, ids: list[int], user: User) -> list[Commission]:
    """Kassir agentga pulni berganini belgilaydi. Faqat tasdiqlangan komissiya."""
    rows = await _lock_many(session, ids)
    now = datetime.now(UTC)
    for c in rows:
        if c.status != CommissionStatus.approved:
            raise Conflict("Faqat direktor tasdiqlagan komissiyani to'lash mumkin")
        # Tasdiqlangandan keyin to'lov bekor qilingan yoki qaytarilgan bo'lishi mumkin
        booking = await session.get(Booking, c.booking_id)
        assert booking is not None
        if booking.status == BookingStatus.cancelled or booking.payment_status != BookingPaymentStatus.paid:
            raise Conflict(f"{booking.code}: bron endi to'liq to'lanmagan yoki bekor qilingan")
        c.status = CommissionStatus.paid
        c.paid_by = user.id
        c.paid_at = now
        audit(session, action="commission.pay", entity="commission", entity_id=c.id,
              user_id=user.id, new={"amount": c.amount})
    return rows
