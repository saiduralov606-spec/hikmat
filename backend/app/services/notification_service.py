"""Mijozga bot orqali xabarlar (rejadagi 8.1, 8.2, 8.5).

Xabar voqea bilan bitta tranzaksiyada `notifications` jadvaliga `queued` bo'lib yoziladi:
bron yoki to'lov saqlanmasa, xabar ham ketmaydi. Telegram'ga worker yuboradi
(`app.worker.jobs.send_notifications`), API so'rovi Telegram'ni kutib turmaydi.
Mijoz Telegram'ga bog'lanmagan yoki botni bloklagan bo'lsa xabar yozilmaydi.
Xodim va agentlarga ish xabarlari fayl oxirida.
"""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.fmt import date_time, day, money
from app.models import (
    Agent,
    Booking,
    Client,
    Document,
    Group,
    Notification,
    Package,
    Passenger,
    Payment,
    User,
)
from app.models.enums import (
    BookingPaymentStatus,
    BookingStatus,
    DocumentType,
    NotificationStatus,
    PaymentStatus,
    UserRole,
)

DOC_LABEL = {
    DocumentType.passport: "pasport",
    DocumentType.photo: "fotosurat",
    DocumentType.vaccine: "emlash sertifikati",
}


async def _enqueue(session: AsyncSession, booking: Booking, type_: str, text: str, open_path: str) -> Notification | None:
    client = await session.get(Client, booking.client_id)
    if client is None or client.telegram_id is None or client.bot_blocked:
        return None
    n = Notification(
        client_id=client.id,
        booking_id=booking.id,
        type=type_,
        text=text,
        status=NotificationStatus.queued,
        payload={"open": open_path},
    )
    session.add(n)
    return n


async def _head(session: AsyncSession, booking: Booking) -> str:
    """"Standart 14 kun, 31-yanvar · HT-2027-0041" """
    group = await session.get(Group, booking.group_id)
    package = await session.get(Package, group.package_id) if group else None
    parts = [package.name if package else "Umra safari"]
    if group:
        parts[0] += f", {day(group.departure_date)}"
    if booking.code:
        parts.append(booking.code)
    return " · ".join(parts)


def _trip(booking: Booking) -> str:
    return f"/trip?b={booking.id}"


async def booking_created(session: AsyncSession, booking: Booking) -> None:
    lines = [
        "Bron qabul qilindi",
        await _head(session, booking),
        f"{booking.passengers_count} yo'lovchi · jami {money(booking.total_price, booking.currency)}",
    ]
    if booking.hold_until:
        lines.append(f"Joy {date_time(booking.hold_until)} gacha band. Shu vaqtgacha oldindan to'lov qiling — menejer siz bilan bog'lanadi.")
    await _enqueue(session, booking, "booking_created", "\n".join(lines), _trip(booking))


async def payment_received(session: AsyncSession, booking: Booking, payment: Payment, *, confirmed_now: bool) -> None:
    cur = booking.currency
    lines = [
        f"To'lov qabul qilindi: {money(payment.amount, payment.currency)}",
        await _head(session, booking),
    ]
    if booking.payment_status == BookingPaymentStatus.paid:
        lines.append("Safar to'liq to'landi. Rahmat!")
    else:
        lines.append(f"To'langan: {money(booking.paid_amount, cur)}, qoldiq: {money(booking.balance, cur)}")
        lines.append(f"To'liq to'lov muddati: {day(booking.payment_due_date)}")
    if confirmed_now:
        lines.append("Bron tasdiqlandi. Endi har bir yo'lovchining pasporti va rasmini ilovada yuklang.")
    await _enqueue(session, booking, "payment_received", "\n".join(lines), _trip(booking))


async def refund_made(session: AsyncSession, booking: Booking, refund: Payment) -> None:
    text = f"Sizga {money(refund.amount, refund.currency)} qaytarildi\n{await _head(session, booking)}"
    await _enqueue(session, booking, "refund", text, _trip(booking))


_STATUS_TEXT: dict[BookingStatus, str] = {
    BookingStatus.documents: "Hujjatlar bosqichi boshlandi: har bir yo'lovchining pasporti va rasmini ilovada yuklang.",
    BookingStatus.visa_processing: "Hujjatlaringiz qabul qilindi, viza rasmiylashtirilmoqda.",
    BookingStatus.visa_ready: "Viza tayyor! Uni ilovadagi «Hujjatlar» bo'limida ochishingiz mumkin.",
    BookingStatus.ticket_ready: "Aviachipta tayyor.",
}


