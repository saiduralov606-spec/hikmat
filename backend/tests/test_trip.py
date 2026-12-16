"""Mini App "Mening safarim": GET /me/bookings va /me/bookings/{id}."""

from decimal import Decimal

from app.models.enums import UserRole
from app.services.document_service import add_months
from tests.factories import client_headers, make_agent, make_client, make_group, make_user, staff_headers

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 200


async def test_trip_shows_only_safe_fields(http, session):
    manager = await make_user(session, UserRole.manager)
    cashier = await make_user(session, UserRole.cashier)
    agent = await make_agent(session)
    group = await make_group(session)
    client = await make_client(session, agent_id=agent.agent.id, telegram_id=555, consent=True)
    other = await make_client(session, telegram_id=556, consent=True)
    await session.commit()

    r = await http.post("/bookings", headers=staff_headers(manager), json={
        "client_id": client.id, "group_id": group.id, "room_type": "quad", "passengers_count": 1})
    bid = r.json()["id"]
    # Tasdiqlangan (kassir) va tasdiq kutayotgan (agent) to'lov
    await http.post(f"/bookings/{bid}/payments", headers=staff_headers(cashier),
                    json={"amount": "300", "currency": "USD", "method": "cash", "comment": "ichki izoh"})
    r = await http.post(f"/bookings/{bid}/payments", headers=staff_headers(agent),
                        json={"amount": "100", "currency": "USD", "method": "cash"})
    assert r.json()["status"] == "pending"

    # Yo'lovchi va rad etilgan pasport
    p = (await http.post(f"/bookings/{bid}/passengers", headers=staff_headers(manager), json={
        "full_name": "Karimov Karim", "birth_date": "1970-05-01", "gender": "male",
        "passport_number": "FA1234567", "passport_expiry": str(add_months(group.departure_date, 8)),
    })).json()
    d = (await http.post(f"/passengers/{p['id']}/documents", headers=staff_headers(manager),
                         data={"type": "passport"}, files={"file": ("p.jpg", JPEG, "image/jpeg")})).json()
    await http.post(f"/documents/{d['id']}/review", headers=staff_headers(manager),
                    json={"accept": False, "reason": "Rasm xira"})

    r = await http.get(f"/me/bookings/{bid}", headers=client_headers(client))
    assert r.status_code == 200, r.text
    t = r.json()
    assert t["package_name"] and t["departure_date"] == str(group.departure_date)
    assert t["required_documents"] == ["passport", "photo"]
    # Faqat tasdiqlangan to'lov, xodim izohisiz
    assert len(t["payments"]) == 1 and Decimal(t["payments"][0]["booking_amount"]) == Decimal("300")
    assert "comment" not in t["payments"][0] and "received_by" not in t["payments"][0]
    # Yo'lovchi: holat bor, pasport raqami yo'q
    pax = t["passengers"][0]
    assert pax["full_name"] == "KARIMOV KARIM" and "passport_number" not in pax
    assert pax["documents"][0]["status"] == "rejected" and pax["documents"][0]["reject_reason"] == "Rasm xira"
    assert "file_key" not in pax["documents"][0]

    # Ro'yxatda paket nomi va sana
    items = (await http.get("/me/bookings", headers=client_headers(client))).json()
    assert items[0]["id"] == bid and items[0]["package_name"] == t["package_name"]

    # Boshqa mijoz ko'rmaydi
    assert (await http.get(f"/me/bookings/{bid}", headers=client_headers(other))).status_code == 404
    assert (await http.get("/me/bookings", headers=client_headers(other))).json() == []


