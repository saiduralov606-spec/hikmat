import asyncio
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import text

from app.db import get_sessionmaker
from app.models import Group
from app.models.enums import GroupStatus, RoomType, UserRole
from app.services import booking_service
from app.services.errors import Conflict
from tests.factories import (
    client_headers,
    make_agent,
    make_client,
    make_group,
    make_user,
    staff_headers,
)


async def test_create_booking_reserves_seats_and_prices_by_room(http, session):
    manager = await make_user(session, UserRole.manager)
    client = await make_client(session)
    group = await make_group(session, seats=10)
    await session.commit()

    r = await http.post("/bookings", headers=staff_headers(manager), json={
        "client_id": client.id, "group_id": group.id, "room_type": "triple", "passengers_count": 3})
    assert r.status_code == 201, r.text
    b = r.json()
    assert Decimal(b["total_price"]) == Decimal("4650.00")  # 1550 x 3
    assert b["code"] == f"HT-{group.departure_date.year}-0001"
    assert b["status"] == "new" and b["payment_status"] == "unpaid"
    assert b["hold_until"] is not None
    # To'liq to'lov muddati: ketishdan 30 kun oldin (standart sozlama)
    assert b["payment_due_date"] == str(group.departure_date - timedelta(days=30))

    await session.refresh(group)
    assert group.reserved_seats == 3


async def test_not_enough_seats_and_group_becomes_full(http, session):
    manager = await make_user(session, UserRole.manager)
    client = await make_client(session)
    group = await make_group(session, seats=4)
    await session.commit()
    h = staff_headers(manager)

    r = await http.post("/bookings", headers=h, json={
        "client_id": client.id, "group_id": group.id, "room_type": "quad", "passengers_count": 5})
    assert r.status_code == 409
    assert "Joy yetmaydi" in r.json()["detail"]

    r = await http.post("/bookings", headers=h, json={
        "client_id": client.id, "group_id": group.id, "room_type": "quad", "passengers_count": 4})
    assert r.status_code == 201
    await session.refresh(group)
    assert group.status == GroupStatus.full

    r = await http.post("/bookings", headers=h, json={
        "client_id": client.id, "group_id": group.id, "room_type": "quad", "passengers_count": 1})
    assert r.status_code == 409


async def test_cancel_frees_seats_and_reopens_full_group(http, session):
    manager = await make_user(session, UserRole.manager)
    client = await make_client(session)
    group = await make_group(session, seats=2)
    await session.commit()
    h = staff_headers(manager)
    r = await http.post("/bookings", headers=h, json={
        "client_id": client.id, "group_id": group.id, "room_type": "double", "passengers_count": 2})
    booking_id = r.json()["id"]

    r = await http.post(f"/bookings/{booking_id}/cancel", headers=h, json={"reason": "Mijoz voz kechdi"})
    assert r.status_code == 200, r.text
    assert r.json()["booking"]["status"] == "cancelled"
    await session.refresh(group)
    assert group.reserved_seats == 0
    assert group.status == GroupStatus.open

    # Ikkinchi marta bekor qilib bo'lmaydi va joy ikki marta bo'shatilmaydi
    r = await http.post(f"/bookings/{booking_id}/cancel", headers=h, json={"reason": "yana"})
    assert r.status_code == 409


async def test_concurrent_bookings_cannot_oversell(session):
    """Ikki kishi bir vaqtda oxirgi joylarni olmoqchi: faqat bittasi muvaffaqiyatli (rejadagi 8.8)."""
    c1 = await make_client(session)
    c2 = await make_client(session)
    group = await make_group(session, seats=3)
    await session.commit()

    async def attempt(client_id: int):
        async with get_sessionmaker()() as s:
            await s.execute(text("SET LOCAL lock_timeout = '5s'"))
            try:
                b = await booking_service.create_booking(
                    s, client_id=client_id, group_id=group.id, room_type=RoomType.quad,
                    passengers_count=2, agent_id=None, created_by=None)
                await asyncio.sleep(0.2)  # qulfni ushlab turamiz — ikkinchisi kutadi
                await s.commit()
                return b.id
            except Conflict:
                await s.rollback()
                return None

    results = await asyncio.gather(attempt(c1.id), attempt(c2.id))
    assert sorted(r is None for r in results) == [False, True]
    g = await session.get(Group, group.id, populate_existing=True)
    assert g.reserved_seats == 2


