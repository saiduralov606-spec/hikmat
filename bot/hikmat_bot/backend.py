"""Backend API bilan aloqa."""

from typing import Any

import aiohttp


class BackendError(Exception):
    pass


class Backend:
    def __init__(self, base_url: str, internal_key: str):
        self._base = base_url
        self._key = internal_key
        self._session: aiohttp.ClientSession | None = None

    def _http(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15))
        return self._session

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()

    async def _request(self, method: str, path: str, **kw) -> Any:
        try:
            async with self._http().request(
                method, self._base + path, headers={"X-Internal-Key": self._key}, **kw
            ) as r:
                if r.status >= 400:
                    raise BackendError(f"{method} {path}: {r.status} {await r.text()}")
                return await r.json()
        except aiohttp.ClientError as e:
            raise BackendError(f"{method} {path}: {e}") from e

    async def telegram_status(self, telegram_id: int) -> dict:
        return await self._request("GET", f"/internal/telegram-status/{telegram_id}")

    async def link_contact(self, *, telegram_id: int, phone: str, full_name: str,
                           referral_code: str | None) -> dict:
        return await self._request("POST", "/internal/telegram-contact", json={
            "telegram_id": telegram_id, "phone": phone, "full_name": full_name,
            "referral_code": referral_code,
        })

    async def bot_seen(self, *, telegram_id: int, first_name: str, username: str | None) -> dict:
        return await self._request("POST", "/internal/bot-seen", json={
            "telegram_id": telegram_id, "first_name": first_name[:256], "username": username,
        })

    async def link_staff(self, *, telegram_id: int, code: str) -> dict:
        return await self._request("POST", "/internal/staff-telegram", json={
            "telegram_id": telegram_id, "code": code,
        })

    async def packages(self) -> list[dict]:
        return await self._request("GET", "/public/packages")
