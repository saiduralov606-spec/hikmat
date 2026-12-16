"""Kunlik vazifalar (rejadagi 8.9, 8.10): safar holatlari, eslatmalar, direktorga hisobot.

Har bir vazifa ikki marta chaqirilganda ham mijozga xabar bir marta yoziladi (CLAUDE.md, 10-qoida).
"""

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.core.fmt import TZ
from app.models import AuditLog, Booking, Document, Group, Notification, Passenger, Payment
from app.models.enums import (
    BookingPaymentStatus,
    BookingStatus,
    Currency,
    DocumentStatus,
    DocumentType,
    GroupStatus,
    PaymentKind,
    PaymentMethod,
    PaymentStatus,
    UserRole,
)
from app.services import daily_service
from app.worker import jobs
from app.worker.main import catch_up_jobs
from tests.factories import make_client, make_group, make_user

_tg = 5000


async def _client(session, *, linked: bool = True):
    global _tg
    _tg += 1
    return await make_client(session, telegram_id=_tg if linked else None, consent=True)


async def _booking(session, group: Group, *, status=BookingStatus.confirmed, total="1000", paid="0",
                   due: date | None = None, pax: int = 1, linked: bool = True,
                   created_at: datetime | None = None) -> Booking:
    client = await _client(session, linked=linked)
    total_d, paid_d = Decimal(total), Decimal(paid)
    pay_status = (BookingPaymentStatus.paid if paid_d >= total_d
                  else BookingPaymentStatus.partial if paid_d > 0 else BookingPaymentStatus.unpaid)
    b = Booking(client_id=client.id, group_id=group.id, passengers_count=pax, room_type="quad",
                total_price=total_d, currency=Currency.USD, status=status, payment_status=pay_status,
                paid_amount=paid_d, payment_due_date=due or group.departure_date - timedelta(days=30))
    if created_at:
        b.created_at = created_at
    session.add(b)
    await session.flush()
    b.code = f"HT-T-{b.id:04d}"
    group.reserved_seats += pax
    await session.flush()
    return b


async def _linked_staff(session, role: UserRole):
    global _tg
    _tg += 1
    u = await make_user(session, role)
    u.telegram_id = _tg
    await session.flush()
    return u


async def _notes(session, **where) -> list[Notification]:
    q = select(Notification).order_by(Notification.id).execution_options(populate_existing=True)
    for k, v in where.items():
        q = q.where(getattr(Notification, k) == v)
    return list((await session.execute(q)).scalars())


# ---------- trip_status_update ----------

async def test_trip_status_departure_and_return(session):
    manager = await _linked_staff(session, UserRole.manager)
    group = await make_group(session, days_ahead=0)
    ready = await _booking(session, group, status=BookingStatus.ticket_ready, total="1000", paid="1000")
    docs = await _booking(session, group, status=BookingStatus.documents)
    new = await _booking(session, group, status=BookingStatus.new)
    cancelled = await _booking(session, group, status=BookingStatus.cancelled)
    await session.commit()
    today = group.departure_date

    stats = await daily_service.trip_status_update(session, today)
    await session.commit()
    assert stats.departed_groups == [group.id]
    assert stats.traveling == [ready.id]
    assert stats.not_ready == [docs.id, new.id]
    await session.refresh(group)
    assert group.status == GroupStatus.departed
    for b, st in [(ready, BookingStatus.traveling), (docs, BookingStatus.documents),
                  (new, BookingStatus.new), (cancelled, BookingStatus.cancelled)]:
        await session.refresh(b)
        assert b.status == st

    # Mijozga "safaringiz xayrli bo'lsin", menejerga tayyor bo'lmaganlar ro'yxati
    assert [n.type for n in await _notes(session, client_id=ready.client_id)] == ["status_traveling"]
    staff = await _notes(session, user_id=manager.id)
    assert [n.type for n in staff] == ["staff_departure_not_ready"]
    assert docs.code in staff[0].text and "(Hujjatlar)" in staff[0].text and new.code in staff[0].text
    assert cancelled.code not in staff[0].text
    audit = (await session.execute(select(AuditLog).where(
        AuditLog.entity == "booking", AuditLog.entity_id == ready.id))).scalars().all()
    assert audit[-1].new_value == {"status": "traveling", "auto": True} and audit[-1].user_id is None

    # Takror chaqirilsa hech narsa o'zgarmaydi
    again = await daily_service.trip_status_update(session, today)
    await session.commit()
    assert again.departed_groups == [] and again.traveling == []
    assert len(await _notes(session)) == 2

    # Qaytish kuni: safardagilar yakunlanadi, qolganlari o'z holatida qoladi
    back = await daily_service.trip_status_update(session, group.return_date)
    await session.commit()
    assert back.finished_groups == [group.id] and back.completed == [ready.id]
    await session.refresh(group)
    await session.refresh(ready)
    await session.refresh(docs)
    assert group.status == GroupStatus.finished
    assert ready.status == BookingStatus.completed and docs.status == BookingStatus.documents
    assert [n.type for n in await _notes(session, client_id=ready.client_id)] == [
        "status_traveling", "status_completed"]