async def test_client_booking_requires_consent(http, session):
    group = await make_group(session)
    client = await make_client(session, telegram_id=111)
    await session.commit()
    body = {"group_id": group.id, "room_type": "quad", "passengers_count": 1}

    r = await http.post("/me/bookings", headers=client_headers(client), json=body)
    assert r.status_code == 403

    from app.api.me import CURRENT_CONSENT_VERSION
    r = await http.post("/me/consent", headers=client_headers(client),
                        json={"version": CURRENT_CONSENT_VERSION})
    assert r.status_code == 204
    r = await http.post("/me/bookings", headers=client_headers(client), json=body)
    assert r.status_code == 201
    assert (await http.get("/me/bookings", headers=client_headers(client))).json()[0]["id"] == r.json()["id"]


async def test_referral_client_booking_goes_to_agent(http, session):
    agent = await make_agent(session)
    group = await make_group(session)
    client = await make_client(session, agent_id=agent.agent.id, telegram_id=222, consent=True)
    await session.commit()
    r = await http.post("/me/bookings", headers=client_headers(client),
                        json={"group_id": group.id, "room_type": "quad", "passengers_count": 2})
    assert r.json()["agent_id"] == agent.agent.id


async def test_agent_sees_only_own_bookings_and_clients(http, session):
    a1 = await make_agent(session)
    a2 = await make_agent(session)
    group = await make_group(session)
    c1 = await make_client(session, agent_id=a1.agent.id)
    c2 = await make_client(session, agent_id=a2.agent.id)
    await session.commit()

    r = await http.post("/bookings", headers=staff_headers(a1), json={
        "client_id": c1.id, "group_id": group.id, "room_type": "quad", "passengers_count": 1})
    assert r.status_code == 201 and r.json()["agent_id"] == a1.agent.id
    b1 = r.json()["id"]

    # Begona agentning mijoziga bron qilib bo'lmaydi
    r = await http.post("/bookings", headers=staff_headers(a1), json={
        "client_id": c2.id, "group_id": group.id, "room_type": "quad", "passengers_count": 1})
    assert r.status_code == 404

    assert [b["id"] for b in (await http.get("/bookings", headers=staff_headers(a2))).json()] == []
    assert (await http.get(f"/bookings/{b1}", headers=staff_headers(a2))).status_code == 404
    assert (await http.get(f"/clients/{c1.id}", headers=staff_headers(a2))).status_code == 404
    assert [c["id"] for c in (await http.get("/clients", headers=staff_headers(a2))).json()] == [c2.id]


async def test_agent_cannot_cancel_or_manage_groups(http, session):
    agent = await make_agent(session)
    group = await make_group(session)
    await session.commit()
    h = staff_headers(agent)
    assert (await http.patch(f"/groups/{group.id}", headers=h, json={"total_seats": 99})).status_code == 403
    assert (await http.post("/bookings/1/cancel", headers=h, json={"reason": "abc"})).status_code == 403


async def test_group_seats_cannot_go_below_reserved(http, session):
    manager = await make_user(session, UserRole.manager)
    client = await make_client(session)
    group = await make_group(session, seats=10)
    await session.commit()
    h = staff_headers(manager)
    await http.post("/bookings", headers=h, json={
        "client_id": client.id, "group_id": group.id, "room_type": "quad", "passengers_count": 6})
    r = await http.patch(f"/groups/{group.id}", headers=h, json={"total_seats": 5})
    assert r.status_code == 409
    r = await http.patch(f"/groups/{group.id}", headers=h, json={"total_seats": 6})
    assert r.json()["status"] == "full"
    r = await http.patch(f"/groups/{group.id}", headers=h, json={"total_seats": 8})
    assert r.json()["status"] == "open" and r.json()["free_seats"] == 2


async def test_public_catalog_min_price_is_numeric(http, session):
    """Narxlar JSON'da satr: "950" < "1450" matn sifatida emas, raqam sifatida solishtirilishi kerak."""
    await make_group(session, prices={"quad": "950", "double": "1450"})
    past = await make_group(session, days_ahead=-5)
    await session.commit()
    pkgs = (await http.get("/public/packages")).json()
    assert Decimal(pkgs[0]["min_price"]) == Decimal("950")
    assert len(pkgs[0]["groups"]) == 1 and pkgs[0]["groups"][0]["free_seats"] == 45
    detail = (await http.get(f"/public/packages/{past.package_id}")).json()
    assert detail["groups"] == []  # o'tib ketgan guruh ko'rsatilmaydi


