"""Xodimni Telegram'ga ulash va xodimlarga ish xabarlari."""

import time
from types import SimpleNamespace

from sqlalchemy import select

from app.models import AuditLog, Client, Notification, User
from app.models.enums import NotificationStatus, UserRole
from app.services import staff_telegram_service as sts
from app.worker import jobs
from tests.conftest import TEST_INTERNAL_KEY
from tests.factories import (
    client_headers,
    make_agent,
    make_client,
    make_group,
    make_user,
    staff_headers,
)

KEY = {"X-Internal-Key": TEST_INTERNAL_KEY}


def _code(url: str) -> str:
    return url.split("?start=", 1)[1]


async def _link(http, telegram_id: int, code: str) -> dict:
    r = await http.post("/internal/staff-telegram", headers=KEY, json={"telegram_id": telegram_id, "code": code})
    assert r.status_code == 200
    return r.json()


async def test_staff_links_telegram_via_bot(http, session, monkeypatch):
    monkeypatch.setattr(sts, "get_settings", lambda: SimpleNamespace(
        bot_username="@hikmat_test_bot", jwt_secret="test-secret-" + "y" * 40))
    manager = await make_user(session, UserRole.manager)
    other = await make_user(session, UserRole.cashier)
    await session.commit()
    h = staff_headers(manager)

    assert (await http.get("/auth/me", headers=h)).json()["telegram_linked"] is False
    r = await http.post("/auth/telegram-link", headers=h)
    assert r.status_code == 200 and r.json()["expires_in"] == 600
    url = r.json()["url"]
    assert url.startswith("https://t.me/hikmat_test_bot?start=st_")
    code = _code(url)
    assert len(code) <= 64  # Telegram start parametri chegarasi

    # Ichki endpoint faqat bot kaliti bilan
    bad = await http.post("/internal/staff-telegram", json={"telegram_id": 7001, "code": code})
    assert bad.status_code == 403

    assert await _link(http, 7001, code) == {"result": "linked", "full_name": manager.full_name, "role": "manager"}
    assert (await http.get("/auth/me", headers=h)).json()["telegram_linked"] is True
    assert (await _link(http, 7001, code))["result"] == "already"
    # Akkaunt band: boshqa Telegram shu kod bilan ulana olmaydi (havola qo'lga tushsa ham)
    assert await _link(http, 7002, code) == {"result": "busy"}
    # Bu Telegram boshqa xodimga ulana olmaydi
    other_code = sts.make_code(other.id)
    assert await _link(http, 7001, other_code) == {"result": "taken"}
    # Soxta va eskirgan kodlar
    assert await _link(http, 7003, code[:-1] + ("0" if code[-1] != "0" else "1")) == {"result": "invalid"}
    assert await _link(http, 7003, f"st_{other.id}_zz_abc") == {"result": "invalid"}
    assert await _link(http, 7003, sts.make_code(other.id, now=time.time() - 3600)) == {"result": "expired"}

    # Uzish: keyin yangi Telegram ulanadi
    r = await http.delete("/auth/telegram-link", headers=h)
    assert r.status_code == 200 and r.json()["telegram_linked"] is False
    new_code = _code((await http.post("/auth/telegram-link", headers=h)).json()["url"])
    assert (await _link(http, 7002, new_code))["result"] == "linked"

    actions = (await session.execute(
        select(AuditLog.action).where(AuditLog.entity == "user", AuditLog.entity_id == manager.id)
        .order_by(AuditLog.id))).scalars().all()
    assert actions == ["user.telegram_link", "user.telegram_unlink", "user.telegram_link"]


async def test_link_needs_bot_username(http, session, monkeypatch):
    monkeypatch.setattr(sts, "get_settings", lambda: SimpleNamespace(bot_username="", jwt_secret="x" * 40))
    user = await make_user(session, UserRole.manager)
    await session.commit()
    r = await http.post("/auth/telegram-link", headers=staff_headers(user))
    assert r.status_code == 400 and "BOT_USERNAME" in r.json()["detail"]


