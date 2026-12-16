import io
from datetime import date, timedelta
from decimal import Decimal

from openpyxl import load_workbook
from sqlalchemy import select

from app.models import AuditLog
from app.models.enums import UserRole
from app.services.document_service import add_months
from tests.factories import make_agent, make_client, make_group, make_user, staff_headers


async def test_settings_affect_new_bookings(http, session):
    director = await make_user(session, UserRole.director)
    cashier = await make_user(session, UserRole.cashier)
    group = await make_group(session)
    client = await make_client(session)
    await session.commit()
    h = staff_headers(director)

    s = (await http.get("/settings", headers=staff_headers(cashier))).json()
    assert (s["hold_hours"], s["prepayment_mode"], s["full_payment_days"], s["usd_rate"]) == (48, "percent", 30, None)
    assert (await http.put("/settings", headers=staff_headers(cashier), json=s)).status_code == 403
    bad = {**s, "prepayment_value": "150"}
    assert (await http.put("/settings", headers=h, json=bad)).status_code == 400

    r = await http.put("/settings", headers=h, json={
        "hold_hours": 24, "prepayment_mode": "per_passenger", "prepayment_value": "500",
        "full_payment_days": 45, "usd_rate": "12850"})
    assert r.status_code == 200, r.text
    assert r.json()["usd_rate"] == "12850"

    b = (await http.post("/bookings", headers=h, json={
        "client_id": client.id, "group_id": group.id, "room_type": "quad", "passengers_count": 2})).json()
    assert b["payment_due_date"] == str(group.departure_date - timedelta(days=45))
    # Oldindan to'lov: 2 kishi x $500 = $1000
    await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(cashier),
                    json={"amount": "999", "currency": "USD", "method": "cash"})
    assert (await http.get(f"/bookings/{b['id']}", headers=h)).json()["status"] == "new"
    await http.post(f"/bookings/{b['id']}/payments", headers=staff_headers(cashier),
                    json={"amount": "1", "currency": "USD", "method": "cash"})
    assert (await http.get(f"/bookings/{b['id']}", headers=h)).json()["status"] == "confirmed"


async def test_staff_management_guards(http, session):
    director = await make_user(session, UserRole.director)
    await session.commit()
    h = staff_headers(director)
    r = await http.post("/users", headers=h, json={
        "full_name": "Kassir Karimova", "phone": "93 555 11 22", "role": "cashier", "password": "kassir-123"})
    assert r.status_code == 201
    uid = r.json()["id"]
    assert (await http.post("/auth/login", json={"phone": "935551122", "password": "kassir-123"})).status_code == 200
    assert (await http.post("/users", headers=h, json={
        "full_name": "Agent", "phone": "93 555 11 23", "role": "agent", "password": "12345678"})).status_code == 400

    r = await http.patch(f"/users/{uid}", headers=h, json={"role": "manager"})
    assert r.json()["role"] == "manager"
    # O'zini o'chira olmaydi, oxirgi direktorni ham
    assert (await http.patch(f"/users/{director.id}", headers=h, json={"is_active": False})).status_code == 400
    assert (await http.patch(f"/users/{director.id}", headers=h, json={"role": "cashier"})).status_code == 400
    await http.patch(f"/users/{uid}", headers=h, json={"is_active": False})
    assert (await http.post("/auth/login", json={"phone": "935551122", "password": "kassir-123"})).status_code != 200
    staff = (await http.get("/users", headers=h)).json()
    assert {s["role"] for s in staff} == {"director", "manager"}


def _rows(content: bytes, sheet=0) -> list[list]:
    ws = load_workbook(io.BytesIO(content)).worksheets[sheet]
    return [list(r) for r in ws.iter_rows(min_row=5, values_only=True)]


