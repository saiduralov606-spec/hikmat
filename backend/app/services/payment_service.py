"""To'lovlar (rejadagi 8.3).

- Kassir/direktor kiritgan kirim darhol tasdiqlanadi.
- Agent kiritgan kirim `pending` bo'ladi va kassir tasdiqlaguncha hisobga olinmaydi.
- Qaytarish (refund) alohida yozuv; faqat kassir/direktor kiritadi.
- To'lov o'chirilmaydi, summasi o'zgarmaydi.
"""

from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import fmt
from app.core.audit import audit
from app.models import Booking, Payment, User
from app.models.enums import (
    BookingPaymentStatus,
    BookingStatus,
    Currency,
    PaymentKind,
    PaymentMethod,
    PaymentStatus,
    UserRole,
)
from app.services import commission_service, notification_service
from app.services.booking_service import lock_booking
from app.services.errors import Conflict, Forbidden, NotFound, ServiceError
from app.services.settings_service import get_booking_settings

CONFIRMERS = {UserRole.cashier, UserRole.director}
CENT = Decimal("0.01")
# Valyuta kursi yaxlitlanishi uchun qoldiqdan ozgina oshishiga ruxsat (bron narxining 1%).
# Undan ko'pi deyarli har doim xato: so'mdagi summa "USD" tanlangan holda yozilgan.
OVERPAY_TOLERANCE = Decimal("0.01")


def _now() -> datetime:
    return datetime.now(UTC)


async def recalc_booking(session: AsyncSession, booking: Booking) -> bool:
    """To'langan summa, to'lov holati, TASDIQLANDI holati va komissiyani qayta hisoblaydi.

    True — bron shu hisobda YANGI dan TASDIQLANDI ga o'tdi (mijozga xabarda aytiladi).
    """
    payments = (
        await session.execute(
            select(Payment).where(
                Payment.booking_id == booking.id, Payment.status == PaymentStatus.confirmed
            )
        )
    ).scalars()
    paid = Decimal("0")
    for p in payments:
        sign = 1 if p.kind == PaymentKind.payment else -1
        paid += sign * p.booking_amount
    booking.paid_amount = paid

    if paid <= 0:
        booking.payment_status = BookingPaymentStatus.unpaid
    elif paid >= booking.total_price:
        booking.payment_status = BookingPaymentStatus.paid
    else:
        booking.payment_status = BookingPaymentStatus.partial

    confirmed_now = False
    cfg = await get_booking_settings(session)
    required = cfg.prepayment_required(booking.total_price, booking.passengers_count)
    if booking.status == BookingStatus.new:
        if paid >= required:
            booking.status = BookingStatus.confirmed
            booking.hold_until = None
            confirmed_now = True
    elif booking.status == BookingStatus.confirmed and paid < required:
        # Oldindan to'lov xato deb bekor qilindi yoki qaytarildi: bron yana YANGI bo'ladi va joy
        # qaytadan muddatga band turadi. Aks holda joy pulsiz, muddatsiz band qolib ketardi.
        booking.status = BookingStatus.new
        booking.hold_until = _now() + timedelta(hours=cfg.hold_hours)
        audit(session, action="booking.status", entity="booking", entity_id=booking.id,
              old={"status": BookingStatus.confirmed},
              new={"status": BookingStatus.new, "reason": "prepayment_voided"})

    if booking.payment_status == BookingPaymentStatus.paid and booking.status != BookingStatus.cancelled:
        await commission_service.ensure_commission(session, booking)
    return confirmed_now


def check_not_overpaid(booking: Booking, booking_amount: Decimal) -> None:
    """Kirim bron qoldig'idan (tasdiqlangan to'lovlardan keyin) sezilarli oshmasin."""
    balance = max(booking.total_price - booking.paid_amount, Decimal("0"))
    limit = balance + (booking.total_price * OVERPAY_TOLERANCE).quantize(CENT)
    if booking_amount > limit:
        cur = booking.currency.value
        raise ServiceError(
            f"Summa bron qoldig'idan ko'p: qoldiq {fmt.money(balance, cur)}, kiritilgan "
            f"{fmt.money(booking_amount, cur)}. Valyuta to'g'ri tanlanganini tekshiring (so'm yoki dollar)."
        )