async def _staff_notes(session, user_id: int) -> list[Notification]:
    q = (select(Notification).where(Notification.user_id == user_id).order_by(Notification.id)
         .execution_options(populate_existing=True))
    return list((await session.execute(q)).scalars())


async def test_staff_get_work_messages(http, session):
    manager = await make_user(session, UserRole.manager)
    cashier = await make_user(session, UserRole.cashier)
    director = await make_user(session, UserRole.director)
    agent = await make_agent(session)
    for i, u in enumerate([manager, cashier, director, agent], 1):
        u.telegram_id = 8000 + i
    group = await make_group(session, prices={"quad": "1000"})
    client = await make_client(session, agent_id=agent.agent.id, telegram_id=8100, consent=True)
    await session.commit()
    ids = SimpleNamespace(m=manager.id, c=cashier.id, d=director.id, a=agent.id)
    mh, ch, dh, ah = (staff_headers(u) for u in (manager, cashier, director, agent))

    # Mijoz Mini App'da bron qildi: menejer va agent biladi
    b = (await http.post("/me/bookings", headers=client_headers(client), json={
        "group_id": group.id, "room_type": "quad", "passengers_count": 1})).json()
    [m1] = await _staff_notes(session, ids.m)
    assert m1.type == "staff_booking_created" and b["code"] in m1.text and "Mini App" in m1.text
    assert m1.payload == {"panel": f"/bookings/{b['id']}"} and m1.booking_id == b["id"]
    [a1] = await _staff_notes(session, ids.a)
    assert a1.text.startswith("🧾 Mijozingiz bron qildi")

    # Agent to'lov kiritdi: kassir va direktor tasdiqlashi kerak
    p1 = (await http.post(f"/bookings/{b['id']}/payments", headers=ah,
                          json={"amount": "300", "currency": "USD", "method": "cash"})).json()
    for uid in (ids.c, ids.d):
        last = (await _staff_notes(session, uid))[-1]
        assert last.type == "staff_payment_pending" and "$300" in last.text and last.payload == {"panel": "/payments"}
    assert [n.type for n in await _staff_notes(session, ids.a)] == ["staff_booking_created"]

    # Rad etildi — agentga sabab bilan; keyingisi tasdiqlandi
    await http.post(f"/payments/{p1['id']}/reject", headers=ch, json={"reason": "Chek topilmadi"})
    rej = (await _staff_notes(session, ids.a))[-1]
    assert rej.type == "staff_payment_rejected" and "Chek topilmadi" in rej.text
    p2 = (await http.post(f"/bookings/{b['id']}/payments", headers=ah,
                          json={"amount": "400", "currency": "USD", "method": "cash"})).json()
    await http.post(f"/payments/{p2['id']}/confirm", headers=ch)
    ok = (await _staff_notes(session, ids.a))[-1]
    assert ok.type == "staff_payment_confirmed" and "$400" in ok.text and "qoldiq $600" in ok.text

    # Viza rad etildi: menejerga (direktor kiritdi); kiritganning o'ziga emas
    pid = (await http.post(f"/bookings/{b['id']}/passengers", headers=mh,
                           json={"full_name": "Karimov Karim"})).json()["id"]
    await http.patch(f"/passengers/{pid}", headers=dh, json={"visa_status": "rejected"})
    visa = (await _staff_notes(session, ids.m))[-1]
    assert visa.type == "staff_visa_rejected" and "KARIMOV KARIM" in visa.text
    await http.patch(f"/passengers/{pid}", headers=mh, json={"visa_status": "submitted"})
    await http.patch(f"/passengers/{pid}", headers=mh, json={"visa_status": "rejected"})
    assert [n.type for n in await _staff_notes(session, ids.m)].count("staff_visa_rejected") == 1

    # Menejer o'zi kiritgan bron haqida o'ziga xabar olmaydi
    before = len(await _staff_notes(session, ids.m))
    r = await http.post("/bookings", headers=mh, json={
        "client_id": client.id, "group_id": group.id, "room_type": "quad", "passengers_count": 1})
    assert r.status_code == 201
    assert len(await _staff_notes(session, ids.m)) == before


