"""Ishga tushirish: python -m hikmat_bot (long polling)."""

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, MenuButtonDefault, MenuButtonWebApp, WebAppInfo

from hikmat_bot.backend import Backend
from hikmat_bot.config import load_config
from hikmat_bot.handlers import start
from hikmat_bot.seen import SeenMiddleware


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher()
    # Kim kirganini backendga yozadi (dashboard "Foydalanuvchilar"); UserContext'dan keyin ishlaydi
    seen = SeenMiddleware()
    dp.update.outer_middleware(seen)
    dp["seen_middleware"] = seen
    dp.include_router(start.make_router())
    return dp


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # Token log'ga tushmasin (aiohttp so'rov manzilida bo'ladi)
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)
    config = load_config()
    bot = Bot(config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    backend = Backend(config.backend_url, config.internal_api_key)
    dp = build_dispatcher()

    await bot.set_my_commands([
        BotCommand(command="start", description="Boshlash"),
        BotCommand(command="paketlar", description="Umra paketlari"),
        BotCommand(command="aloqa", description="Aloqa"),
    ])
    # Chat pastidagi "Ilova" tugmasi — faqat Mini App manzili bo'lsa
    await bot.set_chat_menu_button(
        menu_button=MenuButtonWebApp(text="Ilova", web_app=WebAppInfo(url=config.miniapp_url))
        if config.miniapp_url else MenuButtonDefault()
    )
    await bot.delete_webhook(drop_pending_updates=False)
    me = await bot.get_me()
    logging.info("Bot ishga tushdi: @%s (backend: %s, mini app: %s)", me.username, config.backend_url,
                 config.miniapp_url or "yo'q")
    try:
        await dp.start_polling(bot, backend=backend, config=config)
    finally:
        await dp["seen_middleware"].drain()
        await backend.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