async def status_changed(session: AsyncSession, booking: Booking, old: BookingStatus, new: BookingStatus) -> None:
    if old == BookingStatus.visa_processing and new == BookingStatus.documents:
        text = "Hujjatlarda tuzatish kerak. Ilovada ko'ring yoki menejer bilan bog'laning."
    elif new in _STATUS_TEXT:
        text = _STATUS_TEXT[new]
        if new == BookingStatus.ticket_ready:
            group = await session.get(Group, booking.group_id)
            if group:
                text += f" Ketish: {day(group.departure_date)}."
    else:
        return
    path = f"/trip/{booking.id}/documents" if new in (BookingStatus.documents, BookingStatus.visa_ready) else _trip(booking)
    await _enqueue(session, booking, f"status_{new.value}", f"{text}\n{await _head(session, booking)}", path)


async def document_rejected(session: AsyncSession, booking: Booking, passenger: Passenger, doc: Document) -> None:
    label = DOC_LABEL.get(doc.type, "hujjat")
    lines = [
        f"{passenger.full_name}: {label} qabul qilinmadi",
        f"Sabab: {doc.reject_reason}" if doc.reject_reason else "",
        "Ilovada qayta yuklang.",
        await _head(session, booking),
    ]
    await _enqueue(session, booking, "document_rejected", "\n".join(x for x in lines if x), f"/trip/{booking.id}/documents")


async def booking_cancelled(session: AsyncSession, booking: Booking, reason: str, paid: Decimal) -> None:
    lines = ["Bron bekor qilindi", await _head(session, booking), f"Sabab: {reason}"]
    if paid > 0:
        lines.append(f"To'langan {money(paid, booking.currency)} bo'yicha ofis bilan bog'laning.")
    await _enqueue(session, booking, "booking_cancelled", "\n".join(lines), _trip(booking))


# ---------- Xodim va agentlarga ish xabarlari ----------
# Xodim panelda "Telegram'ni ulash" qilgan bo'lsa yoziladi (staff_telegram_service).
# Menejerga mo'ljallangan xabar: Telegram'ga ulangan menejer bo'lmasa, direktorga boradi —
# muhim ogohlantirish hech kimga bormay qolmasin.

MANAGERS = (UserRole.manager,)
CONFIRMERS = (UserRole.cashier, UserRole.director)
DIRECTORS = (UserRole.director,)


async def staff_with_roles(session: AsyncSession, roles: tuple[UserRole, ...]) -> list[User]:
    q = (
        select(User)
        .where(User.role.in_(roles), User.is_active.is_(True), User.telegram_id.is_not(None))
        .order_by(User.id)
    )
    return list((await session.execute(q)).scalars())


async def _recipients(session: AsyncSession, roles: tuple[UserRole, ...], *,
                      exclude: int | None = None, fallback_to_director: bool = True) -> list[User]:
    users = await staff_with_roles(session, roles)
    if not users and fallback_to_director and roles != DIRECTORS:
        users = await staff_with_roles(session, DIRECTORS)
    return [u for u in users if u.id != exclude]


def enqueue_staff(session: AsyncSession, user: User, type_: str, text: str, *,
                  panel_path: str | None = None, booking_id: int | None = None,
                  extra: dict | None = None) -> Notification | None:
    if user.telegram_id is None or not user.is_active:
        return None
    payload = dict(extra or {})
    if panel_path:
        payload["panel"] = panel_path
    n = Notification(user_id=user.id, booking_id=booking_id, type=type_, text=text,
                     status=NotificationStatus.queued, payload=payload or None)
    session.add(n)
    return n


async def _agent_user(session: AsyncSession, agent_id: int | None) -> User | None:
    if agent_id is None:
        return None
    agent = await session.get(Agent, agent_id)
    return await session.get(User, agent.user_id) if agent else None


async def _client_line(session: AsyncSession, booking: Booking) -> str:
    client = await session.get(Client, booking.client_id)
    return f"Mijoz: {client.full_name}, {client.phone}" if client else ""


def _booking_path(booking: Booking) -> str:
    return f"/bookings/{booking.id}"