def convert(
    booking: Booking, amount: Decimal, currency: Currency, usd_rate: Decimal | None
) -> tuple[Decimal, Decimal | None]:
    """To'lov summasini bron valyutasiga o'tkazadi. Qaytaradi: (bron valyutasidagi summa, kurs)."""
    if currency == booking.currency:
        return amount.quantize(CENT), None
    if usd_rate is None or usd_rate <= 0:
        raise ServiceError("To'lov valyutasi bron valyutasidan farq qiladi: kursni kiriting (1 USD = ? so'm)")
    if currency == Currency.UZS and booking.currency == Currency.USD:
        return (amount / usd_rate).quantize(CENT, ROUND_HALF_UP), usd_rate
    if currency == Currency.USD and booking.currency == Currency.UZS:
        return (amount * usd_rate).quantize(CENT, ROUND_HALF_UP), usd_rate
    raise ServiceError(f"{currency} -> {booking.currency} konvertatsiyasi qo'llab-quvvatlanmaydi")


async def add_payment(
    session: AsyncSession,
    *,
    booking_id: int,
    actor: User,
    amount: Decimal,
    currency: Currency,
    method: PaymentMethod,
    usd_rate: Decimal | None = None,
    comment: str | None = None,
    receipt_file: str | None = None,
) -> Payment:
    if amount <= 0:
        raise ServiceError("Summa musbat bo'lishi kerak")
    booking = await lock_booking(session, booking_id)
    if booking.status == BookingStatus.cancelled:
        raise Conflict("Bekor qilingan bronga to'lov kiritib bo'lmaydi")

    if actor.role == UserRole.agent:
        assert actor.agent is not None
        if booking.agent_id != actor.agent.id:
            raise Forbidden("Bu bron sizga tegishli emas")
        status = PaymentStatus.pending
    elif actor.role in CONFIRMERS:
        status = PaymentStatus.confirmed
    else:
        raise Forbidden("To'lov kiritish uchun ruxsat yo'q")

    booking_amount, rate = convert(booking, amount, currency, usd_rate)
    check_not_overpaid(booking, booking_amount)
    payment = Payment(
        booking_id=booking.id,
        kind=PaymentKind.payment,
        amount=amount,
        currency=currency,
        usd_rate=rate,
        booking_amount=booking_amount,
        method=method,
        status=status,
        received_by=actor.id,
        confirmed_by=actor.id if status == PaymentStatus.confirmed else None,
        confirmed_at=_now() if status == PaymentStatus.confirmed else None,
        comment=comment,
        receipt_file=receipt_file,
    )
    session.add(payment)
    await session.flush()
    if status == PaymentStatus.confirmed:
        confirmed_now = await recalc_booking(session, booking)
        await notification_service.payment_received(session, booking, payment, confirmed_now=confirmed_now)
    else:
        await notification_service.staff_payment_pending(session, booking, payment, actor)

    audit(
        session,
        action="create",
        entity="payment",
        entity_id=payment.id,
        user_id=actor.id,
        new={
            "booking_id": booking.id,
            "amount": amount,
            "currency": currency,
            "status": status,
            "method": method,
        },
    )
    return payment


