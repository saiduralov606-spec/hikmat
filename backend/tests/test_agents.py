from decimal import Decimal

from app.models.enums import UserRole
from tests.factories import make_agent, make_client, make_group, make_user, staff_headers


async def _paid_agent_booking(http, session, agent, cashier, amount="1450"):
    group = await make_group(session)
    client = await make_client(session, agent_id=agent.agent.id)
    await session.commit()
    b = (await http.post("/bookings", headers=staff_headers(agent), json={
        "client_id": client.id, "group_id": group.id, "room_type": "quad", "passengers_count": 1})).json()
    r = await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(cashier),
                        json={"amount": amount, "currency": "USD", "method": "cash"})
    assert r.status_code == 201, r.text
    return b


async def test_director_creates_and_edits_agent(http, session):
    director = await make_user(session, UserRole.director)
    await session.commit()
    h = staff_headers(director)
    r = await http.post("/agents", headers=h, json={
        "full_name": "Anvar Toshmatov", "phone": "90 111 22 33", "password": "agent-parol-1",
        "commission_type": "percent", "commission_value": "5", "referral_code": "Anvar_1"})
    assert r.status_code == 201, r.text
    a = r.json()
    assert (a["phone"], a["referral_code"], a["is_active"]) == ("+998901112233", "anvar_1", True)

    # Yangi agent o'z paroli bilan kiradi
    r = await http.post("/auth/login", json={"phone": "901112233", "password": "agent-parol-1"})
    assert r.status_code == 200 and r.json()["role"] == "agent"

    dup = await http.post("/agents", headers=h, json={
        "full_name": "Xasan", "phone": "+998901112233", "password": "12345678",
        "commission_type": "fixed", "commission_value": "50"})
    assert dup.status_code == 409
    bad = await http.post("/agents", headers=h, json={
        "full_name": "Yangi", "phone": "901112244", "password": "12345678",
        "commission_type": "percent", "commission_value": "80"})
    assert bad.status_code == 422  # foiz juda katta

    r = await http.patch(f"/agents/{a['id']}", headers=h, json={"commission_type": "fixed", "commission_value": "120"})
    assert (r.json()["commission_type"], r.json()["commission_value"]) == ("fixed", "120.00")
    assert (await http.patch(f"/agents/{a['id']}", headers=h, json={"commission_type": "percent"})).status_code == 400

    # O'chirilgan agent kira olmaydi
    await http.patch(f"/agents/{a['id']}", headers=h, json={"is_active": False})
    r = await http.post("/auth/login", json={"phone": "901112233", "password": "agent-parol-1"})
    assert r.status_code in (401, 403)

    manager = await make_user(session, UserRole.manager)
    await session.commit()
    assert (await http.get("/agents", headers=staff_headers(manager))).status_code == 403


async def test_commission_approve_and_pay_flow(http, session):
    director = await make_user(session, UserRole.director)
    cashier = await make_user(session, UserRole.cashier)
    agent = await make_agent(session, percent=Decimal("5"))
    other = await make_agent(session, fixed=Decimal("100"))
    await session.commit()
    await _paid_agent_booking(http, session, agent, cashier)
    await _paid_agent_booking(http, session, other, cashier)

    items = (await http.get("/commissions", headers=staff_headers(director))).json()
    assert len(items) == 2
    mine = (await http.get("/commissions", headers=staff_headers(agent))).json()
    assert len(mine) == 1 and mine[0]["amount"] == "72.50" and mine[0]["status"] == "calculated"
    cid = mine[0]["id"]

    # Kassir tasdiqlanmagan komissiyani to'lay olmaydi va tasdiqlay olmaydi
    assert (await http.post("/commissions/pay", headers=staff_headers(cashier), json={"ids": [cid]})).status_code == 409
    assert (await http.post("/commissions/approve", headers=staff_headers(cashier), json={"ids": [cid]})).status_code == 403
    assert (await http.post("/commissions/approve", headers=staff_headers(agent), json={"ids": [cid]})).status_code == 403

    r = await http.post("/commissions/approve", headers=staff_headers(director), json={"ids": [i["id"] for i in items]})
    assert r.status_code == 200 and {i["status"] for i in r.json()} == {"approved"}
    assert (await http.post("/commissions/approve", headers=staff_headers(director), json={"ids": [cid]})).status_code == 409

    r = await http.post("/commissions/pay", headers=staff_headers(cashier), json={"ids": [cid]})
    assert r.json()[0]["status"] == "paid" and r.json()[0]["paid_at"]

    agents = {a["id"]: a for a in (await http.get("/agents", headers=staff_headers(director))).json()}
    a = agents[agent.agent.id]
    assert (a["bookings_count"], a["clients_count"]) == (1, 1)
    assert a["sales"] == [{"currency": "USD", "amount": "1450.00"}]
    assert a["commission_paid"] == [{"currency": "USD", "amount": "72.50"}] and a["commission_due"] == []
    assert agents[other.agent.id]["commission_due"] == [{"currency": "USD", "amount": "100.00"}]

    assert (await http.post("/commissions/pay", headers=staff_headers(cashier), json={"ids": [999]})).status_code == 404


async def test_cannot_approve_when_booking_no_longer_paid(http, session):
    director = await make_user(session, UserRole.director)
    cashier = await make_user(session, UserRole.cashier)
    agent = await make_agent(session)
    await session.commit()
    b = await _paid_agent_booking(http, session, agent, cashier)
    # Pulning bir qismi qaytarildi — bron endi to'liq to'lanmagan
    await http.post(f"/bookings/{b['id']}/refunds", headers=staff_headers(cashier),
                    json={"amount": "100", "currency": "USD", "method": "cash", "comment": "qisman qaytarish"})
    cid = (await http.get("/commissions", headers=staff_headers(director))).json()[0]["id"]
    r = await http.post("/commissions/approve", headers=staff_headers(director), json={"ids": [cid]})
    assert r.status_code == 409 and "to'liq to'lanmagan" in r.json()["detail"]


async def test_agent_home_shows_own_link_and_month_results(http, session, monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "bot_username", "Hikmat_test_bot")
    agent = await make_agent(session, code="anvar")
    other = await make_agent(session, code="boshqa")
    cashier = await make_user(session, UserRole.cashier)
    await make_client(session, agent_id=other.agent.id)  # boshqa agentniki — hisoblanmaydi
    await session.commit()
    await _paid_agent_booking(http, session, agent, cashier, amount="500")

    r = await http.get("/agents/me", headers=staff_headers(agent))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["agent"]["referral_link"] == "https://t.me/Hikmat_test_bot?start=ag_anvar"
    assert body["agent"]["id"] == agent.agent.id
    assert body["new_clients_month"] == 1
    assert (body["month_bookings"], body["month_passengers"]) == (1, 1)
    assert body["month_sales"] == [{"currency": "USD", "amount": "1450.00"}]
    assert body["month_paid"] == [{"currency": "USD", "amount": "500.00"}]


async def test_agent_home_only_for_agents(http, session):
    director = await make_user(session, UserRole.director)
    await session.commit()
    r = await http.get("/agents/me", headers=staff_headers(director))
    assert r.status_code == 403
