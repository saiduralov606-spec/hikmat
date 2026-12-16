"""Dashboard statistikasi (rejadagi 2 va 4.3-bo'lim). Hamma raqam bazadan, so'rov paytida hisoblanadi.

Hisob qoidalari:
- Tushum (daromad) — faqat TASDIQLANGAN kirim to'lovlari, tasdiqlangan vaqti (`confirmed_at`) bo'yicha.
  Tasdiq kutayotgan to'lov daromadga kirmaydi. Har bir to'lov bir marta sanaladi (to'lov -> bron 1:1).
- Xarajat — tizimda yozilgan haqiqiy chiqimlar: mijozga qaytarilgan pul (refund) va agentlarga
  to'langan komissiya (`paid_at` bo'yicha). Mehmonxona, aviachipta kabi xarajatlar tizimda yuritilmaydi.
- Sof foyda = tushum − xarajat.
- Qarzdorlik = bron narxi − tasdiqlangan to'lovlar (`paid_amount`). YANGI bronlar (hali oldindan
  to'lov kutayotgan band qilish) va bekor qilinganlar kirmaydi.
- Faol bronlar — bekor qilinmagan va yakunlanmagan.
- Hamma summa USD da. So'mdagi bron summasi to'lovdagi kurs bilan, kurs bo'lmasa sozlamalardagi
  joriy kurs bilan o'tkaziladi; kurs umuman bo'lmasa summa qo'shilmaydi va `rate_missing` bilan
  ogohlantiriladi.
- Sana va vaqt Toshkent vaqti bilan (UTC+5).
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.fmt import TZ
from app.models import Agent, Booking, Client, Commission, Group, Package, Payment, User
from app.models.enums import (
    BookingPaymentStatus,
    BookingStatus,
    CommissionStatus,
    Currency,
    GroupStatus,
    PaymentKind,
    PaymentStatus,
)
from app.services import audience_service, document_service
from app.services.errors import ServiceError
from app.services.settings_service import get_usd_rate

CENT = Decimal("0.01")
ZERO = Decimal(0)

DEBT_STATUSES = [s for s in BookingStatus if s not in (BookingStatus.new, BookingStatus.cancelled)]
ACTIVE_STATUSES = [s for s in BookingStatus if s not in (BookingStatus.cancelled, BookingStatus.completed)]
# Bron yo'li tartibida (grafikda shu tartib)
STATUS_ORDER = [
    BookingStatus.new,
    BookingStatus.confirmed,
    BookingStatus.documents,
    BookingStatus.visa_processing,
    BookingStatus.visa_ready,
    BookingStatus.ticket_ready,
    BookingStatus.traveling,
    BookingStatus.completed,
    BookingStatus.cancelled,
]
MAX_RANGE_DAYS = 3 * 366


class Preset(StrEnum):
    today = "today"
    week = "week"
    month = "month"
    last_month = "last_month"
    year = "year"
    custom = "custom"


class Granularity(StrEnum):
    day = "day"
    week = "week"
    month = "month"
    year = "year"


# Grafik kamida shuncha nuqta ko'rsatadi (masalan "Bugun" filtri bilan ham 14 kunlik egri chiziq)
MIN_BUCKETS = {Granularity.day: 14, Granularity.week: 12, Granularity.month: 12, Granularity.year: 5}
MAX_BUCKETS = {Granularity.day: 400, Granularity.week: 160, Granularity.month: 60, Granularity.year: 20}


@dataclass(frozen=True)
class Period:
    preset: Preset
    start: date  # shu kun ham kiradi
    end: date  # shu kun ham kiradi
    prev_start: date
    prev_end: date

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1


def _month_start(d: date) -> date:
    return d.replace(day=1)


def _add_months(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    return date(d.year + y, m + 1, 1)


def _clamp_day(year: int, month: int, day: int) -> date:
    nxt = _add_months(date(year, month, 1), 1)
    return date(year, month, min(day, (nxt - timedelta(days=1)).day))


def resolve_period(preset: Preset, today: date, start: date | None = None, end: date | None = None) -> Period:
    """Davr va taqqoslash uchun oldingi davr (bir xil uzunlikdagi, "shu kungacha" mantiqida)."""
    if preset == Preset.today:
        y = today - timedelta(days=1)
        return Period(preset, today, today, y, y)
    if preset == Preset.week:
        s = today - timedelta(days=today.weekday())  # dushanba
        return Period(preset, s, today, s - timedelta(days=7), today - timedelta(days=7))
    if preset == Preset.month:
        s = _month_start(today)
        ps = _add_months(s, -1)
        return Period(preset, s, today, ps, _clamp_day(ps.year, ps.month, today.day))
    if preset == Preset.last_month:
        s = _add_months(_month_start(today), -1)
        e = _month_start(today) - timedelta(days=1)
        ps = _add_months(s, -1)
        return Period(preset, s, e, ps, s - timedelta(days=1))
    if preset == Preset.year:
        s = date(today.year, 1, 1)
        ps = date(today.year - 1, 1, 1)
        return Period(preset, s, today, ps, _clamp_day(today.year - 1, today.month, today.day))
    # custom
    if start is None or end is None:
        raise ServiceError("Oraliq uchun boshlanish va tugash sanasini tanlang")
    if start > end:
        raise ServiceError("Boshlanish sanasi tugash sanasidan keyin bo'lmasin")
    if (end - start).days + 1 > MAX_RANGE_DAYS:
        raise ServiceError("Oraliq 3 yildan oshmasin")
    length = (end - start).days + 1
    return Period(preset, start, end, start - timedelta(days=length), start - timedelta(days=1))


def auto_granularity(period: Period) -> Granularity:
    if period.preset == Preset.year or period.days > 120:
        return Granularity.month
    if period.days > 45:
        return Granularity.week
    return Granularity.day


def bucket_of(d: date, g: Granularity) -> date:
    if g == Granularity.day:
        return d
    if g == Granularity.week:
        return d - timedelta(days=d.weekday())
    if g == Granularity.month:
        return d.replace(day=1)
    return date(d.year, 1, 1)


def _next_bucket(b: date, g: Granularity) -> date:
    if g == Granularity.day:
        return b + timedelta(days=1)
    if g == Granularity.week:
        return b + timedelta(days=7)
    if g == Granularity.month:
        return _add_months(b, 1)
    return date(b.year + 1, 1, 1)


def _prev_bucket(b: date, g: Granularity) -> date:
    if g == Granularity.day:
        return b - timedelta(days=1)
    if g == Granularity.week:
        return b - timedelta(days=7)
    if g == Granularity.month:
        return _add_months(b, -1)
    return date(b.year - 1, 1, 1)


def chart_buckets(period: Period, g: Granularity) -> list[date]:
    """Davrni qamraydigan bo'laklar; juda qisqa davrda orqaga kengaytiriladi (MIN_BUCKETS)."""
    last = bucket_of(period.end, g)
    first = bucket_of(period.start, g)
    buckets = []
    b = first
    while b <= last:
        buckets.append(b)
        b = _next_bucket(b, g)
        if len(buckets) > MAX_BUCKETS[g]:
            raise ServiceError("Bu oraliq uchun grafik juda mayda — kattaroq qadam tanlang (hafta, oy yoki yil)")
    while len(buckets) < MIN_BUCKETS[g]:
        buckets.insert(0, _prev_bucket(buckets[0], g))
    return buckets