async def staff_booking_created(session: AsyncSession, booking: Booking) -> None:
    """Yangi bron: menejerlarga va mijoz agentiga (bronni o'zi kiritgan bo'lsa — yo'q)."""
    agent_user = await _agent_user(session, booking.agent_id)
    if booking.created_by is None:
        source = "Mini App (mijozning o'zi)"
    elif agent_user and booking.created_by == agent_user.id:
        source = f"agent {agent_user.full_name}"
    else:
        creator = await session.get(User, booking.created_by)
        source = f"ofis ({creator.full_name})" if creator else "ofis"
    lines = [
        f"🧾 Yangi bron · {booking.code}",
        await _head(session, booking),
        await _client_line(session, booking),
        f"{booking.passengers_count} yo'lovchi · {money(booking.total_price, booking.currency)}",
        f"Kiritdi: {source}",
    ]
    text = "\n".join(x for x in lines if x)
    sent_to: set[int] = set()
    for u in await _recipients(session, MANAGERS, exclude=booking.created_by):
        enqueue_staff(session, u, "staff_booking_created", text, panel_path=_booking_path(booking),
                      booking_id=booking.id)
        sent_to.add(u.id)
    if agent_user and agent_user.id != booking.created_by and agent_user.id not in sent_to:
        enqueue_staff(session, agent_user, "staff_booking_created",
                      text.replace("🧾 Yangi bron", "🧾 Mijozingiz bron qildi", 1),
                      panel_path=_booking_path(booking), booking_id=booking.id)


async def staff_payment_pending(session: AsyncSession, booking: Booking, payment: Payment, agent_user: User) -> None:
    """Agent to'lov kiritdi — kassir va direktor tasdiqlashi kerak."""
    text = "\n".join(x for x in [
        f"💵 Tasdiq kutilmoqda: {money(payment.amount, payment.currency)}",
        f"Agent: {agent_user.full_name}",
        f"{booking.code} · {await _client_line(session, booking)}",
    ] if x)
    for u in await _recipients(session, CONFIRMERS, exclude=agent_user.id, fallback_to_director=False):
        enqueue_staff(session, u, "staff_payment_pending", text, panel_path="/payments", booking_id=booking.id)


async def agent_payment_decided(session: AsyncSession, booking: Booking, payment: Payment) -> None:
    """Agent kiritgan to'lov tasdiqlandi yoki rad etildi — agentga xabar (rejadagi 8.3)."""
    if payment.received_by is None:
        return
    agent_user = await session.get(User, payment.received_by)
    if agent_user is None or agent_user.role != UserRole.agent:
        return
    if payment.status == PaymentStatus.confirmed:
        text = f"✅ To'lov tasdiqlandi: {money(payment.amount, payment.currency)}\n{booking.code}"
        if booking.payment_status == BookingPaymentStatus.paid:
            text += " · to'liq to'landi"
        else:
            text += f" · qoldiq {money(booking.balance, booking.currency)}"
        type_ = "staff_payment_confirmed"
    else:
        text = f"❌ To'lov rad etildi: {money(payment.amount, payment.currency)}\n{booking.code}"
        if payment.reject_reason:
            text += f"\nSabab: {payment.reject_reason}"
        type_ = "staff_payment_rejected"
    enqueue_staff(session, agent_user, type_, text, panel_path=_booking_path(booking), booking_id=booking.id)


async def staff_visa_rejected(session: AsyncSession, booking: Booking, passenger: Passenger,
                              actor_id: int | None = None) -> None:
    """Rejadagi 8.2: bitta yo'lovchining vizasi rad etilsa, menejerga ogohlantirish (kiritganning o'ziga emas)."""
    text = (f"⚠️ Viza rad etildi: {passenger.full_name}\n{await _head(session, booking)}\n"
            "Yo'lovchini brondan olib tashlang yoki hujjatni qayta topshiring.")
    for u in await _recipients(session, MANAGERS, exclude=actor_id):
        enqueue_staff(session, u, "staff_visa_rejected", text, panel_path=_booking_path(booking),
                      booking_id=booking.id)


async def staff_commission_paid_on_cancel(session: AsyncSession, booking: Booking) -> None:
    """Rejadagi 8.2, 3-band: bekor qilingan bron bo'yicha komissiya allaqachon to'langan."""
    agent_user = await _agent_user(session, booking.agent_id)
    text = (f"⚠️ Bekor qilingan bron bo'yicha agent komissiyasi allaqachon to'langan\n{booking.code}"
            + (f" · agent {agent_user.full_name}" if agent_user else ""))
    for u in await _recipients(session, DIRECTORS):
        enqueue_staff(session, u, "staff_commission_paid_cancel", text, panel_path=_booking_path(booking),
                      booking_id=booking.id)


# ---------- Kunlik vazifalar xabarlari (worker, rejadagi 8.9 / 8.10) ----------

