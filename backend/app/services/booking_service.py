"""Bron yaratish va bekor qilish (rejadagi 8.1, 8.2, 8.8).

Qoida: joy faqat shu moduldagi funksiyalar orqali band qilinadi va bo'shatiladi.
Shunda reserved_seats, guruh holati va komissiya doim bir-biriga mos bo'ladi.

Funksiyalar commit qilmaydi — chaqiruvchi (API yoki worker) commit qiladi.
Qulflash tartibi: avval booking, keyin group. Deadlock bo'lmasligi uchun shunga amal qiling.
"""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core import fmt
from app.core.audit import audit
from app.models import Booking, Commission, Group, Payment
from app.models.enums import (
    BookingStatus,
    CommissionStatus,
    GroupStatus,
    PaymentKind,
    PaymentStatus,
    RoomType,
)
from app.services import notification_service
from app.services.errors import Conflict, NotFound, ServiceError
from app.services.settings_service import get_booking_settings

# Bu holatlardagi bronni bekor qilib bo'lmaydi
NOT_CANCELLABLE = {BookingStatus.cancelled, BookingStatus.traveling, BookingStatus.completed}


def _now() -> datetime:
    return datetime.now(UTC)


async def lock_group(session: AsyncSession, group_id: int) -> Group:
    group = (
        await session.execute(
            select(Group)
            .where(Group.id == group_id)
            .with_for_update(of=Group)
            .options(selectinload(Group.package))
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if group is None:
        raise NotFound("Guruh topilmadi")
    return group


async def lock_booking(session: AsyncSession, booking_id: int) -> Booking:
    booking = (
        await session.execute(
            select(Booking)
            .where(Booking.id == booking_id)
            .with_for_update(of=Booking)
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if booking is None:
        raise NotFound("Bron topilmadi")
    return booking


async def create_booking(
    session: AsyncSession,
    *,
    client_id: int,
    group_id: int,
    room_type: RoomType,
    passengers_count: int,
    agent_id: int | None,
    created_by: int | None,
    notes: str | None = None,
    today: date | None = None,
) -> Booking:
    if passengers_count < 1:
        raise ServiceError("Yo'lovchilar soni kamida 1 bo'lishi kerak")
    today = today or fmt.today()

    # Guruh qatori bloklanadi: ikki kishi bir vaqtda oxirgi joyni ololmaydi (8.8)
    group = await lock_group(session, group_id)
    if group.status != GroupStatus.open:
        raise Conflict("Bu guruhga bron qilib bo'lmaydi: guruh ochiq emas")
    if not group.package.is_active:
        raise Conflict("Paket faol emas")
    if group.departure_date <= today:
        raise Conflict("Ketish sanasi o'tib ketgan")
    if group.free_seats < passengers_count:
        raise Conflict(f"Joy yetmaydi: {group.free_seats} ta bo'sh joy qoldi")

    price = group.effective_room_prices().get(room_type.value)
    if price is None:
        raise ServiceError("Bu guruhda bunday xona turi yo'q")
    total = Decimal(str(price)) * passengers_count

    cfg = await get_booking_settings(session)
    due = max(group.departure_date - timedelta(days=cfg.full_payment_days), today)

    booking = Booking(
        client_id=client_id,
        group_id=group.id,
        agent_id=agent_id,
        passengers_count=passengers_count,
        room_type=room_type,
        total_price=total,
        currency=group.package.currency,
        status=BookingStatus.new,
        hold_until=_now() + timedelta(hours=cfg.hold_hours),
        payment_due_date=due,
        notes=(notes or '').strip() or None,
        created_by=created_by,
    )
    group.reserved_seats += passengers_count
    if group.free_seats == 0:
        group.status = GroupStatus.full

    session.add(booking)
    await session.flush()
    booking.code = f"HT-{group.departure_date.year}-{booking.id:04d}"

    audit(
        session,
        action="create",
        entity="booking",
        entity_id=booking.id,
        user_id=created_by,
        client_id=None if created_by else client_id,
        new={
            "code": booking.code,
            "group_id": group.id,
            "passengers_count": passengers_count,
            "room_type": room_type,
            "total_price": total,
        },
    )
    await notification_service.booking_created(session, booking)
    await notification_service.staff_booking_created(session, booking)
    return booking


@dataclass
class CancelResult:
    booking: Booking
    warnings: list[str] = field(default_factory=list)


def _pending_payment_exists():
    return exists().where(
        Payment.booking_id == Booking.id,
        Payment.status == PaymentStatus.pending,
        Payment.kind == PaymentKind.payment,
    )


async def cancel_booking(
    session: AsyncSession,
    booking_id: int,
    *,
    reason: str,
    user_id: int | None = None,
    client_id: int | None = None,
    only_if_hold_expired: bool = False,
) -> CancelResult | None:
    """Bronni bekor qilishning YAGONA yo'li (rejadagi 8.2, "Bronni bekor qilish qoidasi").

    only_if_hold_expired=True bo'lsa (worker uchun), qulf olingandan keyin shartlar
    qayta tekshiriladi; shart bajarilmasa hech narsa qilinmaydi va None qaytadi.
    """
    booking = await lock_booking(session, booking_id)

    if only_if_hold_expired:
        if (
            booking.status != BookingStatus.new
            or booking.hold_until is None
            or booking.hold_until >= _now()
        ):
            return None
        has_pending = (
            await session.execute(
                select(_pending_payment_exists()).select_from(Booking).where(Booking.id == booking_id)
            )
        ).scalar()
        if has_pending:
            return None

    if booking.status in NOT_CANCELLABLE:
        raise Conflict("Bu holatdagi bronni bekor qilib bo'lmaydi")

    result = CancelResult(booking=booking)

    # 1-2. Joyni bo'shatish va guruhni qayta ochish
    group = await lock_group(session, booking.group_id)
    group.reserved_seats -= booking.passengers_count
    if group.status == GroupStatus.full and group.free_seats > 0:
        group.status = GroupStatus.open

    # 3. Komissiya
    commission = (
        await session.execute(select(Commission).where(Commission.booking_id == booking.id))
    ).scalar_one_or_none()
    if commission is not None:
        if commission.status == CommissionStatus.paid:
            result.warnings.append("commission_already_paid")
        elif commission.status != CommissionStatus.cancelled:
            commission.status = CommissionStatus.cancelled

    # 4. Holat va audit
    old_status = booking.status
    booking.status = BookingStatus.cancelled
    booking.cancel_reason = reason
    booking.hold_until = None
    audit(
        session,
        action="cancel",
        entity="booking",
        entity_id=booking.id,
        user_id=user_id,
        client_id=client_id,
        old={"status": old_status},
        new={"status": booking.status, "reason": reason, "warnings": result.warnings},
    )
    # 5. Pul avtomatik qaytarilmaydi: kassir alohida refund yozuvi kiritadi.
    await notification_service.booking_cancelled(session, booking, reason, booking.paid_amount)
    if "commission_already_paid" in result.warnings:
        await notification_service.staff_commission_paid_on_cancel(session, booking)
    return result


async def find_expired_hold_ids(session: AsyncSession) -> list[int]:
    """Muddati o'tgan, oldindan to'lovi yo'q va tasdiq kutayotgan to'lovi ham yo'q bronlar."""
    rows = await session.execute(
        select(Booking.id).where(
            Booking.status == BookingStatus.new,
            Booking.hold_until.is_not(None),
            Booking.hold_until < _now(),
            ~_pending_payment_exists(),
        )
    )
    return list(rows.scalars())
