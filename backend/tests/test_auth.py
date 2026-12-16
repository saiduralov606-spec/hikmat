import time

import pytest

from app.core.telegram_auth import InitDataError, validate_init_data
from app.models.enums import UserRole
from tests.conftest import TEST_BOT_TOKEN, TEST_INTERNAL_KEY
from tests.factories import (
    PASSWORD,
    client_headers,
    make_agent,
    make_client,
    make_init_data,
    make_user,
    staff_headers,
)


# ---------- Panel login ----------
async def test_login_ok_and_phone_formats(http, session):
    await make_user(session, UserRole.manager, phone="+998901112233")
    await session.commit()
    # Telefon har xil yozilsa ham topiladi
    r = await http.post("/auth/login", json={"phone": "90 111 22 33", "password": PASSWORD})
    assert r.status_code == 200, r.text
    assert r.json()["role"] == "manager"
    me = await http.get("/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.json()["phone"] == "+998901112233"


async def test_login_lockout_after_5_failures(http, session):
    await make_user(session, phone="+998901112244")
    await session.commit()
    for _ in range(5):
        r = await http.post("/auth/login", json={"phone": "+998901112244", "password": "xato"})
        assert r.status_code == 401
    # To'g'ri parol bilan ham 15 daqiqa kirib bo'lmaydi
    r = await http.post("/auth/login", json={"phone": "+998901112244", "password": PASSWORD})
    assert r.status_code == 429


async def test_unknown_phone_same_error(http):
    r = await http.post("/auth/login", json={"phone": "+998909999999", "password": "x"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Telefon yoki parol noto'g'ri"


# ---------- Token turlari (rejadagi 8.6) ----------
async def test_client_token_rejected_on_staff_endpoints(http, session):
    staff = await make_user(session)  # id = 1
    client = await make_client(session)  # id = 1 — xuddi shu raqam
    await session.commit()
    assert staff.id == client.id
    r = await http.get("/auth/me", headers=client_headers(client))
    assert r.status_code == 401
    r = await http.get("/bookings", headers=client_headers(client))
    assert r.status_code == 401


async def test_staff_token_rejected_on_client_endpoints(http, session):
    staff = await make_user(session)
    await make_client(session)
    await session.commit()
    r = await http.get("/me", headers=staff_headers(staff))
    assert r.status_code == 401


async def test_refresh_token_cannot_be_used_as_access(http, session):
    await make_user(session, phone="+998901112255")
    await session.commit()
    r = await http.post("/auth/login", json={"phone": "+998901112255", "password": PASSWORD})
    refresh = r.json()["refresh_token"]
    assert (await http.get("/auth/me", headers={"Authorization": f"Bearer {refresh}"})).status_code == 401
    r2 = await http.post("/auth/refresh", json={"refresh_token": refresh})
    assert r2.status_code == 200
    me = await http.get("/auth/me", headers={"Authorization": f"Bearer {r2.json()['access_token']}"})
    assert me.status_code == 200


# ---------- Telegram initData ----------
def test_init_data_valid():
    tg = validate_init_data(make_init_data(TEST_BOT_TOKEN, 777, start_param="ag_abc"),
                            TEST_BOT_TOKEN, 3600)
    assert tg.id == 777
    assert tg.start_param == "ag_abc"


def test_init_data_wrong_token():
    with pytest.raises(InitDataError):
        validate_init_data(make_init_data("999:OTHER", 777), TEST_BOT_TOKEN, 3600)


def test_init_data_tampered_user_id():
    data = make_init_data(TEST_BOT_TOKEN, 777).replace("777", "778")
    with pytest.raises(InitDataError):
        validate_init_data(data, TEST_BOT_TOKEN, 3600)


def test_init_data_expired():
    old = int(time.time()) - 2 * 86400
    with pytest.raises(InitDataError):
        validate_init_data(make_init_data(TEST_BOT_TOKEN, 777, auth_date=old), TEST_BOT_TOKEN, 86400)


# ---------- Mini App kirishi va kontakt bog'lash ----------
INTERNAL = {"X-Internal-Key": TEST_INTERNAL_KEY}


async def test_first_login_requires_contact_then_ok(http):
    init = make_init_data(TEST_BOT_TOKEN, 5001)
    r = await http.post("/auth/telegram", json={"init_data": init})
    assert r.json() == {"status": "contact_required", "tokens": None}

    r = await http.post("/internal/telegram-contact", headers=INTERNAL,
                        json={"telegram_id": 5001, "phone": "998901234567", "full_name": "Karim"})
    assert r.json()["result"] == "created"

    r = await http.post("/auth/telegram", json={"init_data": init})
    assert r.json()["status"] == "ok"
    me = await http.get("/me", headers={"Authorization": f"Bearer {r.json()['tokens']['access_token']}"})
    assert me.json()["phone"] == "+998901234567"
    assert me.json()["consent_required"] is True


async def test_contact_links_client_created_by_agent(http, session):
    """Agent kiritgan mijoz botga kirsa, takror mijoz yaratilmaydi."""
    agent = await make_agent(session)
    existing = await make_client(session, agent_id=agent.agent.id, phone="+998907654321")
    await session.commit()

    r = await http.post("/internal/telegram-contact", headers=INTERNAL,
                        json={"telegram_id": 5002, "phone": "+998 90 765 43 21"})
    assert r.json() == {"client_id": existing.id, "result": "linked"}


async def test_referral_applies_only_to_new_clients(http, session):
    agent_a = await make_agent(session, code="AAA")
    agent_b = await make_agent(session, code="BBB")
    await make_client(session, agent_id=agent_a.agent.id, phone="+998901010101")
    await session.commit()

    # B agentning havolasi bilan kelgan, lekin A agentning mijozi — A da qoladi
    r = await http.post("/internal/telegram-contact", headers=INTERNAL,
                        json={"telegram_id": 6001, "phone": "+998901010101", "referral_code": "ag_BBB"})
    assert r.json()["result"] == "linked"
    r = await http.get("/clients", headers=staff_headers(agent_a))
    assert len(r.json()) == 1

    # Yangi mijoz B agentga biriktiriladi
    r = await http.post("/internal/telegram-contact", headers=INTERNAL,
                        json={"telegram_id": 6002, "phone": "+998902020202", "referral_code": "ag_BBB"})
    assert r.json()["result"] == "created"
    r = await http.get("/clients", headers=staff_headers(agent_b))
    assert [c["phone"] for c in r.json()] == ["+998902020202"]


async def test_internal_endpoint_requires_key(http):
    body = {"telegram_id": 1, "phone": "+998901234567"}
    assert (await http.post("/internal/telegram-contact", json=body)).status_code == 403
    r = await http.post("/internal/telegram-contact", json=body, headers={"X-Internal-Key": "xato"})
    assert r.status_code == 403


async def test_internal_telegram_status(http):
    assert (await http.get("/internal/telegram-status/7001")).status_code == 403
    r = await http.get("/internal/telegram-status/7001", headers=INTERNAL)
    assert r.json() == {"linked": False}
    await http.post("/internal/telegram-contact", headers=INTERNAL,
                    json={"telegram_id": 7001, "phone": "+998903030303", "full_name": "Aziz"})
    r = await http.get("/internal/telegram-status/7001", headers=INTERNAL)
    assert r.json() == {"linked": True, "full_name": "Aziz"}


async def test_referral_code_ignores_case(http, session):
    agent = await make_agent(session, code="anvar")
    await session.commit()
    r = await http.post("/internal/telegram-contact", headers=INTERNAL,
                        json={"telegram_id": 6101, "phone": "+998903030303", "referral_code": "ag_Anvar"})
    assert r.json()["result"] == "created"
    r = await http.get("/clients", headers=staff_headers(agent))
    assert [c["phone"] for c in r.json()] == ["+998903030303"]