def _day_start(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=TZ)


def _local_date(ts: datetime) -> date:
    return ts.astimezone(TZ).date()


def _q(v: Decimal) -> Decimal:
    return v.quantize(CENT, ROUND_HALF_UP)


class _Usd:
    """Bron valyutasidagi summani USD ga o'tkazadi; kurs topilmasa qayd qiladi."""

    def __init__(self, current_rate: Decimal | None):
        self.rate = current_rate
        self.missing = False

    def __call__(self, amount: Decimal, currency: Currency, own_rate: Decimal | None = None) -> Decimal:
        if currency == Currency.USD:
            return amount
        rate = own_rate or self.rate
        if not rate:
            self.missing = True
            return ZERO
        return amount / rate


# ---------- Javob sxemasi ----------

class Hero(BaseModel):
    revenue: Decimal
    prev_revenue: Decimal
    change_pct: Decimal | None  # oldingi davr 0 bo'lsa None
    today_revenue: Decimal
    expenses: Decimal
    refunds: Decimal
    commissions_paid: Decimal
    net: Decimal


class Kpis(BaseModel):
    debt: Decimal
    debtors: int
    overdue: int
    pending_count: int
    pending_amount: Decimal
    docs_incomplete: int
    docs_stage: int
    new_bookings_today: int
    new_bookings_period: int
    clients_total: int
    clients_new_period: int
    active_bookings: int
    active_passengers: int


class SeriesPoint(BaseModel):
    start: date
    end: date  # bo'lakning oxirgi kuni
    revenue: Decimal
    expenses: Decimal
    net: Decimal


