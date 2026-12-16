from datetime import timedelta

from sqlalchemy import select

from app.models import AuditLog, Booking
from app.models.enums import BookingPaymentStatus, BookingStatus, UserRole
from app.services.document_service import add_months
from tests.factories import make_agent, make_client, make_group, make_user, staff_headers

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 200
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 200
PDF = b"%PDF-1.7\n" + b"0" * 200


async def _setup(http, session, pax=2, agent=None):
    manager = await make_user(session, UserRole.manager)
    group = await make_group(session)
    client = await make_client(session, agent_id=agent.agent.id if agent else None)
    await session.commit()
    h = staff_headers(agent or manager)
    r = await http.post("/bookings", headers=h, json={
        "client_id": client.id, "group_id": group.id, "room_type": "quad", "passengers_count": pax})
    assert r.status_code == 201, r.text
    return manager, group, r.json()["id"]


def _passenger(group, **kw):
    data = {"full_name": "Karimov Karim", "birth_date": "1970-05-01", "gender": "male",
            "passport_number": "fa 123 4567",
            "passport_expiry": str(add_months(group.departure_date, 7))}
    data.update(kw)
    return data


async def _upload(http, h, pid, doc_type="passport", data=JPEG, name="p.jpg"):
    return await http.post(f"/passengers/{pid}/documents", headers=h,
                           data={"type": doc_type}, files={"file": (name, data, "image/jpeg")})


async def test_passengers_validation_and_limits(http, session):
    manager, group, bid = await _setup(http, session, pax=1)
    h = staff_headers(manager)

    r = await http.post(f"/bookings/{bid}/passengers", headers=h, json=_passenger(group, full_name="Карим"))
    assert r.status_code == 400  # kirill harflari emas, pasportdagidek lotin
    r = await http.post(f"/bookings/{bid}/passengers", headers=h, json=_passenger(group, passport_number="12"))
    assert r.status_code == 400

    short = add_months(group.departure_date, 5)
    r = await http.post(f"/bookings/{bid}/passengers", headers=h,
                        json=_passenger(group, passport_expiry=str(short)))
    assert r.status_code == 201, r.text
    p = r.json()
    assert (p["full_name"], p["passport_number"], p["passport_valid"]) == ("KARIMOV KARIM", "FA1234567", False)

    # Bronda 1 kishi — ikkinchisi qo'shilmaydi
    assert (await http.post(f"/bookings/{bid}/passengers", headers=h, json=_passenger(group))).status_code == 409

    r = await http.patch(f"/passengers/{p['id']}", headers=h,
                         json={"passport_expiry": str(add_months(group.departure_date, 6))})
    assert r.json()["passport_valid"] is True

    data = (await http.get(f"/bookings/{bid}/passengers", headers=h)).json()
    assert data["passport_valid_until"] == str(add_months(group.departure_date, 6))
    assert data["required_documents"] == ["passport", "photo"]
    assert any("pasport qabul qilinmagan" in m for m in data["missing"])

    # Pasport raqami audit logga ochiq yozilmaydi
    logs = (await session.execute(select(AuditLog).where(AuditLog.entity == "passenger"))).scalars().all()
    assert all("FA1234567" not in str(log.new_value) for log in logs)


async def test_passenger_access_by_role(http, session):
    agent = await make_agent(session)
    other_agent = await make_agent(session)
    cashier = await make_user(session, UserRole.cashier)
    await session.commit()
    _, group, bid = await _setup(http, session, agent=agent)
    r = await http.post(f"/bookings/{bid}/passengers", headers=staff_headers(agent), json=_passenger(group))
    assert r.status_code == 201
    pid = r.json()["id"]

    assert (await http.get(f"/bookings/{bid}/passengers", headers=staff_headers(other_agent))).status_code == 404
    assert (await http.get(f"/bookings/{bid}/passengers", headers=staff_headers(cashier))).status_code == 403
    # Agent viza holatini o'zgartira olmaydi
    r = await http.patch(f"/passengers/{pid}", headers=staff_headers(agent), json={"visa_status": "issued"})
    assert r.status_code == 403
    # Agent viza faylini yuklay olmaydi
    assert (await _upload(http, staff_headers(agent), pid, "visa")).status_code == 403


