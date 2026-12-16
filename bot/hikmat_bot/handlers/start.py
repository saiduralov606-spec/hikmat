"""/start, referal kod, telefon raqamini bog'lash, paketlar va aloqa."""

import logging

from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from hikmat_bot import keyboards, texts
from hikmat_bot.backend import Backend, BackendError
from hikmat_bot.config import Config

log = logging.getLogger(__name__)

REFERRAL_PREFIX = "ag_"
STAFF_PREFIX = "st_"  # panel "Telegram'ni ulash" havolasi: xodim ish xabarlarini oladi
PACKAGE_PREFIX = "pk_"  # Mini App'dagi "Ulashish": t.me/<bot>?start=pk_<paket id>


async def _show_shared_package(message: Message, arg: str, backend: Backend, config: Config) -> None:
    """Do'sti ulashgan paket: avval o'sha paket kartochkasi (ilovada ochish tugmasi bilan)."""
    pid = arg[len(PACKAGE_PREFIX):]
    if not pid.isdigit():
        return
    try:
        items = await backend.packages()
    except BackendError:
        log.exception("packages")
        return
    pkg = next((p for p in items if str(p["id"]) == pid), None)
    if pkg is None:
        await message.answer(texts.SHARED_PACKAGE_GONE)
        return
    markup = keyboards.open_app(config.miniapp_url, f"/packages/{pkg['id']}") if config.miniapp_url else None
    await message.answer(texts.SHARED_PACKAGE_INTRO + "\n\n" + texts.package_card(pkg), reply_markup=markup)


async def _show_app(message: Message, config: Config) -> None:
    if config.miniapp_url:
        await message.answer(texts.APP_HINT, reply_markup=keyboards.open_app(config.miniapp_url))
    else:
        await message.answer(texts.APP_SOON)


async def _link_staff(message: Message, code: str, backend: Backend) -> None:
    try:
        res = await backend.link_staff(telegram_id=message.from_user.id, code=code)
    except BackendError:
        log.exception("link_staff")
        await message.answer(texts.TECH_ERROR)
        return
    result = res.get("result", "invalid")
    text = texts.STAFF_LINK_RESULT.get(result, texts.STAFF_LINK_RESULT["invalid"])
    await message.answer(text.format(name=res.get("full_name", ""),
                                     role=texts.ROLE_NAME.get(res.get("role", ""), "")))


async def start(message: Message, command: CommandObject, state: FSMContext, backend: Backend,
                config: Config) -> None:
    if command.args and command.args.startswith(STAFF_PREFIX):
        await _link_staff(message, command.args, backend)
        return
    if command.args and command.args.startswith(PACKAGE_PREFIX):
        await _show_shared_package(message, command.args, backend, config)
    # t.me/<bot>?start=ag_<kod> — agent havolasi. Kontakt kelguncha eslab turamiz.
    if command.args and command.args.startswith(REFERRAL_PREFIX):
        await state.update_data(referral=command.args)
    try:
        status = await backend.telegram_status(message.from_user.id)
    except BackendError:
        log.exception("telegram_status")
        await message.answer(texts.TECH_ERROR)
        return
    if status.get("linked"):
        await message.answer(texts.WELCOME_BACK.format(name=status.get("full_name") or ""),
                             reply_markup=keyboards.main_menu())
        await _show_app(message, config)
    else:
        await message.answer(texts.WELCOME_NEW, reply_markup=keyboards.ask_contact())


async def contact(message: Message, state: FSMContext, backend: Backend, config: Config) -> None:
    # Boshqa odamning kontakt kartasini yuborish mumkin — faqat o'zinikini qabul qilamiz
    if message.contact.user_id != message.from_user.id:
        await message.answer(texts.CONTACT_NOT_OWN, reply_markup=keyboards.ask_contact())
        return
    data = await state.get_data()
    full_name = " ".join(
        x for x in (message.contact.first_name, message.contact.last_name) if x
    ) or message.from_user.full_name
    try:
        result = await backend.link_contact(
            telegram_id=message.from_user.id,
            phone=message.contact.phone_number,
            full_name=full_name,
            referral_code=data.get("referral"),
        )
    except BackendError:
        log.exception("link_contact")
        await message.answer(texts.TECH_ERROR)
        return
    await state.clear()
    await message.answer(texts.LINK_RESULT.get(result.get("result"), texts.LINK_RESULT["created"]),
                         reply_markup=keyboards.main_menu())
    await _show_app(message, config)


async def packages(message: Message, backend: Backend, config: Config) -> None:
    try:
        items = await backend.packages()
    except BackendError:
        log.exception("packages")
        await message.answer(texts.TECH_ERROR)
        return
    if not items:
        await message.answer(texts.NO_PACKAGES)
        return
    for p in items[:10]:
        markup = keyboards.open_app(config.miniapp_url, f"/packages/{p['id']}") if config.miniapp_url else None
        await message.answer(texts.package_card(p), reply_markup=markup)


async def contacts(message: Message, config: Config) -> None:
    await message.answer(texts.contacts(config.office_phone, config.office_address))


async def fallback(message: Message) -> None:
    # AI yordamchi keyin shu yerga ulanadi (rejadagi bot/handlers/faq.py)
    await message.answer(texts.FALLBACK, reply_markup=keyboards.main_menu())


def make_router() -> Router:
    """Har chaqirilganda yangi router (aiogram routerni faqat bitta dispatcherga ulaydi)."""
    router = Router(name="start")
    router.message.register(start, CommandStart())
    router.message.register(contact, F.contact)
    router.message.register(packages, Command("paketlar"))
    router.message.register(packages, F.text == texts.BTN_PACKAGES)
    router.message.register(contacts, Command("aloqa"))
    router.message.register(contacts, F.text == texts.BTN_CONTACTS)
    router.message.register(fallback, F.text)  # oxirida: boshqa hech biri mos kelmasa
    return router
