"""Bot va Mini App foydalanuvchilari: kim qachon kirgan, nechtasi faol.

- Bot har bir xabar/tugmada /internal/bot-seen ni chaqiradi (bitta odam uchun 5 daqiqada ko'pi bilan bir marta).
- Mini App ochilganda /auth/telegram imzosi tekshirilgan initData'dagi id bilan yoziladi.
- Xodimlar (Telegram'i panel akkauntiga ulangan) statistikaga kirmaydi.
- Sana va vaqt Toshkent vaqti bilan.
"""

from datetime import date, datetime, time, timedelta

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.fmt import TZ
from app.models import BotUser, Client, User

ACTIVE_NOW_MINUTES = 15
RECENT_LIMIT = 10


async def touch(
    session: AsyncSession,
    *,
    telegram_id: int,
    first_name: str | None,
    username: str | None,
    now: datetime,
    miniapp: bool = False,
) -> None:
    """Foydalanuvchini yozadi yoki oxirgi kirgan vaqtini yangilaydi (bitta so'rov, poyga xavfsiz)."""
    values: dict = {
        "telegram_id": telegram_id,
        "first_name": (first_name or "").strip()[:128],
        "username": (username or "").strip().lstrip("@")[:64] or None,
        "first_seen_at": now,
        "last_seen_at": now,
    }
    if miniapp:
        values.update(miniapp_first_at=now, miniapp_last_at=now)
    stmt = pg_insert(BotUser).values(**values)
    ex = stmt.excluded
    update = {
        "last_seen_at": func.greatest(BotUser.last_seen_at, ex.last_seen_at),
        # Bo'sh ism kelsa eskisi qoladi
        "first_name": func.coalesce(func.nullif(ex.first_name, ""), BotUser.first_name),
        "username": func.coalesce(ex.username, BotUser.username),
    }
    if miniapp:
        update["miniapp_first_at"] = func.coalesce(BotUser.miniapp_first_at, ex.miniapp_first_at)
        update["miniapp_last_at"] = func.greatest(BotUser.miniapp_last_at, ex.miniapp_last_at)
    await session.execute(stmt.on_conflict_do_update(index_elements=[BotUser.telegram_id], set_=update))


class RecentUser(BaseModel):
    telegram_id: int
    name: str
    username: str | None
    first_seen_at: datetime
    last_seen_at: datetime
    registered: bool  # telefon yuborgan, mijoz kartasi bor
    miniapp: bool  # Mini App'ni ochgan


class Audience(BaseModel):
    total: int
    new_today: int
    new_period: int
    active_now: int  # oxirgi ACTIVE_NOW_MINUTES daqiqada
    active_now_minutes: int = ACTIVE_NOW_MINUTES
    active_today: int
    active_week: int  # oxirgi 7 kun (bugun bilan)
    registered: int
    miniapp_total: int
    miniapp_today: int
    recent: list[RecentUser]


def _day_start(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=TZ)


async def stats(session: AsyncSession, *, today: date, now: datetime, start: date, end: date) -> Audience:
    """start..end — dashboarddagi tanlangan davr (ikkala kun ham kiradi)."""
    staff_ids = select(User.telegram_id).where(User.telegram_id.is_not(None))
    not_staff = BotUser.telegram_id.not_in(staff_ids)
    t_lo = _day_start(today)
    p_lo, p_hi = _day_start(start), _day_start(end + timedelta(days=1))

    def n(cond):
        return func.count(BotUser.id).filter(cond)

    row = (
        await session.execute(
            select(
                func.count(BotUser.id),
                n(BotUser.first_seen_at >= t_lo),
                n((BotUser.first_seen_at >= p_lo) & (BotUser.first_seen_at < p_hi)),
                n(BotUser.last_seen_at >= now - timedelta(minutes=ACTIVE_NOW_MINUTES)),
                n(BotUser.last_seen_at >= t_lo),
                n(BotUser.last_seen_at >= _day_start(today - timedelta(days=6))),
                n(BotUser.miniapp_first_at.is_not(None)),
                n(BotUser.miniapp_last_at >= t_lo),
            ).where(not_staff)
        )
    ).one()

    registered = await session.scalar(
        select(func.count(Client.id)).where(Client.telegram_id.is_not(None))
    )

    recent_rows = await session.execute(
        select(BotUser, Client.full_name, Client.id)
        .outerjoin(Client, Client.telegram_id == BotUser.telegram_id)
        .where(not_staff)
        .order_by(BotUser.last_seen_at.desc(), BotUser.id.desc())
        .limit(RECENT_LIMIT)
    )
    recent = [
        RecentUser(
            telegram_id=u.telegram_id,
            name=client_name or u.first_name or "Ismsiz",
            username=u.username,
            first_seen_at=u.first_seen_at,
            last_seen_at=u.last_seen_at,
            registered=client_id is not None,
            miniapp=u.miniapp_first_at is not None,
        )
        for u, client_name, client_id in recent_rows
    ]
    total, new_today, new_period, active_now, active_today, active_week, mini_total, mini_today = row
    return Audience(
        total=total, new_today=new_today, new_period=new_period, active_now=active_now,
        active_today=active_today, active_week=active_week, registered=int(registered or 0),
        miniapp_total=mini_total, miniapp_today=mini_today, recent=recent,
    )
