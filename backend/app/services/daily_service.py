"""Kunlik fon vazifalari (rejadagi 8.9 va 8.10): safar holatlari, eslatmalar, direktorga hisobot.

Worker (`app.worker.jobs`) har birini o'z vaqtida chaqiradi. Hammasi `today` (Toshkent sanasi)
bilan ishlaydi — testda istalgan kunni berish mumkin.

Bir xil eslatma ikki marta ketmasligi uchun (CLAUDE.md, 10-qoida) har bir xabardan oldin
`notifications` jadvali tekshiriladi: worker qayta ishga tushsa yoki vazifa bir kunda ikki marta
chaqirilsa ham mijozga takror bormaydi. Xabarning o'zini worker keyin yuboradi (`send_notifications`).
"""

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from sqlalchemy import and_, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import audit
from app.core.fmt import TZ, day, money
from app.models import Booking, Client, Group, Notification, Package, Payment
from app.models.enums import (
    BookingPaymentStatus,
    BookingStatus,
    Currency,
    GroupStatus,
    PaymentKind,
    PaymentStatus,
)
from app.services import document_service, notification_service

log = logging.getLogger("worker.daily")

# Ketishgacha bo'lgan faol bronlar (yangi va bekor qilinganlar emas)
ACTIVE = (
    BookingStatus.confirmed,
    BookingStatus.documents,
    BookingStatus.visa_processing,
    BookingStatus.visa_ready,
    BookingStatus.ticket_ready,
)
NOT_READY_ON_DEPARTURE = (
    BookingStatus.new,
    BookingStatus.confirmed,
    BookingStatus.documents,
    BookingStatus.visa_processing,
    BookingStatus.visa_ready,
)
PAYMENT_REMINDER_DAYS = (3, 0)  # muddatga 3 kun qolganda va muddat kuni
DEPARTURE_REMINDER_DAYS = (7, 1)
DOC_REMINDER_EVERY_DAYS = 3


def _day_start(d: date) -> datetime:
    """Toshkent kunining boshlanishi (bazadagi timestamptz bilan solishtirish uchun)."""
    return datetime.combine(d, time.min, tzinfo=TZ)


async def _already_sent(session: AsyncSession, booking_id: int, type_: str,
                        since: datetime | None = None) -> bool:
    cond = [Notification.booking_id == booking_id, Notification.type == type_]
    if since is not None:
        cond.append(Notification.created_at >= since)
    return bool((await session.execute(select(exists().where(and_(*cond))))).scalar())


# ---------- trip_status_update ----------

@dataclass
class TripStats:
    departed_groups: list[int] = field(default_factory=list)
    finished_groups: list[int] = field(default_factory=list)
    traveling: list[int] = field(default_factory=list)
    completed: list[int] = field(default_factory=list)
    not_ready: list[int] = field(default_factory=list)


def _set_status(session: AsyncSession, booking: Booking, new: BookingStatus) -> None:
    old = booking.status
    booking.status = new
    audit(session, action="booking.status", entity="booking", entity_id=booking.id,
          old={"status": old}, new={"status": new, "auto": True})