async def test_trip_status_catch_up_after_long_stop(session):
    """Worker ketish ham, qaytish ham o'tib ketguncha to'xtagan: bron yakunlanadi,
    mijozga faqat "yakunlandi" boradi (kech qolgan "xayrli safar" emas)."""
    group = await make_group(session, days_ahead=-20)  # qaytish: 6 kun oldin
    b = await _booking(session, group, status=BookingStatus.ticket_ready, total="900", paid="900")
    await session.commit()
    stats = await daily_service.trip_status_update(session, date.today())
    await session.commit()
    assert stats.departed_groups == stats.finished_groups == [group.id]
    await session.refresh(b)
    assert b.status == BookingStatus.completed
    assert [n.type for n in await _notes(session, client_id=b.client_id)] == ["status_completed"]


# ---------- Eslatmalar ----------

async def test_payment_reminders_three_days_before_and_on_due_day(session):
    today = date.today()
    group = await make_group(session, days_ahead=40)
    in3 = await _booking(session, group, total="1500", paid="500", due=today + timedelta(days=3))
    due_today = await _booking(session, group, total="1000", due=today)
    await _booking(session, group, total="1000", paid="1000", due=today + timedelta(days=3))  # to'langan
    await _booking(session, group, status=BookingStatus.new, due=today + timedelta(days=3))  # hali tasdiqlanmagan
    await _booking(session, group, due=today + timedelta(days=5))  # hali erta
    offline = await _booking(session, group, due=today + timedelta(days=3), linked=False)
    await session.commit()

    queued = await daily_service.payment_reminders(session, today)
    await session.commit()
    assert queued == [in3.id, due_today.id]
    n3 = (await _notes(session, booking_id=in3.id))[0]
    assert n3.type == "payment_due_3d" and "Qoldiq: $1 000" in n3.text and "3 kun qoldi" in n3.text
    assert n3.payload == {"open": f"/trip?b={in3.id}"}
    n0 = (await _notes(session, booking_id=due_today.id))[0]
    assert n0.type == "payment_due_today" and "oxirgi kuni" in n0.text
    assert await _notes(session, booking_id=offline.id) == []

    # Ikkinchi marta (worker qayta ishga tushdi) — takror yozilmaydi
    assert await daily_service.payment_reminders(session, today) == []


async def test_document_reminders_at_most_every_three_days(session):
    today = date.today()
    group = await make_group(session, days_ahead=30)
    lacking = await _booking(session, group, pax=2)
    p = Passenger(booking_id=lacking.id, full_name="KARIMOV KARIM")
    session.add(p)
    await session.flush()
    # Pasport qabul qilingan, rasm tekshirilmoqda — bu yo'lovchida mijoz qiladigan ish yo'q
    for t, st in [(DocumentType.passport, DocumentStatus.accepted), (DocumentType.photo, DocumentStatus.pending)]:
        session.add(Document(passenger_id=p.id, type=t, file_key="x", content_type="image/jpeg",
                             size_bytes=1, status=st))
    rejected = await _booking(session, group, status=BookingStatus.documents)
    p2 = Passenger(booking_id=rejected.id, full_name="ALIYEVA ZEBO")
    session.add(p2)
    await session.flush()
    session.add(Document(passenger_id=p2.id, type=DocumentType.passport, file_key="y",
                         content_type="image/jpeg", size_bytes=1, status=DocumentStatus.rejected))
    await _booking(session, group, status=BookingStatus.visa_processing)  # hujjatlar topshirilgan
    await session.commit()

    assert await daily_service.document_reminders(session, today) == [lacking.id, rejected.id]
    await session.commit()
    n = (await _notes(session, booking_id=lacking.id))[0]
    assert n.type == "doc_missing" and "1 ta yo'lovchi kiritilmagan" in n.text
    assert "KARIMOV" not in n.text and n.payload == {"open": f"/trip/{lacking.id}/documents"}
    assert "ALIYEVA ZEBO: pasport, rasm" in (await _notes(session, booking_id=rejected.id))[0].text

    # Ertasi va indini — yuborilmaydi; 3-kuni yana
    assert await daily_service.document_reminders(session, today + timedelta(days=1)) == []
    assert await daily_service.document_reminders(session, today + timedelta(days=2)) == []
    assert await daily_service.document_reminders(session, today + timedelta(days=3)) == [lacking.id, rejected.id]


