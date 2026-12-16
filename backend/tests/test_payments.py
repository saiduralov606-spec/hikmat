from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select, text

from app.models import Booking, Commission, Group, Passenger
from app.models.enums import BookingStatus, CommissionStatus, Currency, GroupStatus, UserRole
from app.worker.jobs import cancel_expired_holds
from tests.factories import make_agent, make_client, make_group, make_user, staff_headers


async def _setup(session, *, agent=None, seats=10, currency=Currency.USD):
    cashier = await make_user(session, UserRole.cashier)
    manager = await make_user(session, UserRole.manager)
    client = await make_client(session, agent_id=agent.agent.id if agent else None)
    group = await make_group(session, seats=seats, currency=currency)
    await session.commit()
    return cashier, manager, client, group


async def _book(http, user, client, group, n=2, room="quad"):
    r = await http.post("/bookings", headers=staff_headers(user), json={
        "client_id": client.id, "group_id": group.id, "room_type": room, "passengers_count": n})
    assert r.status_code == 201, r.text
    return r.json()


async def _expire(session, booking_id):
    await session.execute(
        text("UPDATE bookings SET hold_until = now() - interval '1 minute' WHERE id = :id"),
        {"id": booking_id},
    )
    await session.commit()


async def test_cashier_prepayment_confirms_booking(http, session):
    cashier, manager, client, group = await _setup(session)
    b = await _book(http, manager, client, group)  # 2 x 1450 = 2900, oldindan 30% = 870

    r = await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(cashier),
                        json={"amount": "500", "currency": "USD", "method": "cash"})
    assert r.json()["status"] == "confirmed"
    bk = (await http.get(f"/bookings/{b['id']}", headers=staff_headers(manager))).json()
    assert bk["status"] == "new" and bk["payment_status"] == "partial"
    assert Decimal(bk["prepayment_required"]) == Decimal("870")  # panel shu summani taklif qiladi

    await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(cashier),
                    json={"amount": "400", "currency": "USD", "method": "card"})
    bk = (await http.get(f"/bookings/{b['id']}", headers=staff_headers(manager))).json()
    assert bk["status"] == "confirmed" and bk["hold_until"] is None
    assert bk["prepayment_required"] is None
    assert Decimal(bk["paid_amount"]) == Decimal("900") and Decimal(bk["balance"]) == Decimal("2000")


async def test_payment_in_uzs_with_rate(http, session):
    cashier, manager, client, group = await _setup(session)
    b = await _book(http, manager, client, group, n=1)  # 1450 USD
    h = staff_headers(cashier)
    r = await http.post(f"/bookings/{b['id']}/payments", headers=h,
                        json={"amount": "6400000", "currency": "UZS", "method": "cash"})
    assert r.status_code == 400  # kurs ko'rsatilmagan
    r = await http.post(f"/bookings/{b['id']}/payments", headers=h, json={
        "amount": "6400000", "currency": "UZS", "method": "cash", "usd_rate": "12800"})
    assert r.status_code == 201, r.text
    bk = (await http.get(f"/bookings/{b['id']}", headers=staff_headers(manager))).json()
    assert Decimal(bk["paid_amount"]) == Decimal("500.00")


async def test_agent_payment_pending_until_cashier_confirms(http, session):
    agent = await make_agent(session)
    cashier, manager, client, group = await _setup(session, agent=agent)
    b = await _book(http, agent, client, group)

    r = await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(agent),
                        json={"amount": "1000", "currency": "USD", "method": "cash"})
    assert r.json()["status"] == "pending"
    payment_id = r.json()["id"]
    bk = (await http.get(f"/bookings/{b['id']}", headers=staff_headers(agent))).json()
    assert bk["payment_status"] == "unpaid" and bk["status"] == "new"

    # Agent o'zi tasdiqlay olmaydi
    assert (await http.post(f"/payments/{payment_id}/confirm", headers=staff_headers(agent))).status_code == 403

    pending = (await http.get("/payments?status=pending", headers=staff_headers(cashier))).json()
    assert [p["id"] for p in pending] == [payment_id]
    r = await http.post(f"/payments/{payment_id}/confirm", headers=staff_headers(cashier))
    assert r.json()["status"] == "confirmed"
    bk = (await http.get(f"/bookings/{b['id']}", headers=staff_headers(agent))).json()
    assert bk["status"] == "confirmed" and bk["payment_status"] == "partial"