class StatusCount(BaseModel):
    status: BookingStatus
    count: int


class PaymentSplit(BaseModel):
    paid: int
    partial: int
    unpaid: int


class GroupFill(BaseModel):
    id: int
    package_name: str
    departure_date: date
    return_date: date
    total_seats: int
    reserved_seats: int
    free_seats: int
    fill_pct: Decimal
    status: GroupStatus


class AgentRow(BaseModel):
    rank: int
    agent_id: int
    name: str
    clients: int
    bookings: int
    passengers: int
    sales: Decimal
    commission: Decimal


class Debtor(BaseModel):
    booking_id: int
    code: str | None
    client_name: str
    client_phone: str | None
    departure_date: date
    payment_due_date: date
    balance: Decimal
    currency: str
    overdue: bool


class Overview(BaseModel):
    generated_at: datetime
    today: date
    currency: str = "USD"
    usd_rate: Decimal | None
    rate_missing: bool
    preset: Preset
    start: date
    end: date
    prev_start: date
    prev_end: date
    granularity: Granularity
    hero: Hero
    kpis: Kpis
    series: list[SeriesPoint]
    statuses: list[StatusCount]
    payment_split: PaymentSplit
    groups: list[GroupFill]
    agents: list[AgentRow]
    debtors: list[Debtor]
    audience: audience_service.Audience


# ---------- Hisoblash ----------

def _sum_days(daily: dict[date, Decimal], start: date, end: date) -> Decimal:
    return sum((v for d, v in daily.items() if start <= d <= end), ZERO)


async def _money_flows(session: AsyncSession, since: date, until: date, usd: _Usd):
    """Kunlik tushum, qaytarish va to'langan komissiya (USD), [since, until] Toshkent kunlari."""
    lo, hi = _day_start(since), _day_start(until + timedelta(days=1))
    revenue: dict[date, Decimal] = defaultdict(lambda: ZERO)
    refunds: dict[date, Decimal] = defaultdict(lambda: ZERO)
    commissions: dict[date, Decimal] = defaultdict(lambda: ZERO)

    rows = await session.execute(
        select(Payment.kind, Payment.booking_amount, Payment.usd_rate, Payment.confirmed_at, Booking.currency)
        .join(Booking, Booking.id == Payment.booking_id)
        .where(
            Payment.status == PaymentStatus.confirmed,
            Payment.confirmed_at >= lo,
            Payment.confirmed_at < hi,
        )
    )
    for kind, amount, rate, at, cur in rows:
        target = revenue if kind == PaymentKind.payment else refunds
        target[_local_date(at)] += usd(amount, cur, rate)

    rows = await session.execute(
        select(Commission.amount, Commission.paid_at, Booking.currency)
        .join(Booking, Booking.id == Commission.booking_id)
        .where(Commission.status == CommissionStatus.paid, Commission.paid_at >= lo, Commission.paid_at < hi)
    )
    for amount, at, cur in rows:
        commissions[_local_date(at)] += usd(amount, cur)
    return revenue, refunds, commissions