async def trip_status_update(session: AsyncSession, today: date) -> TripStats:
    """Ketish kuni: guruh -> departed, «Chipta tayyor» bronlar -> «Safarda»; tayyor bo'lmaganlari
    menejerga ro'yxat. Qaytish kuni: guruh -> finished, «Safarda» bronlar -> «Yakunlandi».
    Takror chaqirilsa hech narsa o'zgarmaydi (faqat hali o'tmagan guruhlar olinadi)."""
    stats = TripStats()

    departing = (
        await session.execute(
            select(Group, Package.name)
            .join(Package, Package.id == Group.package_id)
            .where(
                Group.departure_date <= today,
                Group.status.in_([GroupStatus.open, GroupStatus.full, GroupStatus.closed]),
            )
            .order_by(Group.departure_date, Group.id)
            .with_for_update(of=Group)
        )
    ).all()
    for group, package_name in departing:
        old = group.status
        group.status = GroupStatus.departed
        audit(session, action="group.status", entity="group", entity_id=group.id,
              old={"status": old}, new={"status": group.status, "auto": True})
        stats.departed_groups.append(group.id)

        rows = (
            await session.execute(
                select(Booking, Client.full_name)
                .join(Client, Client.id == Booking.client_id)
                .where(Booking.group_id == group.id, Booking.status != BookingStatus.cancelled)
                .order_by(Booking.id)
                .with_for_update(of=Booking)
            )
        ).all()
        not_ready: list[tuple[Booking, str]] = []
        for booking, client_name in rows:
            if booking.status == BookingStatus.ticket_ready:
                _set_status(session, booking, BookingStatus.traveling)
                # Worker uzoq to'xtab, qaytish kuni ham o'tib ketgan bo'lsa — faqat "yakunlandi" boradi
                if group.return_date > today:
                    await notification_service.trip_started(session, booking)
                stats.traveling.append(booking.id)
            elif booking.status in NOT_READY_ON_DEPARTURE:
                not_ready.append((booking, client_name))
                stats.not_ready.append(booking.id)
        if not_ready:
            await notification_service.staff_departure_not_ready(session, group, package_name, not_ready)

    await session.flush()
    returning = (
        await session.execute(
            select(Group)
            .where(Group.return_date <= today, Group.status == GroupStatus.departed)
            .order_by(Group.id)
            .with_for_update()
        )
    ).scalars().all()
    for group in returning:
        group.status = GroupStatus.finished
        audit(session, action="group.status", entity="group", entity_id=group.id,
              old={"status": GroupStatus.departed}, new={"status": group.status, "auto": True})
        stats.finished_groups.append(group.id)
        bookings = (
            await session.execute(
                select(Booking)
                .where(Booking.group_id == group.id, Booking.status == BookingStatus.traveling)
                .order_by(Booking.id)
                .with_for_update()
            )
        ).scalars().all()
        for booking in bookings:
            _set_status(session, booking, BookingStatus.completed)
            await notification_service.trip_finished(session, booking)
            stats.completed.append(booking.id)
    return stats


# ---------- Mijozga eslatmalar ----------

async def payment_reminders(session: AsyncSession, today: date) -> list[int]:
    """To'liq to'lov muddatiga 3 kun qolganda va muddat kuni — to'liq to'lamaganlarga."""
    due_days = {today + timedelta(days=d): d for d in PAYMENT_REMINDER_DAYS}
    bookings = (
        await session.execute(
            select(Booking)
            .join(Group, Group.id == Booking.group_id)
            .where(
                Booking.status.in_(ACTIVE),
                Booking.payment_status != BookingPaymentStatus.paid,
                Booking.payment_due_date.in_(list(due_days)),
                Group.departure_date > today,
            )
            .order_by(Booking.id)
        )
    ).scalars().all()
    queued: list[int] = []
    for booking in bookings:
        days_left = due_days[booking.payment_due_date]
        type_ = f"payment_due_{days_left}d" if days_left > 0 else "payment_due_today"
        if await _already_sent(session, booking.id, type_):
            continue
        if await notification_service.payment_reminder(session, booking, days_left):
            queued.append(booking.id)
    return queued


async def document_reminders(session: AsyncSession, today: date) -> list[int]:
    """Hujjati yetishmayotganlarga: 3 kunda bir martadan ko'p emas, ketish kunigacha."""
    since = _day_start(today - timedelta(days=DOC_REMINDER_EVERY_DAYS - 1))
    bookings = (
        await session.execute(
            select(Booking)
            .join(Group, Group.id == Booking.group_id)
            .where(
                Booking.status.in_([BookingStatus.confirmed, BookingStatus.documents]),
                Group.departure_date > today,
            )
            .order_by(Booking.id)
        )
    ).scalars().all()
    queued: list[int] = []
    for booking in bookings:
        if await _already_sent(session, booking.id, "doc_missing", since):
            continue
        missing = await document_service.client_missing(session, booking)
        if missing and await notification_service.documents_reminder(session, booking, missing):
            queued.append(booking.id)
    return queued


async def departure_reminders(session: AsyncSession, today: date) -> list[int]:
    """Ketishga 7 kun va 1 kun qolganda."""
    dep_days = {today + timedelta(days=d): d for d in DEPARTURE_REMINDER_DAYS}
    rows = (
        await session.execute(
            select(Booking, Group)
            .join(Group, Group.id == Booking.group_id)
            .where(Booking.status.in_(ACTIVE), Group.departure_date.in_(list(dep_days)))
            .order_by(Booking.id)
        )
    ).all()
    queued: list[int] = []
    for booking, group in rows:
        days_left = dep_days[group.departure_date]
        if await _already_sent(session, booking.id, f"departure_{days_left}d"):
            continue
        if await notification_service.departure_reminder(session, booking, group, days_left):
            queued.append(booking.id)
    return queued


# ---------- Direktorga kunlik hisobot ----------

def _sum_by_currency(rows) -> str:
    # Avval dollar, keyin so'm
    parts = [money(total, cur.value) for cur, total in sorted(rows, key=lambda r: r[0] != Currency.USD)
             if total]
    return " · ".join(parts) if parts else "0"


