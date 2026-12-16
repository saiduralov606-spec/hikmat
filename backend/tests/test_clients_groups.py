from app.models.enums import UserRole
from tests.factories import make_agent, make_client, make_group, make_user, staff_headers


async def test_client_update_and_counts(http, session):
    manager = await make_user(session, UserRole.manager)
    group = await make_group(session)
    client = await make_client(session)
    await session.commit()
    h = staff_headers(manager)
    await http.post("/bookings", headers=h, json={
        "client_id": client.id, "group_id": group.id, "room_type": "quad", "passengers_count": 1})

    r = await http.patch(f"/clients/{client.id}", headers=h,
                         json={"full_name": "Karim Aliyev", "phone": "90 777 66 55", "notes": "VIP mijoz"})
    assert r.status_code == 200, r.text
    assert (r.json()["full_name"], r.json()["phone"], r.json()["notes"]) == (
        "Karim Aliyev", "+998907776655", "VIP mijoz")
    assert r.json()["bookings_count"] == 1
    assert (await http.get("/clients", headers=h, params={"q": "7776655"})).json()[0]["bookings_count"] == 1

    assert (await http.patch(f"/clients/{client.id}", headers=h, json={"phone": "12"})).status_code == 400
    assert (await http.patch(f"/clients/{client.id}", headers=h, json={"phone": ""})).status_code == 400


async def test_agent_edits_only_own_clients(http, session):
    a1 = await make_agent(session)
    a2 = await make_agent(session)
    mine = await make_client(session, agent_id=a1.agent.id)
    other = await make_client(session, agent_id=a2.agent.id)
    await session.commit()
    h = staff_headers(a1)
    assert (await http.patch(f"/clients/{mine.id}", headers=h, json={"notes": "ok"})).status_code == 200
    assert (await http.patch(f"/clients/{other.id}", headers=h, json={"notes": "x"})).status_code == 404
    cashier = await make_user(session, UserRole.cashier)
    await session.commit()
    assert (await http.patch(f"/clients/{mine.id}", headers=staff_headers(cashier),
                             json={"notes": "x"})).status_code == 403


async def test_group_manual_status_rules(http, session):
    manager = await make_user(session, UserRole.manager)
    group = await make_group(session, seats=2)
    client = await make_client(session)
    await session.commit()
    h = staff_headers(manager)

    r = await http.patch(f"/groups/{group.id}", headers=h, json={"status": "closed"})
    assert r.json()["status"] == "closed"
    # Yopiq guruhga bron qilib bo'lmaydi
    r = await http.post("/bookings", headers=h, json={
        "client_id": client.id, "group_id": group.id, "room_type": "quad", "passengers_count": 1})
    assert r.status_code == 409
    assert (await http.patch(f"/groups/{group.id}", headers=h, json={"status": "full"})).status_code == 400
    assert (await http.patch(f"/groups/{group.id}", headers=h, json={"status": "departed"})).status_code == 400

    await http.patch(f"/groups/{group.id}", headers=h, json={"status": "open"})
    await http.post("/bookings", headers=h, json={
        "client_id": client.id, "group_id": group.id, "room_type": "quad", "passengers_count": 2})
    # Joy qolmagan guruhni "ochiq" qilsa ham avtomatik "to'ldi" bo'ladi
    await http.patch(f"/groups/{group.id}", headers=h, json={"status": "closed"})
    r = await http.patch(f"/groups/{group.id}", headers=h, json={"status": "open"})
    assert r.json()["status"] == "full"

    # Guruh narxini olib tashlash -> paket narxi ishlatiladi
    r = await http.patch(f"/groups/{group.id}", headers=h, json={"room_prices": {"quad": 999}})
    assert r.json()["prices"] == {"quad": "999"}
    r = await http.patch(f"/groups/{group.id}", headers=h, json={"room_prices": None})
    assert r.json()["prices"]["quad"] == "1450"


async def test_package_create_and_edit(http, session):
    manager = await make_user(session, UserRole.manager)
    agent = await make_agent(session)
    await session.commit()
    body = {"name": "Premium 12 kun", "nights_makkah": 6, "nights_madinah": 6,
            "includes": ["Viza", "Chipta"], "room_prices": {"double": 2100, "triple": 1900}}
    assert (await http.post("/packages", headers=staff_headers(agent), json=body)).status_code == 403
    r = await http.post("/packages", headers=staff_headers(manager), json=body)
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    assert (await http.post("/packages", headers=staff_headers(manager),
                            json={**body, "room_prices": {"quad": 0}})).status_code == 422
    r = await http.patch(f"/packages/{pid}", headers=staff_headers(manager),
                         json={"room_prices": {"quad": 1500}, "is_active": False})
    assert r.json()["room_prices"] == {"quad": "1500"} and r.json()["is_active"] is False