async def add_refund(
    session: AsyncSession,
    *,
    booking_id: int,
    actor: User,
    amount: Decimal,
    currency: Currency,
    method: PaymentMethod,
    usd_rate: Decimal | None = None,
    refund_of: int | None = None,
    comment: str | None = None,
) -> Payment:
    if actor.role not in CONFIRMERS:
        raise Forbidden("Pul qaytarishni faqat kassir yoki direktor kiritadi")
    if amount <= 0:
        raise ServiceError("Summa musbat bo'lishi kerak")
    if not comment:
        raise ServiceError("Qaytarish sababini yozing")
    booking = await lock_booking(session, booking_id)

    in_booking_currency, rate = convert(booking, amount, currency, usd_rate)
    if in_booking_currency > booking.paid_amount:
        raise ServiceError(
            f"Qaytarish summasi to'langan summadan ko'p: to'langan {booking.paid_amount} "
            f"{booking.currency}"
        )
    if refund_of is not None:
        original = await session.get(Payment, refund_of)
        if original is None or original.booking_id != booking.id:
            raise ServiceError("Asl to'lov shu bronga tegishli emas")

    refund = Payment(
        booking_id=booking.id,
        kind=PaymentKind.refund,
        refund_of=refund_of,
        amount=amount,
        currency=currency,
        usd_rate=rate,
        booking_amount=in_booking_currency,
        method=method,
        status=PaymentStatus.confirmed,
        received_by=actor.id,
        confirmed_by=actor.id,
        confirmed_at=_now(),
        comment=comment,
    )
    session.add(refund)
    await session.flush()
    await recalc_booking(session, booking)
    await notification_service.refund_made(session, booking, refund)
    audit(
        session,
        action="create",
        entity="refund",
        entity_id=refund.id,
        user_id=actor.id,
        new={"booking_id": booking.id, "amount": amount, "currency": currency, "comment": comment},
    )
    return refund


async def _lock_payment_and_booking(session: AsyncSession, payment_id: int) -> tuple[Payment, Booking]:
    payment = await session.get(Payment, payment_id)
    if payment is None:
        raise NotFound("To'lov topilmadi")
    booking = await lock_booking(session, payment.booking_id)
    payment = (
        await session.execute(
            select(Payment)
            .where(Payment.id == payment_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one()
    return payment, booking


async def confirm_payment(session: AsyncSession, payment_id: int, actor: User) -> Payment:
    if actor.role not in CONFIRMERS:
        raise Forbidden("To'lovni faqat kassir yoki direktor tasdiqlaydi")
    payment, booking = await _lock_payment_and_booking(session, payment_id)
    if payment.status != PaymentStatus.pending:
        raise Conflict("Faqat tasdiq kutayotgan to'lovni tasdiqlash mumkin")
    # Agent kiritgandan keyin boshqa to'lovlar tasdiqlangan bo'lishi mumkin — qayta tekshiramiz
    check_not_overpaid(booking, payment.booking_amount)
    payment.status = PaymentStatus.confirmed
    payment.confirmed_by = actor.id
    payment.confirmed_at = _now()
    await session.flush()
    confirmed_now = await recalc_booking(session, booking)
    await notification_service.payment_received(session, booking, payment, confirmed_now=confirmed_now)
    await notification_service.agent_payment_decided(session, booking, payment)
    audit(
        session,
        action="confirm",
        entity="payment",
        entity_id=payment.id,
        user_id=actor.id,
        old={"status": PaymentStatus.pending},
        new={"status": PaymentStatus.confirmed},
    )
    return payment


async def reject_payment(
    session: AsyncSession, payment_id: int, actor: User, reason: str
) -> Payment:
    """pending -> rejected (kassir/direktor). confirmed -> rejected faqat direktor (xato kiritilgan bo'lsa)."""
    if not reason:
        raise ServiceError("Rad etish sababini yozing")
    payment, booking = await _lock_payment_and_booking(session, payment_id)
    if payment.status == PaymentStatus.pending:
        if actor.role not in CONFIRMERS:
            raise Forbidden("Ruxsat yo'q")
    elif payment.status == PaymentStatus.confirmed:
        if actor.role != UserRole.director:
            raise Forbidden("Tasdiqlangan to'lovni faqat direktor bekor qiladi")
    else:
        raise Conflict("To'lov allaqachon rad etilgan")

    old_status = payment.status
    payment.status = PaymentStatus.rejected
    payment.reject_reason = reason
    await session.flush()
    await recalc_booking(session, booking)
    await notification_service.agent_payment_decided(session, booking, payment)
    audit(
        session,
        action="reject",
        entity="payment",
        entity_id=payment.id,
        user_id=actor.id,
        old={"status": old_status},
        new={"status": PaymentStatus.rejected, "reason": reason},
    )
    return payment