async def _kpis(session: AsyncSession, period: Period, today: date, usd: _Usd) -> tuple[Kpis, list[Debtor]]:
    p_lo, p_hi = _day_start(period.start), _day_start(period.end + timedelta(days=1))
    t_lo, t_hi = _day_start(today), _day_start(today + timedelta(days=1))
    balance = Booking.total_price - Booking.paid_amount

    debt, debtors, overdue = ZERO, 0, 0
    for total, paid, cur, due in await session.execute(
        select(Booking.total_price, Booking.paid_amount, Booking.currency, Booking.payment_due_date)
        .where(Booking.status.in_(DEBT_STATUSES), balance > 0)
    ):
        debt += usd(total - paid, cur)
        debtors += 1
        overdue += due < today

    pending_count, pending_amount = 0, ZERO
    for amount, rate, cur in await session.execute(
        select(Payment.booking_amount, Payment.usd_rate, Booking.currency)
        .join(Booking, Booking.id == Payment.booking_id)
        .where(Payment.kind == PaymentKind.payment, Payment.status == PaymentStatus.pending)
    ):
        pending_count += 1
        pending_amount += usd(amount, cur, rate)

    # Hujjati to'liq bo'lmagan bronlar: hujjat bosqichidagilar orasida haqiqiy tekshiruv bilan
    stage = (
        await session.execute(
            select(Booking, Group)
            .join(Group, Group.id == Booking.group_id)
            .where(Booking.status.in_([BookingStatus.confirmed, BookingStatus.documents]))
        )
    ).all()
    docs_incomplete = 0
    for b, g in stage:
        if not (await document_service.documents_readiness(session, b, g)).ok:
            docs_incomplete += 1

    async def count(q) -> int:
        return int(await session.scalar(q) or 0)

    active_bookings, active_pax = (
        await session.execute(
            select(func.count(Booking.id), func.coalesce(func.sum(Booking.passengers_count), 0))
            .where(Booking.status.in_(ACTIVE_STATUSES))
        )
    ).one()

    kpis = Kpis(
        debt=_q(debt),
        debtors=debtors,
        overdue=overdue,
        pending_count=pending_count,
        pending_amount=_q(pending_amount),
        docs_incomplete=docs_incomplete,
        docs_stage=len(stage),
        new_bookings_today=await count(
            select(func.count(Booking.id)).where(Booking.created_at >= t_lo, Booking.created_at < t_hi)),
        new_bookings_period=await count(
            select(func.count(Booking.id)).where(Booking.created_at >= p_lo, Booking.created_at < p_hi)),
        clients_total=await count(select(func.count(Client.id))),
        clients_new_period=await count(
            select(func.count(Client.id)).where(Client.created_at >= p_lo, Client.created_at < p_hi)),
        active_bookings=int(active_bookings),
        active_passengers=int(active_pax),
    )

    debtor_rows = await session.execute(
        select(Booking, Client.full_name, Client.phone, Group.departure_date)
        .join(Client, Client.id == Booking.client_id)
        .join(Group, Group.id == Booking.group_id)
        .where(Booking.status.in_(DEBT_STATUSES), balance > 0)
        .order_by(Booking.payment_due_date, balance.desc())
        .limit(8)
    )
    debtor_list = [
        Debtor(booking_id=b.id, code=b.code, client_name=name, client_phone=phone, departure_date=dep,
               payment_due_date=b.payment_due_date, balance=b.balance, currency=b.currency.value,
               overdue=b.payment_due_date < today)
        for b, name, phone, dep in debtor_rows
    ]
    return kpis, debtor_list


async def _bookings_in_period(session: AsyncSession, period: Period) -> tuple[list[StatusCount], PaymentSplit]:
    lo, hi = _day_start(period.start), _day_start(period.end + timedelta(days=1))
    by_status: dict[BookingStatus, int] = dict.fromkeys(STATUS_ORDER, 0)
    split = {BookingPaymentStatus.paid: 0, BookingPaymentStatus.partial: 0, BookingPaymentStatus.unpaid: 0}
    for status, pay, n in await session.execute(
        select(Booking.status, Booking.payment_status, func.count(Booking.id))
        .where(Booking.created_at >= lo, Booking.created_at < hi)
        .group_by(Booking.status, Booking.payment_status)
    ):
        by_status[status] += n
        if status != BookingStatus.cancelled:
            split[pay] += n
    return (
        [StatusCount(status=s, count=by_status[s]) for s in STATUS_ORDER],
        PaymentSplit(paid=split[BookingPaymentStatus.paid], partial=split[BookingPaymentStatus.partial],
                     unpaid=split[BookingPaymentStatus.unpaid]),
    )


async def _groups(session: AsyncSession, today: date) -> list[GroupFill]:
    rows = await session.execute(
        select(Group, Package.name)
        .join(Package, Package.id == Group.package_id)
        .where(
            Group.departure_date >= today,
            Group.status.in_([GroupStatus.open, GroupStatus.full, GroupStatus.closed]),
        )
        .order_by(Group.departure_date, Group.id)
        .limit(20)
    )
    out = []
    for g, name in rows:
        pct = Decimal(g.reserved_seats * 100) / g.total_seats if g.total_seats else ZERO
        out.append(GroupFill(
            id=g.id, package_name=name, departure_date=g.departure_date, return_date=g.return_date,
            total_seats=g.total_seats, reserved_seats=g.reserved_seats, free_seats=g.free_seats,
            fill_pct=pct.quantize(Decimal("0.1"), ROUND_HALF_UP), status=g.status,
        ))
    return out


