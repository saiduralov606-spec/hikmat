"""Mijozga bot xabarlari: voqea bilan navbatga yoziladi, worker bir marta yuboradi."""

from types import SimpleNamespace

from sqlalchemy import select

from app.models import Notification
from app.models.enums import NotificationStatus, UserRole
from app.services.document_service import add_months
from app.worker import jobs
from tests.factories import client_headers, make_client, make_group, make_user, staff_headers

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 200


async def _notes(session, client_id: int) -> list[Notification]:
    # Faqat xabarlar bazadan yangidan o'qiladi (worker boshqa sessiyada o'zgartiradi)
    q = (select(Notification).where(Notification.client_id == client_id).order_by(Notification.id)
         .execution_options(populate_existing=True))
    return list((await session.execute(q)).scalars())


async def test_events_queue_messages_for_linked_client(http, session):
    manager = await make_user(session, UserRole.manager)
    cashier = await make_user(session, UserRole.cashier)
    group = await make_group(session, prices={"quad": "1000"})
    client = await make_client(session, telegram_id=901, consent=True)
    offline = await make_client(session)  # ofis kiritgan, Telegram'ga bog'lanmagan
    await session.commit()
    # _notes() sessiyani eskirtiradi — sarlavhalar va id'lar oldindan olinadi
    mh, ch, offline_id, cid = staff_headers(manager), staff_headers(cashier), offline.id, client.id

    # Bron: mijozga bron kodi va band muddati
    b = (await http.post("/me/bookings", headers=client_headers(client), json={
        "group_id": group.id, "room_type": "quad", "passengers_count": 1})).json()
    notes = await _notes(session, cid)
    assert [n.type for n in notes] == ["booking_created"]
    assert b["code"] in notes[0].text and "gacha band" in notes[0].text
    assert notes[0].status == NotificationStatus.queued and notes[0].payload == {"open": f"/trip?b={b['id']}"}

    # To'lov oldindan to'lovdan oshdi: bitta xabarda summa, qoldiq va "Bron tasdiqlandi"
    await http.post(f"/bookings/{b['id']}/payments", headers=ch,
                    json={"amount": "400", "currency": "USD", "method": "cash"})
    pay = (await _notes(session, cid))[-1]
    assert pay.type == "payment_received"
    assert "$400" in pay.text and "qoldiq: $600" in pay.text and "Bron tasdiqlandi" in pay.text

    # Hujjatlar bosqichi va rad etilgan pasport
    await http.patch(f"/bookings/{b['id']}/status", headers=mh, json={"status": "documents"})
    pid = (await http.post(f"/bookings/{b['id']}/passengers", headers=mh, json={
        "full_name": "Karimov Karim", "passport_expiry": str(add_months(group.departure_date, 8))})).json()["id"]
    d = (await http.post(f"/passengers/{pid}/documents", headers=mh,
                         data={"type": "passport"}, files={"file": ("p.jpg", JPEG, "image/jpeg")})).json()
    await http.post(f"/documents/{d['id']}/review", headers=mh,
                    json={"accept": False, "reason": "Rasm xira"})
    notes = await _notes(session, cid)
    assert [n.type for n in notes][-2:] == ["status_documents", "document_rejected"]
    assert "KARIMOV KARIM: pasport qabul qilinmadi" in notes[-1].text and "Rasm xira" in notes[-1].text
    assert notes[-1].payload == {"open": f"/trip/{b['id']}/documents"}

    # Bekor qilish: sabab va to'langan pul haqida
    await http.post(f"/bookings/{b['id']}/cancel", headers=mh, json={"reason": "Mijoz voz kechdi"})
    last = (await _notes(session, cid))[-1]
    assert last.type == "booking_cancelled" and "Mijoz voz kechdi" in last.text and "$400" in last.text

    # Telegram'ga bog'lanmagan mijozga xabar yozilmaydi
    r = await http.post("/bookings", headers=mh, json={
        "client_id": offline_id, "group_id": group.id, "room_type": "quad", "passengers_count": 1})
    assert r.status_code == 201
    assert await _notes(session, offline_id) == []


async def test_worker_sends_each_message_once(http, session, monkeypatch):
    group = await make_group(session)
    client = await make_client(session, telegram_id=902, consent=True)
    await session.commit()
    cid = client.id
    b = (await http.post("/me/bookings", headers=client_headers(client), json={
        "group_id": group.id, "room_type": "quad", "passengers_count": 1})).json()

    calls = []

    async def fake_send(_http, token, chat_id, text, reply_markup=None):
        calls.append((chat_id, text, reply_markup))
        return None

    monkeypatch.setattr(jobs, "get_settings", lambda: SimpleNamespace(bot_token="t", miniapp_url="https://mini.example/"))
    monkeypatch.setattr(jobs.telegram_bot, "send_message", fake_send)
    monkeypatch.setattr(jobs, "SEND_PAUSE", 0)

    assert await jobs.send_notifications() == {"sent": 1, "failed": 0}
    chat_id, text, markup = calls[0]
    assert chat_id == 902 and "Bron qabul qilindi" in text
    assert markup["inline_keyboard"][0][0]["web_app"]["url"] == f"https://mini.example/trip?b={b['id']}"
    n = (await _notes(session, cid))[0]
    assert n.status == NotificationStatus.sent and n.sent_at is not None

    # Ikkinchi marta yuborilmaydi
    assert await jobs.send_notifications() == {"sent": 0, "failed": 0}
    assert len(calls) == 1


async def test_worker_marks_failed_and_skips_stuck(http, session, monkeypatch):
    group = await make_group(session)
    client = await make_client(session, telegram_id=903, consent=True)
    await session.commit()
    cid = client.id
    await http.post("/me/bookings", headers=client_headers(client), json={
        "group_id": group.id, "room_type": "quad", "passengers_count": 1})

    async def blocked(*_a, **_k):
        return "403: Forbidden: bot was blocked by the user"

    monkeypatch.setattr(jobs, "get_settings", lambda: SimpleNamespace(bot_token="t", miniapp_url=""))
    monkeypatch.setattr(jobs.telegram_bot, "send_message", blocked)
    monkeypatch.setattr(jobs, "SEND_PAUSE", 0)
    assert await jobs.send_notifications() == {"sent": 0, "failed": 1}
    n = (await _notes(session, cid))[0]
    assert n.status == NotificationStatus.failed and "blocked" in n.error

    # `sending` da qolgan (worker o'rtada to'xtagan) xabar qayta yuborilmaydi
    n.status = NotificationStatus.sending
    await session.commit()
    assert await jobs.send_notifications() == {"sent": 0, "failed": 0}

    # Token bo'lmasa hech narsa qilinmaydi
    monkeypatch.setattr(jobs, "get_settings", lambda: SimpleNamespace(bot_token="", miniapp_url=""))
    assert await jobs.send_notifications() == {"sent": 0, "failed": 0}
