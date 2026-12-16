"""Fon vazifalari (rejadagi 8.10): muddati o'tgan bronlarni bekor qilish, kunlik vazifalar
va bot xabarlarini yuborish. Biznes mantiq servislarda, bu yerda faqat chaqirish va log."""

import asyncio
import logging
from datetime import UTC, datetime

import httpx
from sqlalchemy import select

from app.config import get_settings
from app.core import fmt, telegram_bot
from app.db import get_sessionmaker
from app.models import Client, Notification, User
from app.models.enums import NotificationStatus
from app.services import booking_service, daily_service

log = logging.getLogger("worker")

HOLD_EXPIRED_REASON = "Oldindan to'lov muddati o'tdi (avtomatik)"


async def cancel_expired_holds() -> list[int]:
    """Har bir bron alohida tranzaksiyada bekor qilinadi: bittasidagi xato boshqalarini to'xtatmaydi."""
    sm = get_sessionmaker()
    async with sm() as session:
        ids = await booking_service.find_expired_hold_ids(session)

    cancelled: list[int] = []
    for booking_id in ids:
        async with sm() as session:
            try:
                result = await booking_service.cancel_booking(
                    session, booking_id, reason=HOLD_EXPIRED_REASON, only_if_hold_expired=True
                )
                await session.commit()
                if result is not None:
                    cancelled.append(booking_id)
            except Exception:
                await session.rollback()
                log.exception("Bronni bekor qilib bo'lmadi: %s", booking_id)
    if cancelled:
        # Mijozga xabar cancel_booking() ichida navbatga qo'yilgan, send_notifications yuboradi
        log.info("Muddati o'tgan bronlar bekor qilindi: %s", cancelled)
    return cancelled


async def _daily(name: str, fn):
    """Kunlik vazifa bitta tranzaksiyada: xato bo'lsa hech narsa yozilmaydi, ertaga qayta uriniladi."""
    async with get_sessionmaker()() as session:
        try:
            result = await fn(session, fmt.today())
            await session.commit()
        except Exception:
            await session.rollback()
            log.exception("%s bajarilmadi", name)
            return None
    log.info("%s: %s", name, result)
    return result


async def trip_status_update():
    return await _daily("trip_status_update", daily_service.trip_status_update)


async def director_daily_report():
    return await _daily("director_daily_report", daily_service.director_daily_report)


async def payment_reminders():
    return await _daily("payment_reminders", daily_service.payment_reminders)


async def document_reminders():
    return await _daily("document_reminders", daily_service.document_reminders)


async def departure_reminders():
    return await _daily("departure_reminders", daily_service.departure_reminders)


SEND_BATCH = 30
SEND_PAUSE = 0.05  # ~20 xabar/soniya — Telegram cheklovidan past


async def send_notifications() -> dict[str, int]:
    """Navbatdagi xabarlarni (mijoz va xodimlarga) Telegram'ga yuboradi.

    Ikki marta ketmasligi uchun (CLAUDE.md, 10-qoida): xabar avval `sending` qilib saqlanadi,
    keyin yuboriladi. Worker yuborish o'rtasida to'xtab qolsa, xabar `sending` da qoladi va
    qayta yuborilmaydi — ikki marta borgandan ko'ra bitta xabar yo'qolgani yaxshi.
    """
    s = get_settings()
    stats = {"sent": 0, "failed": 0}
    if not s.bot_token:
        return stats
    sm = get_sessionmaker()
    async with sm() as session:
        rows = (
            await session.execute(
                select(Notification, Client.telegram_id, User.telegram_id, User.is_active)
                .outerjoin(Client, Client.id == Notification.client_id)
                .outerjoin(User, User.id == Notification.user_id)
                .where(Notification.status == NotificationStatus.queued)
                .order_by(Notification.id)
                .limit(SEND_BATCH)
                .with_for_update(of=Notification, skip_locked=True)
            )
        ).all()
        batch = []
        for n, client_chat, user_chat, user_active in rows:
            n.status = NotificationStatus.sending
            payload = n.payload or {}
            if n.client_id is not None:
                chat = client_chat
                markup = telegram_bot.open_button(s.miniapp_url, payload.get("open"))
            else:
                chat = user_chat if user_active else None
                markup = telegram_bot.url_button(s.panel_url, payload.get("panel"))
            batch.append((n.id, n.client_id, chat, n.text, markup))
        await session.commit()

    if not batch:
        return stats
    async with httpx.AsyncClient(timeout=15) as http:
        for nid, client_id, chat_id, text, markup in batch:
            if chat_id is None:
                error: str | None = "Telegram'ga bog'lanmagan"
            else:
                error = await telegram_bot.send_message(http, s.bot_token, chat_id, text, markup)
            async with sm() as session:
                n = await session.get(Notification, nid)
                if n is not None:
                    n.status = NotificationStatus.failed if error else NotificationStatus.sent
                    n.error = error
                    n.sent_at = None if error else datetime.now(UTC)
                # Mijoz botni bloklagan: keyingi xabarlar navbatga yozilmaydi (/start bosganda tiklanadi)
                if error and client_id is not None and telegram_bot.is_blocked(error):
                    client = await session.get(Client, client_id)
                    if client is not None:
                        client.bot_blocked = True
                await session.commit()
            stats["failed" if error else "sent"] += 1
            if error:
                log.warning("Xabar yuborilmadi (notification %s): %s", nid, error)
            await asyncio.sleep(SEND_PAUSE)
    log.info("Xabarlar: yuborildi %s, xato %s", stats["sent"], stats["failed"])
    return stats