async def _agents(session: AsyncSession, period: Period, usd: _Usd) -> list[AgentRow]:
    lo, hi = _day_start(period.start), _day_start(period.end + timedelta(days=1))
    rows: dict[int, dict] = {}
    for agent_id, name in await session.execute(
        select(Agent.id, User.full_name).join(User, User.id == Agent.user_id).where(Agent.is_active.is_(True))
    ):
        rows[agent_id] = {"name": name, "clients": 0, "bookings": 0, "passengers": 0,
                          "sales": ZERO, "commission": ZERO}

    for agent_id, n in await session.execute(
        select(Client.agent_id, func.count(Client.id))
        .where(Client.agent_id.is_not(None), Client.created_at >= lo, Client.created_at < hi)
        .group_by(Client.agent_id)
    ):
        if agent_id in rows:
            rows[agent_id]["clients"] = n

    # Davrda yaratilgan, bekor qilinmagan bronlar; komissiya — shu bronlar bo'yicha (bekor qilinmagan)
    for agent_id, pax, total, cur, comm in await session.execute(
        select(Booking.agent_id, Booking.passengers_count, Booking.total_price, Booking.currency, Commission.amount)
        .outerjoin(Commission, (Commission.booking_id == Booking.id)
                   & (Commission.status != CommissionStatus.cancelled))
        .where(
            Booking.agent_id.is_not(None),
            Booking.status != BookingStatus.cancelled,
            Booking.created_at >= lo,
            Booking.created_at < hi,
        )
    ):
        r = rows.get(agent_id)
        if r is None:
            continue
        r["bookings"] += 1
        r["passengers"] += pax
        r["sales"] += usd(total, cur)
        if comm is not None:
            r["commission"] += usd(comm, cur)

    ranked = sorted(rows.items(), key=lambda kv: (-kv[1]["sales"], -kv[1]["bookings"], kv[1]["name"]))
    return [
        AgentRow(rank=i, agent_id=aid, name=r["name"], clients=r["clients"], bookings=r["bookings"],
                 passengers=r["passengers"], sales=_q(r["sales"]), commission=_q(r["commission"]))
        for i, (aid, r) in enumerate(ranked[:10], 1)
    ]


def _change_pct(cur: Decimal, prev: Decimal) -> Decimal | None:
    if prev <= 0:
        return None
    return ((cur - prev) * 100 / prev).quantize(Decimal("0.1"), ROUND_HALF_UP)


def _series(buckets: Iterable[date], g: Granularity, revenue, refunds, commissions) -> list[SeriesPoint]:
    out = []
    for b in buckets:
        end = _next_bucket(b, g) - timedelta(days=1)
        rev = _sum_days(revenue, b, end)
        exp = _sum_days(refunds, b, end) + _sum_days(commissions, b, end)
        out.append(SeriesPoint(start=b, end=end, revenue=_q(rev), expenses=_q(exp), net=_q(rev - exp)))
    return out


async def overview(session: AsyncSession, *, today: date, now: datetime, preset: Preset,
                   start: date | None = None, end: date | None = None,
                   granularity: Granularity | None = None) -> Overview:
    period = resolve_period(preset, today, start, end)
    g = granularity or auto_granularity(period)
    buckets = chart_buckets(period, g)
    usd = _Usd(await get_usd_rate(session))

    since = min(buckets[0], period.prev_start, today)
    until = max(_next_bucket(buckets[-1], g) - timedelta(days=1), period.end, today)
    revenue, refunds, commissions = await _money_flows(session, since, until, usd)

    rev = _sum_days(revenue, period.start, period.end)
    prev = _sum_days(revenue, period.prev_start, period.prev_end)
    ref = _sum_days(refunds, period.start, period.end)
    com = _sum_days(commissions, period.start, period.end)
    hero = Hero(
        revenue=_q(rev), prev_revenue=_q(prev), change_pct=_change_pct(rev, prev),
        today_revenue=_q(revenue.get(today, ZERO)),
        expenses=_q(ref + com), refunds=_q(ref), commissions_paid=_q(com), net=_q(rev - ref - com),
    )
    kpis, debtors = await _kpis(session, period, today, usd)
    statuses, split = await _bookings_in_period(session, period)
    return Overview(
        generated_at=now, today=today, usd_rate=usd.rate, rate_missing=False,
        preset=preset, start=period.start, end=period.end,
        prev_start=period.prev_start, prev_end=period.prev_end, granularity=g,
        hero=hero, kpis=kpis, series=_series(buckets, g, revenue, refunds, commissions),
        statuses=statuses, payment_split=split, groups=await _groups(session, today),
        agents=await _agents(session, period, usd), debtors=debtors,
        audience=await audience_service.stats(session, today=today, now=now, start=period.start, end=period.end),
    ).model_copy(update={"rate_missing": usd.missing})