async def build_director_report(session: AsyncSession, today: date) -> str:
    """Kechagi kun (Toshkent vaqti) natijalari va bugungi holat. Namuna: rejadagi 8.9."""
    y = today - timedelta(days=1)
    start, end = _day_start(y), _day_start(today)

    async def money_in(kind: PaymentKind):
        return (
            await session.execute(
                select(Payment.currency, func.sum(Payment.amount))
                .where(
                    Payment.kind == kind,
                    Payment.status == PaymentStatus.confirmed,
                    Payment.confirmed_at >= start,
                    Payment.confirmed_at < end,
                )
                .group_by(Payment.currency)
            )
        ).all()

    received = await money_in(PaymentKind.payment)
    refunded = await money_in(PaymentKind.refund)
    new_count, new_pax = (
        await session.execute(
            select(func.count(Booking.id), func.coalesce(func.sum(Booking.passengers_count), 0))
            .where(Booking.created_at >= start, Booking.created_at < end)
        )
    ).one()
    pending = (
        await session.execute(
            select(func.count(Payment.id)).where(
                Payment.kind == PaymentKind.payment, Payment.status == PaymentStatus.pending
            )
        )
    ).scalar_one()
    debt = (
        await session.execute(
            select(Booking.currency, func.sum(Booking.total_price - Booking.paid_amount))
            .where(Booking.status != BookingStatus.cancelled, Booking.total_price > Booking.paid_amount)
            .group_by(Booking.currency)
        )
    ).all()
    overdue = (
        await session.execute(
            select(func.count(Booking.id)).where(
                Booking.status.in_(ACTIVE),
                Booking.payment_status != BookingPaymentStatus.paid,
                Booking.payment_due_date < today,
            )
        )
    ).scalar_one()

    lines = [
        f"📊 Hikmat Travel — {today:%d.%m.%Y}",
        f"💰 Kecha tushdi: {_sum_by_currency(received)}",
    ]
    if any(total for _, total in refunded):
        lines.append(f"↩️ Kecha qaytarildi: {_sum_by_currency(refunded)}")
    lines.append(f"🧾 Kecha yangi bronlar: {new_count}" + (f" ({new_pax} yo'lovchi)" if new_count else ""))
    if pending:
        lines.append(f"⏳ Tasdiq kutayotgan to'lovlar: {pending}")
    lines.append(f"💳 Umumiy qarzdorlik: {_sum_by_currency(debt)}")
    if overdue:
        lines.append(f"❗ To'lov muddati o'tgan bronlar: {overdue}")

    groups = (
        await session.execute(
            select(Group, Package.name)
            .join(Package, Package.id == Group.package_id)
            .where(
                Group.departure_date >= today,
                Group.status.in_([GroupStatus.open, GroupStatus.full, GroupStatus.closed]),
            )
            .order_by(Group.departure_date, Group.id)
            .limit(4)
        )
    ).all()
    if groups:
        lines.append("🪑 Yaqin guruhlar:")
        lines += [f"   {name}, {day(g.departure_date)}: {g.reserved_seats}/{g.total_seats} joy"
                  for g, name in groups]

    doc_bookings = (
        await session.execute(
            select(Booking)
            .join(Group, Group.id == Booking.group_id)
            .where(
                Booking.status.in_([BookingStatus.confirmed, BookingStatus.documents]),
                Group.departure_date > today,
            )
        )
    ).scalars().all()
    lacking = 0
    for b in doc_bookings:
        if await document_service.client_missing(session, b):
            lacking += 1
    lines.append(f"📄 Hujjati yetishmaydi: {lacking} bron")
    return "\n".join(lines)


async def director_daily_report(session: AsyncSession, today: date) -> int:
    """Telegram'ga ulangan har bir direktorga. Bir kunda bir marta (worker qayta ishga tushsa ham)."""
    directors = await notification_service.staff_with_roles(session, notification_service.DIRECTORS)
    if not directors:
        return 0
    key = today.isoformat()
    text: str | None = None
    queued = 0
    for user in directors:
        sent = (
            await session.execute(
                select(
                    exists().where(
                        Notification.user_id == user.id,
                        Notification.type == "director_report",
                        Notification.payload["date"].astext == key,
                    )
                )
            )
        ).scalar()
        if sent:
            continue
        text = text or await build_director_report(session, today)
        if notification_service.enqueue_staff(session, user, "director_report", text, panel_path="/",
                                              extra={"date": key}):
            queued += 1
    return queued