async def test_expired_hold_with_pending_payment_is_not_cancelled(http, session):
    """Rejadagi 9-bo'lim ssenariysi: kassir kech tasdiqlasa ham mijoz joyini yo'qotmaydi."""
    agent = await make_agent(session)
    cashier, manager, client, group = await _setup(session, agent=agent)
    b = await _book(http, agent, client, group)
    await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(agent),
                    json={"amount": "1000", "currency": "USD", "method": "cash"})
    await _expire(session, b["id"])

    assert await cancel_expired_holds() == []
    bk = await session.get(Booking, b["id"], populate_existing=True)
    assert bk.status == BookingStatus.new


async def test_expired_hold_without_payment_is_cancelled_and_seats_freed(http, session):
    cashier, manager, client, group = await _setup(session, seats=2)
    b = await _book(http, manager, client, group, n=2)
    g = await session.get(Group, group.id, populate_existing=True)
    assert g.status == GroupStatus.full
    await _expire(session, b["id"])

    assert await cancel_expired_holds() == [b["id"]]
    bk = await session.get(Booking, b["id"], populate_existing=True)
    assert bk.status == BookingStatus.cancelled and "muddati" in bk.cancel_reason
    g = await session.get(Group, group.id, populate_existing=True)
    assert g.reserved_seats == 0 and g.status == GroupStatus.open
    # Takror ishga tushsa hech narsa o'zgarmaydi
    assert await cancel_expired_holds() == []


async def test_rejected_pending_payment_then_hold_expires(http, session):
    agent = await make_agent(session)
    cashier, manager, client, group = await _setup(session, agent=agent)
    b = await _book(http, agent, client, group)
    r = await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(agent),
                        json={"amount": "1000", "currency": "USD", "method": "cash"})
    await http.post(f"/payments/{r.json()['id']}/reject", headers=staff_headers(cashier),
                    json={"reason": "Pul kassaga kelmadi"})
    await _expire(session, b["id"])
    assert await cancel_expired_holds() == [b["id"]]


async def test_full_payment_creates_commission_and_cancel_cancels_it(http, session):
    agent = await make_agent(session, percent=Decimal("5"))
    cashier, manager, client, group = await _setup(session, agent=agent)
    b = await _book(http, agent, client, group)  # 2900
    await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(cashier),
                    json={"amount": "2900", "currency": "USD", "method": "transfer"})

    c = (await session.execute(select(Commission))).scalar_one()
    assert c.amount == Decimal("145.00") and c.status == CommissionStatus.calculated

    r = await http.post(f"/bookings/{b['id']}/cancel", headers=staff_headers(manager),
                        json={"reason": "Mijoz voz kechdi"})
    assert r.json()["warnings"] == []
    await session.refresh(c)
    assert c.status == CommissionStatus.cancelled


async def test_cancel_warns_when_commission_already_paid(http, session):
    agent = await make_agent(session, fixed=Decimal("100"))
    cashier, manager, client, group = await _setup(session, agent=agent)
    b = await _book(http, agent, client, group, n=3)
    await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(cashier),
                    json={"amount": "4350", "currency": "USD", "method": "cash"})
    c = (await session.execute(select(Commission))).scalar_one()
    assert c.amount == Decimal("300.00")  # 100 x 3 yo'lovchi
    c.status = CommissionStatus.paid
    await session.commit()

    r = await http.post(f"/bookings/{b['id']}/cancel", headers=staff_headers(manager),
                        json={"reason": "Mijoz voz kechdi"})
    assert r.json()["warnings"] == ["commission_already_paid"]


