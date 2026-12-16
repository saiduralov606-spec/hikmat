"""Bot Telegram'ga ulanmasdan tekshiriladi: soxta sessiya yuborilgan so'rovlarni yig'adi."""

from datetime import date, datetime, timedelta

import pytest
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.enums import ParseMode
from aiogram.methods import SendMessage
from aiogram.types import Chat, Contact, Message, Update, User

from hikmat_bot import texts
from hikmat_bot.__main__ import build_dispatcher
from hikmat_bot.backend import BackendError
from hikmat_bot.config import Config


class FakeSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.sent: list[SendMessage] = []

    async def make_request(self, bot, method, timeout=None):
        if isinstance(method, SendMessage):
            self.sent.append(method)
            return Message(message_id=len(self.sent), date=datetime.now(),
                           chat=Chat(id=method.chat_id, type="private"), text=method.text)
        return True

    async def stream_content(self, *a, **kw):  # pragma: no cover
        yield b""

    async def close(self):
        pass


class FakeBackend:
    def __init__(self, linked=None, packages=None, fail=False):
        self.linked = linked
        self._packages = packages or []
        self.fail = fail
        self.links: list[dict] = []
        self.seen: list[dict] = []
        self.seen_fail = False

    async def bot_seen(self, **kw):
        if self.seen_fail:
            raise BackendError("down")
        self.seen.append(kw)
        return {"ok": True}

    async def telegram_status(self, telegram_id):
        if self.fail:
            raise BackendError("down")
        return {"linked": True, "full_name": self.linked} if self.linked else {"linked": False}

    async def link_contact(self, **kw):
        self.links.append(kw)
        return {"client_id": 1, "result": "linked"}

    async def packages(self):
        if self.fail:
            raise BackendError("down")
        return self._packages

    async def link_staff(self, *, telegram_id, code):
        self.links.append({"staff": telegram_id, "code": code})
        if self.fail:
            raise BackendError("down")
        if code == "st_1_x_good":
            return {"result": "linked", "full_name": "Dilnoza", "role": "manager"}
        return {"result": "expired"}


def _config(miniapp=""):
    return Config(bot_token="123456:TEST", backend_url="http://x", internal_api_key="k",
                  miniapp_url=miniapp, office_phone="+998 71 200 00 00", office_address="")


class Harness:
    def __init__(self, backend, config):
        self.session = FakeSession()
        self.bot = Bot("123456:TEST", session=self.session,
                       default=DefaultBotProperties(parse_mode=ParseMode.HTML))
        self.dp = build_dispatcher()
        self.backend, self.config = backend, config
        self._n = 0

    async def send(self, *, text=None, contact=None, user_id=100):
        self._n += 1
        msg = Message(message_id=self._n, date=datetime.now(), chat=Chat(id=user_id, type="private"),
                      from_user=User(id=user_id, is_bot=False, first_name="Karim"), text=text,
                      contact=contact)
        before = len(self.session.sent)
        await self.dp.feed_update(self.bot, Update(update_id=self._n, message=msg),
                                  backend=self.backend, config=self.config)
        await self.dp["seen_middleware"].drain()
        return self.session.sent[before:]


async def test_new_user_referral_and_contact():
    backend = FakeBackend()
    h = Harness(backend, _config())
    out = await h.send(text="/start ag_demo1")
    assert out[0].text == texts.WELCOME_NEW
    assert out[0].reply_markup.keyboard[0][0].request_contact is True

    # Boshqa odamning kontakt kartasi — qabul qilinmaydi
    out = await h.send(contact=Contact(phone_number="998907654321", first_name="Boshqa", user_id=555))
    assert out[0].text == texts.CONTACT_NOT_OWN and backend.links == []

    out = await h.send(contact=Contact(phone_number="998901234567", first_name="Karim", last_name="Aliyev", user_id=100))
    assert backend.links == [{"telegram_id": 100, "phone": "998901234567", "full_name": "Karim Aliyev",
                              "referral_code": "ag_demo1"}]
    assert [m.text for m in out] == [texts.LINK_RESULT["linked"], texts.APP_SOON]
    # Referal kod bir marta ishlatiladi
    await h.send(contact=Contact(phone_number="998901234567", first_name="Karim", user_id=100))
    assert backend.links[-1]["referral_code"] is None


async def test_returning_user_gets_app_button():
    h = Harness(FakeBackend(linked="Karim aka"), _config("https://app.example.uz"))
    out = await h.send(text="/start")
    assert out[0].text == "Assalomu alaykum, Karim aka! Nima qilamiz?"
    assert out[1].reply_markup.inline_keyboard[0][0].web_app.url == "https://app.example.uz"


async def test_plain_start_param_is_not_referral():
    backend = FakeBackend()
    h = Harness(backend, _config())
    await h.send(text="/start promo")
    await h.send(contact=Contact(phone_number="998901234567", first_name="Karim", user_id=100))
    assert backend.links[0]["referral_code"] is None


