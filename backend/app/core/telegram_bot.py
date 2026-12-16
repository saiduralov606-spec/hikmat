"""Telegram Bot API orqali xabar yuborish (worker ishlatadi). Token logga yozilmaydi."""

import asyncio
import logging

import httpx

log = logging.getLogger("worker.telegram")

API = "https://api.telegram.org"


def open_button(miniapp_url: str, path: str | None) -> dict | None:
    """Xabar ostidagi "Ilovada ochish" tugmasi. Mini App faqat https bilan ochiladi."""
    if not path or not miniapp_url.startswith("https://"):
        return None
    url = miniapp_url.rstrip("/") + path
    return {"inline_keyboard": [[{"text": "Ilovada ochish", "web_app": {"url": url}}]]}


def url_button(panel_url: str, path: str | None) -> dict | None:
    """Xodim xabari ostidagi "Panelda ochish" tugmasi. Telegram localhost/http manzilni qabul qilmaydi."""
    if not path or not panel_url.startswith("https://"):
        return None
    return {"inline_keyboard": [[{"text": "Panelda ochish", "url": panel_url.rstrip("/") + path}]]}


def is_blocked(error: str) -> bool:
    """403: foydalanuvchi botni bloklagan yoki akkaunti o'chirilgan."""
    return error.startswith("403")


async def send_message(http: httpx.AsyncClient, token: str, chat_id: int, text: str,
                       reply_markup: dict | None = None) -> str | None:
    """None — yuborildi; aks holda xato matni. 429 bo'lsa ko'rsatilgan vaqt kutiladi va bir marta qayta urinadi."""
    body: dict = {"chat_id": chat_id, "text": text, "disable_web_page_preview": True}
    if reply_markup:
        body["reply_markup"] = reply_markup
    for attempt in range(2):
        try:
            r = await http.post(f"{API}/bot{token}/sendMessage", json=body)
        except httpx.HTTPError as e:
            # Xato matnida so'rov manzili (token bilan) bo'lishi mumkin — faqat turini yozamiz
            return f"tarmoq xatosi: {type(e).__name__}"
        if r.status_code == 200:
            return None
        try:
            data = r.json()
        except ValueError:
            data = {}
        if r.status_code == 429 and attempt == 0:
            wait = min(int(data.get("parameters", {}).get("retry_after", 1)), 30)
            await asyncio.sleep(wait)
            continue
        return f"{r.status_code}: {data.get('description', 'xato')}"[:300]
    return "429: juda ko'p so'rov"