async def test_partial_refund(http, session):
    cashier, manager, client, group = await _setup(session)
    b = await _book(http, manager, client, group)  # 2900
    h = staff_headers(cashier)
    await http.post(f"/bookings/{b['id']}/payments", headers=h,
                    json={"amount": "2900", "currency": "USD", "method": "cash"})

    r = await http.post(f"/bookings/{b['id']}/refunds", headers=h,
                        json={"amount": "5000", "currency": "USD", "method": "cash", "comment": "test"})
    assert r.status_code == 400  # to'langandan ko'p

    r = await http.post(f"/bookings/{b['id']}/refunds", headers=h,
                        json={"amount": "400", "currency": "USD", "method": "cash",
                              "comment": "Bir yo'lovchi viza olmadi, qisman qaytarildi"})
    assert r.status_code == 201 and r.json()["kind"] == "refund"
    bk = (await http.get(f"/bookings/{b['id']}", headers=staff_headers(manager))).json()
    assert Decimal(bk["paid_amount"]) == Decimal("2500") and bk["payment_status"] == "partial"

    # Asl to'lov o'zgarmagan, ikkala yozuv ham tarixda bor
    payments = (await http.get(f"/bookings/{b['id']}/payments", headers=h)).json()
    assert [(p["kind"], p["amount"]) for p in payments] == [("payment", "2900.00"), ("refund", "400.00")]


async def test_role_restrictions_on_payments(http, session):
    agent = await make_agent(session)
    cashier, manager, client, group = await _setup(session, agent=agent)
    b = await _book(http, agent, client, group)
    body = {"amount": "100", "currency": "USD", "method": "cash"}
    # Menejer to'lov kiritmaydi (rejadagi 3-bo'lim)
    assert (await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(manager), json=body)).status_code == 403
    # Agent qaytarish kirita olmaydi
    assert (await http.post(f"/bookings/{b['id']}/refunds", headers=staff_headers(agent),
                            json={**body, "comment": "abc"})).status_code == 403
    # Boshqa agent begona bronga to'lov kirita olmaydi
    other = await make_agent(session)
    await session.commit()
    assert (await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(other), json=body)).status_code == 403


async def test_director_can_void_wrong_confirmed_payment(http, session):
    cashier, manager, client, group = await _setup(session)
    director = await make_user(session, UserRole.director)
    await session.commit()
    b = await _book(http, manager, client, group)
    r = await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(cashier),
                        json={"amount": "900", "currency": "USD", "method": "cash"})
    pid = r.json()["id"]
    assert (await http.post(f"/payments/{pid}/reject", headers=staff_headers(cashier),
                            json={"reason": "xato summa"})).status_code == 403
    r = await http.post(f"/payments/{pid}/reject", headers=staff_headers(director),
                        json={"reason": "xato summa"})
    assert r.json()["status"] == "rejected"
    bk = (await http.get(f"/bookings/{b['id']}", headers=staff_headers(manager))).json()
    assert bk["payment_status"] == "unpaid"


async def test_passport_number_encrypted_at_rest(session):
    client = await make_client(session)
    group = await make_group(session)
    booking = Booking(client_id=client.id, group_id=group.id, passengers_count=1,
                      room_type="quad", total_price=Decimal("1450"), currency=Currency.USD,
                      payment_due_date=datetime.now(UTC).date() + timedelta(days=30))
    session.add(booking)
    await session.flush()
    session.add(Passenger(booking_id=booking.id, full_name="KARIMOV KARIM", passport_number="FA1234567"))
    await session.commit()

    raw = (await session.execute(text("SELECT passport_number FROM passengers"))).scalar_one()
    assert "FA1234567" not in raw
    p = (await session.execute(select(Passenger).execution_options(populate_existing=True))).scalar_one()
    assert p.passport_number == "FA1234567"


