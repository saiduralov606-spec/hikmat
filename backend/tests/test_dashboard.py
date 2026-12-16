"""Dashboard: hamma raqam bazadan; daromad faqat tasdiqlangan to'lovlardan, Toshkent vaqti bilan."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.models.enums import Currency, UserRole
from app.services import dashboard_service as ds
from app.services.errors import ServiceError
from app.services.settings_service import save_usd_rate
from tests.factories import make_agent, make_client, make_group, make_user, staff_headers


async def _book(http, user, client, group, n, room="quad"):
    r = await http.post("/bookings", headers=staff_headers(user), json={
        "client_id": client.id, "group_id": group.id, "room_type": room, "passengers_count": n})
    assert r.status_code == 201, r.text
    return r.json()


async def _pay(http, user, booking, amount, currency="USD", usd_rate=None):
    body = {"amount": str(amount), "currency": currency, "method": "cash"}
    if usd_rate:
        body["usd_rate"] = str(usd_rate)
    r = await http.post(f"/bookings/{booking['id']}/payments", headers=staff_headers(user), json=body)
    assert r.status_code == 201, r.text
    return r.json()


async def _overview(http, user, **params) -> dict:
    r = await http.get("/dashboard/overview", headers=staff_headers(user), params=params)
    assert r.status_code == 200, r.text
    return r.json()


def D(v) -> Decimal:
    return Decimal(str(v))


async def test_overview_numbers(http, session):
    director = await make_user(session, UserRole.director)
    cashier = await make_user(session, UserRole.cashier)
    anvar = await make_agent(session)  # 5%
    bobur = await make_agent(session)
    group = await make_group(session, seats=45)  # quad 1450
    c1 = await make_client(session, agent_id=anvar.agent.id)
    c2 = await make_client(session, agent_id=bobur.agent.id)
    c3 = await make_client(session)
    c4 = await make_client(session)
    await session.commit()

    b1 = await _book(http, anvar, c1, group, 3)  # 4350
    b2 = await _book(http, bobur, c2, group, 1)  # 1450
    b3 = await _book(http, director, c3, group, 2)  # 2900 — to'lovsiz, YANGI
    b4 = await _book(http, director, c4, group, 1)  # bekor qilinadi

    await _pay(http, cashier, b1, 1300)  # 30% dan kam: hali YANGI
    await _pay(http, cashier, b2, 1450)  # to'liq to'landi -> Bobur komissiyasi 72.50
    await _pay(http, cashier, b1, 1280000, "UZS", 12800)  # = $100 -> jami 1400, TASDIQLANDI
    pending = await _pay(http, anvar, b1, 200)  # agent kiritdi — tasdiq kutadi, daromad emas
    rejected = await _pay(http, cashier, b3, 300)  # keyin rad etiladi
    r = await http.post(f"/payments/{rejected['id']}/reject", headers=staff_headers(director),
                        json={"reason": "xato kiritilgan"})
    assert r.status_code == 200
    await http.post(f"/bookings/{b4['id']}/cancel", headers=staff_headers(director), json={"reason": "voz kechdi"})
    # Qaytarish va to'langan komissiya — xarajat
    comm = (await http.get("/commissions", headers=staff_headers(director))).json()
    assert [D(c["amount"]) for c in comm] == [D("72.50")]
    r = await http.post("/commissions/approve", headers=staff_headers(director), json={"ids": [comm[0]["id"]]})
    assert r.status_code == 200, r.text
    await http.post(f"/bookings/{b2['id']}/refunds", headers=staff_headers(cashier),
                    json={"amount": "450", "currency": "USD", "method": "cash", "comment": "qisman"})
    # Qaytarishdan keyin b2 to'liq to'lanmagan — komissiyani to'lab bo'lmaydi
    assert (await http.post("/commissions/pay", headers=staff_headers(director),
                            json={"ids": [comm[0]["id"]]})).status_code == 409
    await _pay(http, cashier, b2, 450)
    r = await http.post("/commissions/pay", headers=staff_headers(director), json={"ids": [comm[0]["id"]]})
    assert r.status_code == 200, r.text

    # b1 ning to'lov muddati o'tib ketgan bo'lsin
    await session.execute(text("UPDATE bookings SET payment_due_date = :d WHERE id = :id"),
                          {"d": date.today() - timedelta(days=3), "id": b1["id"]})
    await session.commit()

    d = await _overview(http, director, period="today")
    h, k = d["hero"], d["kpis"]
    assert d["currency"] == "USD" and d["rate_missing"] is False
    # Tushum: 1300 + 1450 + 100 + 450 = 3300. Tasdiq kutayotgan 200 va rad etilgan 300 kirmaydi
    assert D(h["revenue"]) == D(h["today_revenue"]) == D("3300")
    assert D(h["refunds"]) == D("450") and D(h["commissions_paid"]) == D("72.50")
    assert D(h["expenses"]) == D("522.50") and D(h["net"]) == D("2777.50")
    assert D(h["prev_revenue"]) == 0 and h["change_pct"] is None

    # Qarz: faqat b1 (4350 − 1400). b3 YANGI, b4 bekor — kirmaydi
    assert D(k["debt"]) == D("2950") and k["debtors"] == 1 and k["overdue"] == 1
    assert d["debtors"][0]["code"] == b1["code"] and d["debtors"][0]["overdue"] is True
    assert k["pending_count"] == 1 and D(k["pending_amount"]) == D("200")
    assert k["docs_stage"] == 2 and k["docs_incomplete"] == 2  # b1, b2: yo'lovchi kiritilmagan
    assert k["new_bookings_today"] == k["new_bookings_period"] == 4
    assert k["clients_total"] == k["clients_new_period"] == 4
    assert (k["active_bookings"], k["active_passengers"]) == (3, 6)  # bekor qilingan b4 kirmaydi

    statuses = {s["status"]: s["count"] for s in d["statuses"]}
    assert [s["status"] for s in d["statuses"]][:2] == ["new", "confirmed"]
    assert (statuses["new"], statuses["confirmed"], statuses["cancelled"]) == (1, 2, 1)
    assert d["payment_split"] == {"paid": 1, "partial": 1, "unpaid": 1}

    g = d["groups"][0]
    assert (g["reserved_seats"], g["free_seats"], g["total_seats"], D(g["fill_pct"])) == (6, 39, 45, D("13.3"))

    # Agentlar savdo summasi bo'yicha: Anvar ($4350) > Bobur ($1450)
    top = [(a["rank"], a["agent_id"], a["clients"], a["bookings"], D(a["sales"]), D(a["commission"]))
           for a in d["agents"]]
    assert top == [(1, anvar.agent.id, 1, 1, D("4350"), 0), (2, bobur.agent.id, 1, 1, D("1450"), D("72.50"))]

    # Grafik: bugungi nuqta hero bilan bir xil; "Bugun" filtri bilan ham 14 kun ko'rinadi
    assert d["granularity"] == "day" and len(d["series"]) == 14
    last = d["series"][-1]
    assert last["start"] == date.today().isoformat()
    assert (D(last["revenue"]), D(last["expenses"]), D(last["net"])) == (D("3300"), D("522.50"), D("2777.50"))
    assert all(D(p["revenue"]) == 0 for p in d["series"][:-1])


async def test_compare_with_previous_period(http, session):
    director = await make_user(session, UserRole.director)
    cashier = await make_user(session, UserRole.cashier)
    group = await make_group(session, prices={"quad": "1000"})
    client = await make_client(session)
    await session.commit()
    b = await _book(http, director, client, group, 2)  # 2000
    p_old = await _pay(http, cashier, b, 400)
    await _pay(http, cashier, b, 600)
    # Birinchi to'lov kecha (Toshkent vaqti 23:30) tasdiqlangan bo'lsin
    y = date.today() - timedelta(days=1)
    yesterday_late = datetime(y.year, y.month, y.day, 18, 30, tzinfo=UTC)  # = 23:30 Toshkent
    await session.execute(text("UPDATE payments SET confirmed_at = :t WHERE id = :id"),
                          {"t": yesterday_late, "id": p_old["id"]})
    await session.commit()

    d = await _overview(http, director, period="today")
    assert D(d["hero"]["revenue"]) == D("600") and D(d["hero"]["prev_revenue"]) == D("400")
    assert D(d["hero"]["change_pct"]) == D("50.0")
    assert [D(p["revenue"]) for p in d["series"][-2:]] == [D("400"), D("600")]

    # Oylik qadam: yil filtri bilan
    d = await _overview(http, director, period="year")
    assert d["granularity"] == "month" and len(d["series"]) >= 12
    assert D(d["series"][-1]["revenue"]) == (D("1000") if y.month == date.today().month else D("600"))


async def test_uzs_bookings_need_rate(http, session):
    director = await make_user(session, UserRole.director)
    cashier = await make_user(session, UserRole.cashier)
    group = await make_group(session, prices={"quad": "12800000"}, currency=Currency.UZS)
    client = await make_client(session)
    await session.commit()
    b = await _book(http, director, client, group, 1)
    await _pay(http, cashier, b, 6400000, "UZS")  # bron so'mda, to'lovda kurs yo'q

    d = await _overview(http, director, period="today")
    assert d["rate_missing"] is True and D(d["hero"]["revenue"]) == 0

    await save_usd_rate(session, Decimal("12800"))
    await session.commit()
    d = await _overview(http, director, period="today")
    assert d["rate_missing"] is False and D(d["usd_rate"]) == D("12800")
    assert D(d["hero"]["revenue"]) == D("500") and D(d["kpis"]["debt"]) == D("500")


async def test_custom_range_and_validation(http, session):
    director = await make_user(session, UserRole.director)
    await session.commit()
    today = date.today()
    d = await _overview(http, director, period="custom", start=str(today - timedelta(days=9)), end=str(today))
    assert (d["start"], d["end"]) == (str(today - timedelta(days=9)), str(today))
    assert (d["prev_start"], d["prev_end"]) == (str(today - timedelta(days=19)), str(today - timedelta(days=10)))
    d = await _overview(http, director, period="custom", start=str(today - timedelta(days=9)), end=str(today),
                        granularity="week")
    assert d["granularity"] == "week" and len(d["series"]) == 12

    h = staff_headers(director)
    bad = [
        {"period": "custom"},
        {"period": "custom", "start": str(today), "end": str(today - timedelta(days=1))},
        {"period": "custom", "start": str(today - timedelta(days=2000)), "end": str(today)},
        {"period": "custom", "start": str(today - timedelta(days=700)), "end": str(today), "granularity": "day"},
    ]
    for params in bad:
        r = await http.get("/dashboard/overview", headers=h, params=params)
        assert r.status_code == 400, (params, r.text)


def test_period_presets():
    t = date(2027, 3, 31)  # chorshanba
    p = ds.resolve_period(ds.Preset.month, t)
    assert (p.start, p.end, p.prev_start, p.prev_end) == (date(2027, 3, 1), t, date(2027, 2, 1), date(2027, 2, 28))
    p = ds.resolve_period(ds.Preset.week, t)
    assert (p.start, p.prev_start, p.prev_end) == (date(2027, 3, 29), date(2027, 3, 22), date(2027, 3, 24))
    p = ds.resolve_period(ds.Preset.last_month, t)
    assert (p.start, p.end, p.prev_start, p.prev_end) == (
        date(2027, 2, 1), date(2027, 2, 28), date(2027, 1, 1), date(2027, 1, 31))
    p = ds.resolve_period(ds.Preset.year, date(2028, 2, 29))
    assert (p.start, p.prev_start, p.prev_end) == (date(2028, 1, 1), date(2027, 1, 1), date(2027, 2, 28))
    p = ds.resolve_period(ds.Preset.last_month, date(2027, 1, 15))
    assert (p.start, p.end) == (date(2026, 12, 1), date(2026, 12, 31))
    with pytest.raises(ServiceError):
        ds.resolve_period(ds.Preset.custom, t, None, t)
    assert ds.bucket_of(date(2027, 3, 31), ds.Granularity.week) == date(2027, 3, 29)


async def test_agent_cannot_see_dashboard(http, session):
    agent = await make_agent(session)
    await session.commit()
    assert (await http.get("/dashboard/overview", headers=staff_headers(agent))).status_code == 403
