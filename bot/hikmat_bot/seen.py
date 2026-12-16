"""Botga kim kirganini backendga yozish (panel dashboardidagi "Foydalanuvchilar").

Har bir update (xabar, tugma) da ishlaydi, lekin bitta odam uchun THROTTLE_SECONDS da ko'pi bilan
bir marta backendga yuboriladi. Yuborish fonda bo'ladi: backend sekin yoki ishlamasa ham
bot javobi kechikmaydi va xato foydalanuvchiga ko'rinmaydi.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Update

from hikmat_bot.backend import BackendError

log = logging.getLogger(__name__)

THROTTLE_SECONDS = 300
MAX_TRACKED = 50_000  # xotira cheksiz o'smasin


class SeenMiddleware(BaseMiddleware):
    def __init__(self, throttle_seconds: float = THROTTLE_SECONDS, clock: Callable[[], float] = time.monotonic):
        self._throttle = throttle_seconds
        self._clock = clock
        self._last: dict[int, float] = {}
        self._tasks: set[asyncio.Task] = set()

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        backend = data.get("backend")
        # Botni bloklash/ochish (my_chat_member) "kirdi" hisoblanmaydi
        skip = isinstance(event, Update) and event.my_chat_member is not None
        if user is not None and not user.is_bot and backend is not None and not skip:
            now = self._clock()
            last = self._last.get(user.id)
            if last is None or now - last >= self._throttle:
                if len(self._last) >= MAX_TRACKED:
                    self._last.clear()
                self._last[user.id] = now
                first_name = " ".join(filter(None, [user.first_name, user.last_name]))
                task = asyncio.create_task(self._send(backend, user.id, first_name, user.username))
                self._tasks.add(task)
                task.add_done_callback(self._tasks.discard)
        return await handler(event, data)

    async def _send(self, backend, telegram_id: int, first_name: str, username: str | None) -> None:
        try:
            await backend.bot_seen(telegram_id=telegram_id, first_name=first_name, username=username)
        except (BackendError, TimeoutError) as e:  # statistika uchun — bot ishi to'xtamasin
            self._last.pop(telegram_id, None)  # keyingi xabarda qayta urinadi
            log.warning("bot-seen yuborilmadi (%s): %s", telegram_id, e)

    async def drain(self) -> None:
        """Fondagi yuborishlar tugashini kutadi (testlar va to'xtash uchun)."""
        if self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)