async def test_payment_bigger_than_balance_is_rejected(http, session):
    """So'mdagi summa "USD" bilan yozilsa (20 000 000 $) — xato, bron buzilmaydi."""
    cashier, manager, client, group = await _setup(session)
    b = await _book(http, manager, client, group, n=1)  # 1450 USD
    h = staff_headers(cashier)

    r = await http.post(f"/bookings/{b['id']}/payments", headers=h,
                        json={"amount": "20000000", "currency": "USD", "method": "cash"})
    assert r.status_code == 400
    assert "Valyuta" in r.json()["detail"]
    bk = (await http.get(f"/bookings/{b['id']}", headers=staff_headers(manager))).json()
    assert Decimal(bk["paid_amount"]) == 0

    # Kurs yaxlitlanishi uchun ozgina oshishi mumkin (narxning 1% gacha)
    r = await http.post(f"/bookings/{b['id']}/payments", headers=h,
                        json={"amount": "1460", "currency": "USD", "method": "cash"})
    assert r.status_code == 201, r.text
    # To'liq to'langan bronga yana kirim — xato
    r = await http.post(f"/bookings/{b['id']}/payments", headers=h,
                        json={"amount": "100", "currency": "USD", "method": "cash"})
    assert r.status_code == 400


async def test_agent_payment_confirm_rechecks_balance(http, session):
    agent = await make_agent(session)
    cashier, manager, client, group = await _setup(session, agent=agent)
    b = await _book(http, agent, client, group, n=1)  # 1450 USD
    r = await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(agent),
                        json={"amount": "1000", "currency": "USD", "method": "cash"})
    pending_id = r.json()["id"]
    # Shu orada kassir mijozdan to'liq summani o'zi qabul qildi
    r = await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(cashier),
                        json={"amount": "1450", "currency": "USD", "method": "cash"})
    assert r.status_code == 201
    r = await http.post(f"/payments/{pending_id}/confirm", headers=staff_headers(cashier))
    assert r.status_code == 400  # ikki marta hisoblanmaydi — rad etish kerak


async def test_voided_prepayment_returns_booking_to_new_with_hold(http, session):
    cashier, manager, client, group = await _setup(session)
    director = await make_user(session, UserRole.director)
    await session.commit()
    b = await _book(http, manager, client, group)  # 2900, oldindan 870
    r = await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(cashier),
                        json={"amount": "900", "currency": "USD", "method": "cash"})
    bk = (await http.get(f"/bookings/{b['id']}", headers=staff_headers(manager))).json()
    assert bk["status"] == "confirmed" and bk["hold_until"] is None

    await http.post(f"/payments/{r.json()['id']}/reject", headers=staff_headers(director),
                    json={"reason": "xato kiritilgan"})
    bk = (await http.get(f"/bookings/{b['id']}", headers=staff_headers(manager))).json()
    # Joy pulsiz muddatsiz band qolmaydi: yana YANGI va muddat qo'yiladi
    assert bk["status"] == "new" and bk["hold_until"] is not None


async def test_approved_commission_not_paid_after_payment_voided(http, session):
    agent = await make_agent(session)
    cashier, manager, client, group = await _setup(session, agent=agent)
    director = await make_user(session, UserRole.director)
    await session.commit()
    b = await _book(http, agent, client, group, n=1)  # 1450
    r = await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(cashier),
                        json={"amount": "1450", "currency": "USD", "method": "cash"})
    pid = r.json()["id"]
    c = (await session.execute(select(Commission).where(Commission.booking_id == b["id"]))).scalar_one()
    assert (await http.post("/commissions/approve", headers=staff_headers(director),
                            json={"ids": [c.id]})).status_code == 200
    await http.post(f"/payments/{pid}/reject", headers=staff_headers(director), json={"reason": "qalbaki chek"})
    r = await http.post("/commissions/pay", headers=staff_headers(cashier), json={"ids": [c.id]})
    assert r.status_code == 409