async def test_client_adds_passengers_and_uploads_documents(http, session):
    manager = await make_user(session, UserRole.manager)
    group = await make_group(session)
    client = await make_client(session, telegram_id=557, consent=True)
    other = await make_client(session, telegram_id=558, consent=True)
    await session.commit()
    h = client_headers(client)
    bid = (await http.post("/me/bookings", headers=h, json={
        "group_id": group.id, "room_type": "quad", "passengers_count": 1})).json()["id"]

    # Yo'lovchi: ism pasportdagidek (lotin), bron sonidan oshmaydi, begona bronga qo'shib bo'lmaydi
    assert (await http.post(f"/me/bookings/{bid}/passengers", headers=h,
                            json={"full_name": "Карим", "gender": "male"})).status_code == 400
    r = await http.post(f"/me/bookings/{bid}/passengers", headers=h, json={"full_name": "karimov  karim", "gender": "male"})
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    assert r.json()["full_name"] == "KARIMOV KARIM"
    assert (await http.post(f"/me/bookings/{bid}/passengers", headers=h,
                            json={"full_name": "Ali Valiyev", "gender": "male"})).status_code == 409
    assert (await http.post(f"/me/bookings/{bid}/passengers", headers=client_headers(other),
                            json={"full_name": "Ali Valiyev", "gender": "male"})).status_code == 404

    async def upload(headers, doc_type="passport", pid=pid):
        return await http.post(f"/me/passengers/{pid}/documents", headers=headers,
                               data={"type": doc_type}, files={"file": ("p.jpg", JPEG, "image/jpeg")})

    r = await upload(h)
    assert r.status_code == 201 and r.json()["status"] == "pending"
    doc_id = r.json()["id"]
    assert (await upload(h)).status_code == 409  # tekshirilmoqda — qayta yuklab bo'lmaydi
    assert (await upload(h, "visa")).status_code == 403  # vizani faqat menejer
    assert (await upload(client_headers(other))).status_code == 404
    bad = await http.post(f"/me/passengers/{pid}/documents", headers=h,
                          data={"type": "photo"}, files={"file": ("x.txt", b"hello world", "text/plain")})
    assert bad.status_code == 400

    # Rad etilsa — qayta yuklash mumkin; qabul qilinsa — yo'q
    await http.post(f"/documents/{doc_id}/review", headers=staff_headers(manager), json={"accept": False, "reason": "Xira"})
    r = await upload(h)
    assert r.status_code == 201
    # Menejer pasport rasmidan muddatni kiritadi, keyin qabul qiladi
    await http.patch(f"/passengers/{pid}", headers=staff_headers(manager),
                     json={"passport_expiry": str(add_months(group.departure_date, 8))})
    rv = await http.post(f"/documents/{r.json()['id']}/review", headers=staff_headers(manager), json={"accept": True})
    assert rv.status_code == 200, rv.text
    assert (await upload(h)).status_code == 409

    # Viza: menejer yuklaydi, mijoz qisqa muddatli havola bilan ochadi; pasportni havola orqali ochib bo'lmaydi
    visa = (await http.post(f"/passengers/{pid}/documents", headers=staff_headers(manager),
                            data={"type": "visa"}, files={"file": ("v.jpg", JPEG, "image/jpeg")})).json()
    r = await http.get(f"/me/documents/{visa['id']}/link", headers=h)
    assert r.status_code == 200 and r.json()["url"].startswith("/files/")
    assert (await http.get(r.json()["url"])).status_code == 200
    assert (await http.get(f"/me/documents/{doc_id}/link", headers=h)).status_code == 404
    assert (await http.get(f"/me/documents/{visa['id']}/link", headers=client_headers(other))).status_code == 404

    trip = (await http.get(f"/me/bookings/{bid}", headers=h)).json()
    assert [d["status"] for d in trip["passengers"][0]["documents"]] == ["rejected", "accepted", "accepted"]



async def test_queue_hides_documents_of_cancelled_booking(http, session):
    manager = await make_user(session, UserRole.manager)
    group = await make_group(session)
    client = await make_client(session, telegram_id=559, consent=True)
    await session.commit()
    h = client_headers(client)
    bid = (await http.post("/me/bookings", headers=h, json={
        "group_id": group.id, "room_type": "quad", "passengers_count": 1})).json()["id"]
    pid = (await http.post(f"/me/bookings/{bid}/passengers", headers=h,
                           json={"full_name": "Ali Valiyev", "gender": "male"})).json()["id"]
    await http.post(f"/me/passengers/{pid}/documents", headers=h,
                    data={"type": "photo"}, files={"file": ("p.jpg", JPEG, "image/jpeg")})
    queue = (await http.get("/documents/queue", headers=staff_headers(manager))).json()
    assert [q["booking_id"] for q in queue] == [bid]
    # Menejer navbatning o'zida pasport ma'lumotini to'ldirishi uchun maydonlar keladi
    assert {"passport_number", "passport_expiry", "birth_date", "gender"} <= queue[0].keys()
    assert queue[0]["gender"] == "male" and queue[0]["passport_expiry"] is None

    await http.post(f"/bookings/{bid}/cancel", headers=staff_headers(manager), json={"reason": "Mijoz voz kechdi"})
    assert (await http.get("/documents/queue", headers=staff_headers(manager))).json() == []