async def test_departure_reminders_seven_and_one_day(session):
    today = date.today()
    week = await make_group(session, days_ahead=7)
    tomorrow = await make_group(session, days_ahead=1)
    tomorrow.flight_info = "HY-301, 03:40, Toshkent"
    w = await _booking(session, week, total="1200", paid="400")
    await _booking(session, week, status=BookingStatus.cancelled)
    t = await _booking(session, tomorrow, status=BookingStatus.ticket_ready, total="1000", paid="1000")
    await session.commit()

    assert await daily_service.departure_reminders(session, today) == [w.id, t.id]
    await session.commit()
    nw = (await _notes(session, booking_id=w.id))[0]
    assert nw.type == "departure_7d" and "7 kun qoldi" in nw.text and "Qoldiq to'lov: $800" in nw.text
    nt = (await _notes(session, booking_id=t.id))[0]
    assert nt.type == "departure_1d" and "Ertaga safar" in nt.text and "Reys: HY-301" in nt.text
    assert await daily_service.departure_reminders(session, today) == []


# ---------- Direktorga hisobot ----------

async def test_director_daily_report(session):
    today = date.today()
    y_noon = datetime.combine(today - timedelta(days=1), time(12), tzinfo=TZ)
    director = await _linked_staff(session, UserRole.director)
    await make_user(session, UserRole.director)  # Telegram'ga ulanmagan — unga yozilmaydi
    manager = await _linked_staff(session, UserRole.manager)
    group = await make_group(session, days_ahead=30)
    old = await _booking(session, group, total="1000", paid="400",
                         created_at=datetime.now(UTC) - timedelta(days=5))
    fresh = await _booking(session, group, pax=2, total="2000", created_at=y_noon)
    for amount, cur, kind, st, at in [
        ("400", Currency.USD, PaymentKind.payment, PaymentStatus.confirmed, y_noon),
        ("1000000", Currency.UZS, PaymentKind.payment, PaymentStatus.confirmed, y_noon),
        ("50", Currency.USD, PaymentKind.refund, PaymentStatus.confirmed, y_noon),
        ("700", Currency.USD, PaymentKind.payment, PaymentStatus.confirmed, y_noon - timedelta(days=2)),
        ("100", Currency.USD, PaymentKind.payment, PaymentStatus.pending, None),
    ]:
        session.add(Payment(booking_id=old.id, kind=kind, amount=Decimal(amount), currency=cur,
                            booking_amount=Decimal(amount), method=PaymentMethod.cash, status=st,
                            received_by=manager.id, confirmed_at=at))
    await session.commit()

    assert await daily_service.director_daily_report(session, today) == 1
    await session.commit()
    [n] = await _notes(session, user_id=director.id)
    assert n.type == "director_report" and n.payload == {"panel": "/", "date": today.isoformat()}
    text = n.text
    assert f"📊 Hikmat Travel — {today:%d.%m.%Y}" in text
    assert "Kecha tushdi: $400 · 1 000 000 so'm" in text
    assert "Kecha qaytarildi: $50" in text
    assert "Kecha yangi bronlar: 1 (2 yo'lovchi)" in text
    assert "Tasdiq kutayotgan to'lovlar: 1" in text
    assert "Umumiy qarzdorlik: $2 600" in text  # 600 + 2000
    assert f"{group.reserved_seats}/45 joy" in text
    assert "Hujjati yetishmaydi: 2 bron" in text
    assert fresh.code not in text  # hisobotda bron kodlari emas, raqamlar
    assert await _notes(session, user_id=manager.id) == []

    # Bir kunda bir marta
    assert await daily_service.director_daily_report(session, today) == 0


# ---------- Worker ----------

def test_worker_catch_up_runs_missed_jobs_but_not_at_night():
    assert catch_up_jobs(time(0, 1)) == []
    assert catch_up_jobs(time(9, 30)) == [jobs.trip_status_update, jobs.director_daily_report,
                                          jobs.payment_reminders]
    assert catch_up_jobs(time(22, 0)) == [jobs.trip_status_update]