async def test_cannot_book_departed_date(session):
    client = await make_client(session)
    group = await make_group(session, days_ahead=1)
    await session.commit()
    try:
        await booking_service.create_booking(
            session, client_id=client.id, group_id=group.id, room_type=RoomType.quad,
            passengers_count=1, agent_id=None, created_by=None, today=date.today() + timedelta(days=2))
        raise AssertionError("xato kutilgan edi")
    except Conflict:
        await session.rollback()


async def test_list_search_and_detail(http, session):
    manager = await make_user(session, UserRole.manager)
    cashier = await make_user(session, UserRole.cashier)
    agent = await make_agent(session)
    group = await make_group(session)
    c1 = await make_client(session, phone="+998901112233")
    c1.full_name = "Karim Toshmatov"
    c2 = await make_client(session, agent_id=agent.agent.id)
    c2.full_name = "Nodira Aliyeva"
    await session.commit()
    h = staff_headers(manager)
    b1 = (await http.post("/bookings", headers=h, json={
        "client_id": c1.id, "group_id": group.id, "room_type": "quad", "passengers_count": 2})).json()
    await http.post("/bookings", headers=h, json={
        "client_id": c2.id, "group_id": group.id, "room_type": "double", "passengers_count": 1})

    r = await http.get("/bookings", headers=h)
    assert r.headers["X-Total-Count"] == "2"
    first = r.json()[1]
    assert first["client_name"] == "Karim Toshmatov" and first["package_name"] == "Standart 14 kun"
    assert r.json()[0]["agent_name"] == agent.full_name

    for q, expected in [("karim", [b1["id"]]), ("1112233", [b1["id"]]), (b1["code"], [b1["id"]]),
                        ("yo'q-odam", [])]:
        got = [b["id"] for b in (await http.get("/bookings", headers=h, params={"q": q})).json()]
        assert got == expected, q

    await http.post(f"/bookings/{b1['id']}/payments", headers=staff_headers(cashier),
                    json={"amount": "1000", "currency": "USD", "method": "cash"})
    d = (await http.get(f"/bookings/{b1['id']}", headers=h)).json()
    assert d["client_phone"] == "+998901112233" and d["group_status"] == "open"
    assert [(p["amount"], p["received_by_name"], p["client_name"]) for p in d["payments"]] == [
        ("1000.00", "cashier test", "Karim Toshmatov")]
    assert d["commission"] is None


async def test_groups_list_has_package_and_prices(http, session):
    manager = await make_user(session, UserRole.manager)
    await make_group(session)
    await session.commit()
    g = (await http.get("/groups", headers=staff_headers(manager))).json()[0]
    assert g["package_name"] == "Standart 14 kun" and g["currency"] == "USD"
    assert g["prices"]["quad"] == "1450"
    r = await http.post("/groups", headers=staff_headers(manager), json={
        "package_id": g["package_id"], "departure_date": "2030-01-01", "return_date": "2030-01-14",
        "total_seats": 10, "room_prices": {"quad": 999}})
    assert r.status_code == 201 and r.json()["prices"] == {"quad": "999"}


async def test_client_booking_saves_notes_and_passport_name(http, session):
    group = await make_group(session)
    client = await make_client(session, telegram_id=333, consent=True)
    await session.commit()
    r = await http.post("/me/bookings", headers=client_headers(client), json={
        "group_id": group.id, "room_type": "quad", "passengers_count": 1,
        "full_name": "  ALIYEV VALI  ", "notes": "  Aravacha kerak ",
    })
    assert r.status_code == 201
    assert r.json()["notes"] == "Aravacha kerak"
    me = (await http.get("/me", headers=client_headers(client))).json()
    assert me["full_name"] == "ALIYEV VALI"
    # Bo'sh izoh saqlanmaydi, ism berilmasa o'zgarmaydi
    r = await http.post("/me/bookings", headers=client_headers(client), json={
        "group_id": group.id, "room_type": "quad", "passengers_count": 1, "notes": "   ",
    })
    assert r.json()["notes"] is None
    assert (await http.get("/me", headers=client_headers(client))).json()["full_name"] == "ALIYEV VALI"


async def test_me_returns_consent_text_and_version(http, session):
    from app.api.me import CURRENT_CONSENT_VERSION
    client = await make_client(session, telegram_id=444)
    await session.commit()
    me = (await http.get("/me", headers=client_headers(client))).json()
    assert me["consent_required"] is True
    assert me["consent_version"] == CURRENT_CONSENT_VERSION
    assert "Saudiya" in me["consent_text"]


