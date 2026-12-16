"""Dashboard "Foydalanuvchilar": bot va Mini App'ga kirganlar."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update

from app.core.fmt import TZ  # davr Toshkent kunlari bilan hisoblanadi
from app.models import BotUser
from app.models.enums import UserRole
from tests.conftest import TEST_BOT_TOKEN, TEST_INTERNAL_KEY
from tests.factories import make_agent, make_client, make_init_data, make_user, staff_headers

KEY = {"X-Internal-Key": TEST_INTERNAL_KEY}


async def _seen(http, telegram_id: int, first_name: str = "Karim", username: str | None = None):
    r = await http.post("/internal/bot-seen", headers=KEY,
                        json={"telegram_id": telegram_id, "first_name": first_name, "username": username})
    assert r.status_code == 200, r.text


async def _audience(http, user, **params) -> dict:
    r = await http.get("/dashboard/overview", headers=staff_headers(user), params=params)
    assert r.status_code == 200, r.text
    return r.json()["audience"]


async def _row(session, telegram_id: int) -> BotUser:
    session.expire_all()
    return (await session.execute(select(BotUser).where(BotUser.telegram_id == telegram_id))).scalar_one()


async def test_bot_seen_requires_internal_key(http, session):
    r = await http.post("/internal/bot-seen", json={"telegram_id": 1, "first_name": "X"})
    assert r.status_code == 403
    r = await http.post("/internal/bot-seen", headers={"X-Internal-Key": "wrong"}, json={"telegram_id": 1})
    assert r.status_code == 403
    assert (await session.execute(select(BotUser))).first() is None


async def test_bot_seen_upserts_and_keeps_first_seen(http, session):
    await _seen(http, 501, "Karim", "@karim_uz")
    first = await _row(session, 501)
    assert first.first_name == "Karim" and first.username == "karim_uz" and first.miniapp_first_at is None
    old_first = first.first_seen_at - timedelta(days=3)
    old_last = first.last_seen_at - timedelta(days=3)

    await session.execute(update(BotUser).where(BotUser.telegram_id == 501).values(
        first_seen_at=old_first, last_seen_at=old_last))
    await session.commit()

    # Ism bo'sh kelsa eskisi qoladi, username o'zgarsa yangilanadi
    await _seen(http, 501, "", "karim_new")
    again = await _row(session, 501)
    assert again.first_name == "Karim" and again.username == "karim_new"
    assert again.first_seen_at == old_first  # birinchi kelgan vaqt o'zgarmaydi
    assert again.last_seen_at > old_last + timedelta(days=2)  # oxirgi kirgan vaqt yangilandi
    assert len((await session.execute(select(BotUser))).all()) == 1


async def test_miniapp_open_is_recorded_even_before_contact(http, session):
    r = await http.post("/auth/telegram", json={"init_data": make_init_data(TEST_BOT_TOKEN, 777)})
    assert r.status_code == 200 and r.json()["status"] == "contact_required"
    row = await _row(session, 777)
    assert row.miniapp_first_at is not None and row.miniapp_last_at is not None

    # Imzosi noto'g'ri initData hech narsa yozmaydi
    bad = make_init_data("999:other-token", 778)
    assert (await http.post("/auth/telegram", json={"init_data": bad})).status_code == 401
    assert (await session.execute(select(BotUser).where(BotUser.telegram_id == 778))).first() is None


async def test_dashboard_audience_counts(http, session):
    director = await make_user(session, UserRole.director)
    staff = await make_user(session, UserRole.manager)
    staff.telegram_id = 900  # xodim statistikaga kirmaydi
    await make_client(session, telegram_id=601)  # ro'yxatdan o'tgan mijoz
    await session.commit()

    for tid in (600, 601, 602, 603, 900):
        await _seen(http, tid, f"User{tid}")
    await http.post("/auth/telegram", json={"init_data": make_init_data(TEST_BOT_TOKEN, 602)})

    now = datetime.now(UTC)
    # 603: 10 kun oldin kelgan, 2 kun oldin oxirgi marta kirgan
    await session.execute(update(BotUser).where(BotUser.telegram_id == 603).values(
        first_seen_at=now - timedelta(days=10), last_seen_at=now - timedelta(days=2)))
    # 600: bugun emas, 40 kun oldin kelgan va o'shanda kirgan
    await session.execute(update(BotUser).where(BotUser.telegram_id == 600).values(
        first_seen_at=now - timedelta(days=40), last_seen_at=now - timedelta(days=40)))
    await session.commit()

    a = await _audience(http, director, period="custom",
                        start=str((now.astimezone(TZ) - timedelta(days=15)).date()), end=str(now.astimezone(TZ).date()))
    assert a["total"] == 4  # xodim (900) hisobga olinmaydi
    assert a["new_today"] == 2  # 601, 602
    assert a["new_period"] == 3  # 601, 602, 603
    assert a["active_now"] == 2 and a["active_today"] == 2
    assert a["active_week"] == 3
    assert a["registered"] == 1
    assert a["miniapp_total"] == 1 and a["miniapp_today"] == 1

    recent = a["recent"]
    assert [u["telegram_id"] for u in recent][-2:] == [603, 600]
    assert 900 not in [u["telegram_id"] for u in recent]
    by_id = {u["telegram_id"]: u for u in recent}
    assert by_id[601]["registered"] is True and by_id[601]["name"] == "Karim aka"  # mijoz kartasidagi ism
    assert by_id[602]["miniapp"] is True and by_id[602]["registered"] is False
    assert by_id[603]["name"] == "User603"


async def test_agent_cannot_see_audience(http, session):
    agent = await make_agent(session)
    await session.commit()
    r = await http.get("/dashboard/overview", headers=staff_headers(agent))
    assert r.status_code == 403