async def test_group_visa_rooming_reports(http, session):
    manager = await make_user(session, UserRole.manager)
    cashier = await make_user(session, UserRole.cashier)
    group = await make_group(session)
    c1, c2 = await make_client(session), await make_client(session)
    await session.commit()
    h = staff_headers(manager)
    b1 = (await http.post("/bookings", headers=h, json={
        "client_id": c1.id, "group_id": group.id, "room_type": "quad", "passengers_count": 2})).json()
    await http.post("/bookings", headers=h, json={
        "client_id": c2.id, "group_id": group.id, "room_type": "double", "passengers_count": 1})
    await http.post(f"/bookings/{b1['id']}/passengers", headers=h, json={
        "full_name": "Karimov Karim", "gender": "male", "birth_date": "1970-01-02",
        "passport_number": "FA1234567", "passport_expiry": str(add_months(group.departure_date, 3))})

    r = await http.get("/reports/group.xlsx", headers=h, params={"group_id": group.id})
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/vnd.openxml")
    assert "attachment" in r.headers["content-disposition"]
    rows = _rows(r.content)
    assert [row[1] for row in rows[:2]] == [b1["code"], rows[1][1]] and rows[2][1] == "Jami" and rows[2][4] == 3

    rows = _rows((await http.get("/reports/visa.xlsx", headers=h, params={"group_id": group.id})).content)
    assert len(rows) == 1
    assert rows[0][1:3] == ["KARIMOV KARIM", "M"] and rows[0][4] == "FA1234567" and rows[0][6] == "YO'Q"

    rows = _rows((await http.get("/reports/rooming.xlsx", headers=h, params={"group_id": group.id})).content)
    assert [(r[0], r[3]) for r in rows] == [("4 kishilik", "KARIMOV KARIM"), ("4 kishilik", "(kiritilmagan)"),
                                           ("2 kishilik", "(kiritilmagan)")]

    assert (await http.get("/reports/visa.xlsx", headers=staff_headers(cashier), params={"group_id": group.id})).status_code == 403
    assert (await http.get("/reports/visa.xlsx", headers=h, params={"group_id": 999})).status_code == 404
    logs = (await session.execute(select(AuditLog).where(AuditLog.action == "report.export"))).scalars().all()
    assert sorted(log.new_value["type"] for log in logs) == ["group", "rooming", "visa"]


async def test_payments_and_commissions_reports(http, session):
    director = await make_user(session, UserRole.director)
    cashier = await make_user(session, UserRole.cashier)
    agent = await make_agent(session, percent=Decimal("5"))
    group = await make_group(session)
    client = await make_client(session, agent_id=agent.agent.id)
    await session.commit()
    b = (await http.post("/bookings", headers=staff_headers(agent), json={
        "client_id": client.id, "group_id": group.id, "room_type": "quad", "passengers_count": 1})).json()
    hc = staff_headers(cashier)
    await http.post(f"/bookings/{b['id']}/payments", headers=hc,
                    json={"amount": "12800000", "currency": "UZS", "usd_rate": "12800", "method": "cash"})
    await http.post(f"/bookings/{b['id']}/payments", headers=hc,
                    json={"amount": "450", "currency": "USD", "method": "card"})
    await http.post(f"/bookings/{b['id']}/refunds", headers=hc,
                    json={"amount": "50", "currency": "USD", "method": "cash", "comment": "qaytarish"})

    today = date.today()
    params = {"date_from": str(today - timedelta(days=1)), "date_to": str(today)}
    r = await http.get("/reports/payments.xlsx", headers=hc, params=params)
    assert r.status_code == 200
    rows = [row for row in _rows(r.content) if any(v is not None for v in row)]
    assert [row[3] for row in rows[:3]] == ["Kirim", "Kirim", "Qaytarish"]
    assert rows[2][4] == -50
    totals = {row[3]: row[4] for row in rows[3:]}
    assert totals == {"Jami (USD)": 400, "Jami (UZS)": 12800000}

    assert (await http.get("/reports/commissions.xlsx", headers=hc, params=params)).status_code == 403
    r = await http.get("/reports/commissions.xlsx", headers=staff_headers(director), params=params)
    rows = _rows(r.content)
    assert rows[0][4] == 72.5 and rows[0][6] == "Hisoblangan"
    assert _rows(r.content, 1)[0][2] == 72.5
    bad = {"date_from": str(today), "date_to": str(today - timedelta(days=3))}
    assert (await http.get("/reports/payments.xlsx", headers=hc, params=bad)).status_code == 400
