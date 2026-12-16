import asyncio
import logging
from datetime import datetime, time

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.core.fmt import TZ
from app.core.runtime import run
from app.worker import jobs

# Kunlik vazifalar, Toshkent vaqti (rejadagi 8.10 jadvali)
DAILY = [
    (jobs.trip_status_update, time(0, 5)),
    (jobs.director_daily_report, time(8, 30)),
    (jobs.payment_reminders, time(9, 0)),
    (jobs.document_reminders, time(10, 0)),
    (jobs.departure_reminders, time(11, 0)),
]
# Worker kun o'rtasida qayta ishga tushsa, bugun o'tib ketgan vazifa darhol bajariladi
# (takror xabar ketmaydi — servislar notifications jadvalini tekshiradi). Kechasi mijozni
# bezovta qilmaslik uchun 21:00 dan keyin faqat holatlar yangilanadi.
CATCH_UP_UNTIL = time(21, 0)


def catch_up_jobs(now: time) -> list:
    due = [fn for fn, at in DAILY if at <= now]
    if now >= CATCH_UP_UNTIL:
        due = [fn for fn in due if fn is jobs.trip_status_update]
    return due


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    # httpx har bir so'rov manzilini yozadi — Telegram manzilida bot tokeni bor, logga tushmasin
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    log = logging.getLogger("worker")
    scheduler = AsyncIOScheduler(timezone=TZ)

    scheduler.add_job(
        jobs.cancel_expired_holds, IntervalTrigger(minutes=10), max_instances=1, coalesce=True
    )
    # Bot xabarlari: voqea yoki kunlik vazifa navbatga yozadi, shu yerda yuboriladi
    scheduler.add_job(
        jobs.send_notifications, IntervalTrigger(seconds=30), max_instances=1, coalesce=True
    )
    for fn, at in DAILY:
        scheduler.add_job(
            fn,
            CronTrigger(hour=at.hour, minute=at.minute, timezone=TZ),
            max_instances=1,
            coalesce=True,
            misfire_grace_time=3600,
        )
    # Keyingi bosqichlarda: process_broadcasts, export_to_sheets, commission_month_close

    scheduler.start()
    log.info("Worker ishga tushdi")
    for fn in catch_up_jobs(datetime.now(TZ).time()):
        log.info("Bugungi vazifa o'tkazib yuborilgan, hozir bajariladi: %s", fn.__name__)
        await fn()
    await asyncio.Event().wait()


if __name__ == "__main__":
    run(main())