async def test_public_booking_rules(http, session):
    r = await http.get("/public/booking-rules")
    assert r.status_code == 200
    body = r.json()
    assert body["hold_hours"] == 48
    assert body["prepayment_mode"] in ("percent", "per_passenger")
    assert Decimal(body["prepayment_value"]) > 0
    assert body["full_payment_days"] >= 0


async def test_public_contacts(http, session, monkeypatch):
    from app.config import get_settings

    s = get_settings()
    monkeypatch.setattr(s, "office_address", "  ")
    monkeypatch.setattr(s, "bot_username", "@Hikmat_test_bot")
    body = (await http.get("/public/contacts")).json()
    # Standart: Hikmat Travel raqamlari va Instagram; kanal havolasi berilmagan — ko'rsatilmaydi
    assert body["phones"] == ["+998 93 655 09 23", "+998 94 406 50 70"]
    assert body["phone"] == "+998 93 655 09 23"
    assert body["instagram"] == "saidmuborak"
    assert body["telegram_channel"] is None and body["telegram_channel_title"] is None
    assert body["bot_username"] == "Hikmat_test_bot" and body["address"] is None
    assert body["note"]

    director = await make_user(session, UserRole.director)
    manager = await make_user(session, UserRole.manager)
    await session.commit()
    payload = {"phones": ["93 655 09 23", "", "+998 (94) 406-50-70"], "instagram": "https://www.instagram.com/hikmat.travel/",
               "telegram_channel": "https://t.me/hikmat_news", "telegram_channel_title": "Yangiliklar",
               "address": "Toshkent, Chilonzor", "note": "Niyatlaringiz ijobat bo'lsin."}
    assert (await http.put("/settings/contacts", headers=staff_headers(manager), json=payload)).status_code == 403
    r = await http.put("/settings/contacts", headers=staff_headers(director), json=payload)
    assert r.status_code == 200, r.text
    assert r.json()["phones"] == ["+998 93 655 09 23", "+998 94 406 50 70"]
    assert r.json()["instagram"] == "hikmat.travel" and r.json()["telegram_channel"] == "hikmat_news"

    body = (await http.get("/public/contacts")).json()
    assert body["telegram_channel"] == "hikmat_news" and body["telegram_channel_title"] == "Yangiliklar"
    assert body["address"] == "Toshkent, Chilonzor"

    bad = {**payload, "instagram": "yomon nom!"}
    assert (await http.put("/settings/contacts", headers=staff_headers(director), json=bad)).status_code == 400
    bad = {**payload, "phones": ["12345"]}
    assert (await http.put("/settings/contacts", headers=staff_headers(director), json=bad)).status_code == 400


async def test_payment_info_and_usd_rate_public(http, session):
    director = await make_user(session, UserRole.director)
    cashier = await make_user(session, UserRole.cashier)
    await session.commit()
    assert (await http.get("/public/payment-info")).json() is None  # kiritilmagan — ko'rsatilmaydi

    payload = {"card_number": "8600 1234-5678 9012", "card_holder": " HIKMAT TRAVEL MCHJ ", "bank_details": "", "note": "Chekni botga yuboring"}
    assert (await http.put("/settings/payment-info", headers=staff_headers(cashier), json=payload)).status_code == 403
    r = await http.put("/settings/payment-info", headers=staff_headers(director), json=payload)
    assert r.status_code == 200, r.text
    assert r.json()["card_number"] == "8600 1234 5678 9012" and r.json()["card_holder"] == "HIKMAT TRAVEL MCHJ"
    pub = (await http.get("/public/payment-info")).json()
    assert pub == {"card_number": "8600 1234 5678 9012", "card_holder": "HIKMAT TRAVEL MCHJ", "bank_details": None,
                   "note": "Chekni botga yuboring"}
    bad = {**payload, "card_number": "1234"}
    assert (await http.put("/settings/payment-info", headers=staff_headers(director), json=bad)).status_code == 400

    # Kurs ochiq bron qoidalarida (so'mda taxminiy narx uchun)
    assert (await http.get("/public/booking-rules")).json()["usd_rate"] is None
    s = await http.get("/settings", headers=staff_headers(director))
    body = {**s.json(), "usd_rate": "12800"}
    assert (await http.put("/settings", headers=staff_headers(director), json=body)).status_code == 200
    assert float((await http.get("/public/booking-rules")).json()["usd_rate"]) == 12800