async def test_upload_link_and_file(http, session):
    manager, group, bid = await _setup(http, session)
    cashier = await make_user(session, UserRole.cashier)
    await session.commit()
    h = staff_headers(manager)
    pid = (await http.post(f"/bookings/{bid}/passengers", headers=h, json=_passenger(group))).json()["id"]

    r = await _upload(http, h, pid, data=b"MZ\x90\x00 not an image", name="virus.jpg")
    assert r.status_code == 400  # nomi .jpg bo'lsa ham ichi rasm emas
    r = await _upload(http, h, pid, data=PDF, name="pasport.pdf")
    assert r.status_code == 201, r.text
    doc = r.json()
    assert (doc["status"], doc["content_type"], doc["uploaded_by_client"]) == ("pending", "application/pdf", False)

    r = await http.get(f"/documents/{doc['id']}/link", headers=h)
    link = r.json()
    assert link["expires_in"] == 300 and link["url"].startswith("/files/")
    f = await http.get(link["url"])  # havola tokensiz ochiladi (img src uchun)
    assert f.status_code == 200 and f.content == PDF
    assert f.headers["content-type"] == "application/pdf"
    assert "no-store" in f.headers["cache-control"]

    assert (await http.get("/files/" + link["url"][7:-3] + "abc")).status_code == 403
    # Panel tokeni fayl havolasi o'rnida ishlamaydi
    assert (await http.get("/files/" + h["Authorization"][7:])).status_code == 403
    assert (await http.get(f"/documents/{doc['id']}/link", headers=staff_headers(cashier))).status_code == 403
    views = (await session.execute(select(AuditLog).where(AuditLog.action == "document.view"))).scalars().all()
    assert len(views) == 1

    # Menejer yuklagan viza darhol qabul qilingan
    r = await _upload(http, h, pid, "visa", PNG)
    assert r.json()["status"] == "accepted"


async def test_review_rules_and_queue(http, session):
    manager, group, bid = await _setup(http, session)
    h = staff_headers(manager)
    p1 = (await http.post(f"/bookings/{bid}/passengers", headers=h, json=_passenger(group))).json()
    p2 = (await http.post(f"/bookings/{bid}/passengers", headers=h, json=_passenger(
        group, full_name="Karimova Aziza", passport_expiry=str(group.departure_date + timedelta(days=30))))).json()

    d1 = (await _upload(http, h, p1["id"])).json()
    d2 = (await _upload(http, h, p2["id"])).json()
    d3 = (await _upload(http, h, p2["id"], "photo")).json()

    queue = (await http.get("/documents/queue", headers=h)).json()
    assert [q["id"] for q in queue] == [d1["id"], d2["id"], d3["id"]]
    assert queue[1]["passport_valid"] is False and queue[1]["passenger_name"] == "KARIMOVA AZIZA"

    # Muddati yetmaydigan pasportni qabul qilib bo'lmaydi
    r = await http.post(f"/documents/{d2['id']}/review", headers=h, json={"accept": True})
    assert r.status_code == 409
    assert (await http.post(f"/documents/{d2['id']}/review", headers=h, json={"accept": False})).status_code == 400
    r = await http.post(f"/documents/{d2['id']}/review", headers=h,
                        json={"accept": False, "reason": "Pasport muddati tugaydi, yangisini yuklang"})
    assert r.json()["status"] == "rejected"
    assert (await http.post(f"/documents/{d1['id']}/review", headers=h, json={"accept": True})).json()["status"] == "accepted"
    # Ikki marta ko'rib bo'lmaydi
    assert (await http.post(f"/documents/{d1['id']}/review", headers=h, json={"accept": False, "reason": "x"})).status_code == 409

    assert [q["id"] for q in (await http.get("/documents/queue", headers=h)).json()] == [d3["id"]]
    agent = await make_agent(session)
    await session.commit()
    assert (await http.get("/documents/queue", headers=staff_headers(agent))).status_code == 403


async def test_status_transitions(http, session):
    manager, group, bid = await _setup(http, session, pax=1)
    h = staff_headers(manager)

    async def go(status):
        return await http.patch(f"/bookings/{bid}/status", headers=h, json={"status": status})

    assert (await go("documents")).status_code == 409  # YANGI dan qo'lda o'tkazilmaydi
    booking = await session.get(Booking, bid)
    booking.status = BookingStatus.confirmed
    await session.commit()

    data = (await http.get(f"/bookings/{bid}/passengers", headers=h)).json()
    assert data["next_statuses"] == ["documents"]
    assert (await go("documents")).json()["status"] == "documents"

    r = await go("visa_processing")
    assert r.status_code == 409 and "yo'lovchi kiritilmagan" in r.json()["detail"]

    pid = (await http.post(f"/bookings/{bid}/passengers", headers=h, json=_passenger(group))).json()["id"]
    for t in ("passport", "photo"):
        d = (await _upload(http, h, pid, t)).json()
        await http.post(f"/documents/{d['id']}/review", headers=h, json={"accept": True})
    assert (await http.get(f"/bookings/{bid}/passengers", headers=h)).json()["missing"] == []
    assert (await go("visa_processing")).json()["status"] == "visa_processing"

    assert (await go("visa_ready")).status_code == 409  # viza hali berilmagan
    await http.patch(f"/passengers/{pid}", headers=h, json={"visa_status": "issued", "visa_number": "V123"})
    assert (await go("visa_ready")).json()["status"] == "visa_ready"

    assert (await go("ticket_ready")).status_code == 409  # to'liq to'lanmagan
    session.expire_all()
    booking = await session.get(Booking, bid)
    booking.payment_status = BookingPaymentStatus.paid
    await session.commit()
    assert (await go("ticket_ready")).json()["status"] == "ticket_ready"
    assert (await go("traveling")).status_code == 409  # buni worker qiladi

    agent = await make_agent(session)
    await session.commit()
    r = await http.patch(f"/bookings/{bid}/status", headers=staff_headers(agent), json={"status": "documents"})
    assert r.status_code == 403