async def test_manager_alerts_fall_back_to_director(http, session):
    """Telegram'ga ulangan menejer bo'lmasa, muhim xabar direktorga boradi."""
    await make_user(session, UserRole.manager)  # ulanmagan
    director = await make_user(session, UserRole.director)
    director.telegram_id = 8201
    group = await make_group(session)
    client = await make_client(session, telegram_id=8202, consent=True)
    await session.commit()
    did = director.id
    await http.post("/me/bookings", headers=client_headers(client), json={
        "group_id": group.id, "room_type": "quad", "passengers_count": 1})
    assert [n.type for n in await _staff_notes(session, did)] == ["staff_booking_created"]


async def test_worker_sends_staff_messages_and_marks_blocked_clients(http, session, monkeypatch):
    manager = await make_user(session, UserRole.manager)
    manager.telegram_id = 8301
    gone = await make_user(session, UserRole.manager)
    gone.telegram_id = 8302
    group = await make_group(session)
    client = await make_client(session, telegram_id=8303, consent=True)
    await session.commit()
    gone_id, cid = gone.id, client.id
    await http.post("/me/bookings", headers=client_headers(client), json={
        "group_id": group.id, "room_type": "quad", "passengers_count": 1})
    # Xabar navbatga yozilgandan keyin xodim ishdan bo'shatildi
    gone_user = await session.get(User, gone_id)
    gone_user.is_active = False
    await session.commit()

    calls = []

    async def fake_send(_http, token, chat_id, text, reply_markup=None):
        calls.append((chat_id, reply_markup))
        return "403: Forbidden: bot was blocked by the user" if chat_id == 8303 else None

    monkeypatch.setattr(jobs, "get_settings", lambda: SimpleNamespace(
        bot_token="t", miniapp_url="https://mini.example", panel_url="https://panel.example/"))
    monkeypatch.setattr(jobs.telegram_bot, "send_message", fake_send)
    monkeypatch.setattr(jobs, "SEND_PAUSE", 0)

    assert await jobs.send_notifications() == {"sent": 1, "failed": 2}
    staff_call = next(m for chat, m in calls if chat == 8301)
    assert staff_call["inline_keyboard"][0][0] == {
        "text": "Panelda ochish", "url": f"https://panel.example/bookings/{(await _staff_notes(session, manager.id))[0].booking_id}"}
    assert 8302 not in [chat for chat, _ in calls]  # faol bo'lmagan xodimga yuborilmaydi
    [g] = await _staff_notes(session, gone_id)
    assert g.status == NotificationStatus.failed

    # Mijoz botni bloklagan: belgilandi, keyingi xabarlar navbatga yozilmaydi
    c = (await session.execute(select(Client).where(Client.id == cid)
                               .execution_options(populate_existing=True))).scalar_one()
    assert c.bot_blocked is True
    before = (await session.execute(select(Notification).where(Notification.client_id == cid))).scalars().all()
    await http.post("/me/bookings", headers=client_headers(c), json={
        "group_id": group.id, "room_type": "quad", "passengers_count": 1})
    after = (await session.execute(select(Notification).where(Notification.client_id == cid))).scalars().all()
    assert len(after) == len(before)

    # Botga qaytib /start bosdi — yana xabar oladi
    r = await http.get("/internal/telegram-status/8303", headers=KEY)
    assert r.json()["linked"] is True
    c = (await session.execute(select(Client).where(Client.id == cid)
                               .execution_options(populate_existing=True))).scalar_one()
    assert c.bot_blocked is False