STATUS_LABEL: dict[BookingStatus, str] = {
    BookingStatus.new: "Yangi",
    BookingStatus.confirmed: "Tasdiqlandi",
    BookingStatus.documents: "Hujjatlar",
    BookingStatus.visa_processing: "Viza jarayonida",
    BookingStatus.visa_ready: "Viza tayyor",
    BookingStatus.ticket_ready: "Chipta tayyor",
    BookingStatus.traveling: "Safarda",
    BookingStatus.completed: "Yakunlandi",
    BookingStatus.cancelled: "Bekor",
}


async def trip_started(session: AsyncSession, booking: Booking) -> None:
    text = (f"Safaringiz xayrli bo'lsin! 🤲\n{await _head(session, booking)}\n"
            "Alloh ibodatlaringizni qabul qilsin. Savol bo'lsa, ilovadagi «Yordam» orqali bog'laning.")
    await _enqueue(session, booking, "status_traveling", text, _trip(booking))


async def trip_finished(session: AsyncSession, booking: Booking) -> None:
    text = (f"Umrangiz qabul bo'lsin! Uyga xush kelibsiz.\n{await _head(session, booking)}\n"
            "Hikmat Travel bilan safar qilganingiz uchun rahmat.")
    await _enqueue(session, booking, "status_completed", text, _trip(booking))


async def payment_reminder(session: AsyncSession, booking: Booking, days_left: int) -> Notification | None:
    cur = booking.currency
    if days_left > 0:
        title, type_ = "To'lov eslatmasi", f"payment_due_{days_left}d"
        when = f"{day(booking.payment_due_date)} ({days_left} kun qoldi)"
    else:
        title, type_ = "Bugun to'liq to'lovning oxirgi kuni", "payment_due_today"
        when = f"{day(booking.payment_due_date)} (bugun)"
    lines = [
        title,
        await _head(session, booking),
        f"Qoldiq: {money(booking.balance, cur)}. To'liq to'lov muddati: {when}.",
        "To'lovni ofisda yoki menejeringiz orqali qilishingiz mumkin.",
    ]
    return await _enqueue(session, booking, type_, "\n".join(lines), _trip(booking))


async def documents_reminder(session: AsyncSession, booking: Booking, missing: list[str]) -> Notification | None:
    shown = missing[:5]
    more = len(missing) - len(shown)
    lines = ["Hujjatlar to'liq emas", await _head(session, booking), *[f"• {m}" for m in shown]]
    if more > 0:
        lines.append(f"• yana {more} ta")
    lines.append("Ilovadagi «Hujjatlar» bo'limida yuklang.")
    return await _enqueue(session, booking, "doc_missing", "\n".join(lines), f"/trip/{booking.id}/documents")


async def departure_reminder(session: AsyncSession, booking: Booking, group: Group, days_left: int) -> Notification | None:
    head = await _head(session, booking)
    if days_left == 1:
        lines = ["Ertaga safar! ✈️", head, f"Ketish: {day(group.departure_date)}"]
        if group.flight_info:
            lines.append(f"Reys: {group.flight_info}")
        lines.append("Pasport, ehrom kiyimi va dori-darmonlaringizni unutmang. "
                     "Yig'ilish vaqti va joyini menejer xabar qiladi.")
    else:
        lines = [f"Safaringizga {days_left} kun qoldi ✈️", head, f"Ketish: {day(group.departure_date)}"]
        if booking.balance > 0:
            lines.append(f"Qoldiq to'lov: {money(booking.balance, booking.currency)}")
        if booking.status in (BookingStatus.confirmed, BookingStatus.documents):
            lines.append("Hujjatlaringiz hali to'liq emas — ilovada tekshiring.")
    return await _enqueue(session, booking, f"departure_{days_left}d", "\n".join(lines), _trip(booking))


async def staff_departure_not_ready(session: AsyncSession, group: Group, package_name: str,
                                    rows: list[tuple[Booking, str]]) -> None:
    """Rejadagi 8.10: ketish kuni kelib, CHIPTA_TAYYOR bo'lmagan bronlar menejerga ro'yxat qilib yuboriladi."""
    lines = [(f"⚠️ {package_name}, {day(group.departure_date)} guruhi ketdi, "
              f"lekin {len(rows)} ta bron «Chipta tayyor» emas:")]
    lines += [f"• {b.code} — {name} ({STATUS_LABEL[b.status]})" for b, name in rows[:15]]
    if len(rows) > 15:
        lines.append(f"• yana {len(rows) - 15} ta")
    lines.append("Bu bronlar avtomatik «Safarda» ga o'tmadi — holatini qo'lda tekshiring.")
    for u in await _recipients(session, MANAGERS):
        enqueue_staff(session, u, "staff_departure_not_ready", "\n".join(lines), panel_path="/bookings",
                      extra={"group_id": group.id})