async def test_packages_list_and_errors():
    dep = date.today() + timedelta(days=20)
    pkg = {"id": 3, "name": "Standart 14 kun", "nights_makkah": 7, "nights_madinah": 7,
           "includes": ["Viza", "Aviachipta"], "currency": "USD", "min_price": "1450.00",
           "groups": [{"departure_date": str(dep), "return_date": str(dep + timedelta(days=14)),
                       "free_seats": 6, "status": "open", "room_prices": {}}]}
    h = Harness(FakeBackend(packages=[pkg]), _config("https://app.example.uz"))
    out = await h.send(text=texts.BTN_PACKAGES)
    assert "Standart 14 kun" in out[0].text and "$1 450 dan" in out[0].text and "6 ta bo'sh joy" in out[0].text
    assert out[0].reply_markup.inline_keyboard[0][0].web_app.url.endswith("/packages/3") and "#" not in out[0].reply_markup.inline_keyboard[0][0].web_app.url

    assert (await Harness(FakeBackend(), _config()).send(text="/paketlar"))[0].text == texts.NO_PACKAGES
    assert (await Harness(FakeBackend(fail=True), _config()).send(text="/paketlar"))[0].text == texts.TECH_ERROR
    assert (await Harness(FakeBackend(fail=True), _config()).send(text="/start"))[0].text == texts.TECH_ERROR


async def test_shared_package_link_shows_package_first():
    dep = date.today() + timedelta(days=20)
    pkg = {"id": 7, "name": "VIP 14 kun", "nights_makkah": 7, "nights_madinah": 7, "includes": [],
           "currency": "USD", "min_price": "2300.00",
           "groups": [{"departure_date": str(dep), "return_date": str(dep + timedelta(days=14)),
                       "free_seats": 5, "status": "open", "room_prices": {}}]}
    backend = FakeBackend(packages=[pkg])
    h = Harness(backend, _config("https://app.example.uz"))
    out = await h.send(text="/start pk_7")
    assert out[0].text.startswith(texts.SHARED_PACKAGE_INTRO) and "VIP 14 kun" in out[0].text
    assert out[0].reply_markup.inline_keyboard[0][0].web_app.url == "https://app.example.uz/packages/7"
    assert out[1].text == texts.WELCOME_NEW  # keyin odatdagi kutib olish
    # Referal emas
    await h.send(contact=Contact(phone_number="998901234567", first_name="Karim", user_id=100))
    assert backend.links[0]["referral_code"] is None

    out = await Harness(FakeBackend(packages=[pkg]), _config("https://app.example.uz")).send(text="/start pk_99")
    assert out[0].text == texts.SHARED_PACKAGE_GONE


async def test_contacts_and_fallback():
    h = Harness(FakeBackend(), _config())
    assert "+998 71 200 00 00" in (await h.send(text=texts.BTN_CONTACTS))[0].text
    assert (await h.send(text="Narxi qancha?"))[0].text == texts.FALLBACK


@pytest.mark.parametrize("amount,cur,expected", [
    ("1450.00", "USD", "$1 450"), ("262.5", "USD", "$262,50"), ("18560000", "UZS", "18 560 000 so'm")])
def test_money(amount, cur, expected):
    assert texts.money(amount, cur) == expected


async def test_staff_link_via_start_param():
    backend = FakeBackend()
    h = Harness(backend, _config())
    out = await h.send(text="/start st_1_x_good", user_id=321)
    assert backend.links == [{"staff": 321, "code": "st_1_x_good"}]
    assert len(out) == 1 and "Telegram ulandi" in out[0].text and "Dilnoza" in out[0].text
    assert "(menejer)" in out[0].text
    # Mijoz ro'yxatdan o'tish oqimi boshlanmaydi (telefon so'ralmaydi)
    assert out[0].reply_markup is None

    out = await h.send(text="/start st_1_x_old", user_id=321)
    assert out[0].text == texts.STAFF_LINK_RESULT["expired"]

    out = await Harness(FakeBackend(fail=True), _config()).send(text="/start st_1_x_good")
    assert out[0].text == texts.TECH_ERROR


async def test_seen_is_reported_once_per_throttle_window():
    backend = FakeBackend(linked="Karim aka")
    h = Harness(backend, _config())
    clock = [1000.0]
    h.dp["seen_middleware"]._clock = lambda: clock[0]

    await h.send(text="/start")
    await h.send(text=texts.BTN_CONTACTS)
    assert backend.seen == [{"telegram_id": 100, "first_name": "Karim", "username": None}]

    await h.send(text="/start", user_id=200)
    assert [x["telegram_id"] for x in backend.seen] == [100, 200]

    clock[0] += 301  # 5 daqiqadan keyin yana yoziladi
    await h.send(text="/start")
    assert [x["telegram_id"] for x in backend.seen] == [100, 200, 100]


async def test_seen_failure_does_not_break_bot_and_retries():
    backend = FakeBackend(linked="Karim aka")
    backend.seen_fail = True
    h = Harness(backend, _config())
    out = await h.send(text="/start")
    assert out[0].text == "Assalomu alaykum, Karim aka! Nima qilamiz?"  # bot javob berdi

    backend.seen_fail = False
    await h.send(text=texts.BTN_CONTACTS)  # muvaffaqiyatsiz bo'lgani uchun darhol qayta urinadi
    assert [x["telegram_id"] for x in backend.seen] == [100]
