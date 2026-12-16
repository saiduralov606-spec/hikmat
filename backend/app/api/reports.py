"""Excel hisobotlar (rejadagi 4.3 va 15.3).

Viza ro'yxati va rooming list menejer uchun (vizani u topshiradi), moliyaviy hisobotlar — direktor
(to'lovlar — kassir ham). Har bir yuklab olish audit logga yoziladi: kim, qachon, qaysi hisobot.
"""

import io
import re
from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Annotated
from urllib.parse import quote
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import select
from sqlalchemy.orm import aliased

from app.config import get_settings
from app.core.audit import audit
from app.core.permissions import SessionDep, require_roles
from app.models import Agent, Booking, Client, Commission, Group, Package, Passenger, Payment, User
from app.models.enums import BookingStatus, PaymentKind, PaymentStatus, UserRole
from app.services.document_service import passport_valid

router = APIRouter(prefix="/reports", tags=["reports"])

GroupReader = Annotated[User, Depends(require_roles(UserRole.director, UserRole.manager))]
Director = Annotated[User, Depends(require_roles(UserRole.director))]
CashReader = Annotated[User, Depends(require_roles(UserRole.director, UserRole.cashier))]

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MONEY = "#,##0.00"
DATE = "DD.MM.YYYY"
DATETIME = "DD.MM.YYYY HH:MM"

BOOKING_STATUS = {
    "new": "Yangi", "confirmed": "Tasdiqlandi", "documents": "Hujjatlar",
    "visa_processing": "Viza jarayonida", "visa_ready": "Viza tayyor", "ticket_ready": "Chipta tayyor",
    "traveling": "Safarda", "completed": "Yakunlandi", "cancelled": "Bekor qilingan",
}
PAYMENT_STATUS = {"unpaid": "To'lanmagan", "partial": "Qisman", "paid": "To'liq"}
ROOM = {"quad": "4 kishilik", "triple": "3 kishilik", "double": "2 kishilik"}
GENDER = {"male": "M", "female": "F"}
VISA = {"not_started": "Topshirilmagan", "submitted": "Topshirildi", "issued": "Berildi", "rejected": "Rad etildi"}
METHOD = {"cash": "Naqd", "card": "Karta", "transfer": "O'tkazma", "click": "Click", "payme": "Payme"}
COMMISSION = {"calculated": "Hisoblangan", "approved": "Tasdiqlangan", "paid": "To'langan", "cancelled": "Bekor"}


# ---------- Excel yordamchilari ----------
def _sheet(ws: Worksheet, title: str, subtitle: str, headers: list[str], rows: list[list],
           formats: dict[int, str] | None = None, widths: list[int] | None = None) -> None:
    ws.title = title[:31]
    ws.append([subtitle])
    ws["A1"].font = Font(bold=True, size=12)
    ws.append([f"Tuzildi: {datetime.now(ZoneInfo(get_settings().timezone)):%d.%m.%Y %H:%M}"])
    ws["A2"].font = Font(color="666666", size=9)
    ws.append([])
    ws.append(headers)
    head_row = 4
    for c in ws[head_row]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="E8EEF7")
        c.alignment = Alignment(vertical="center", wrap_text=True)
    for r in rows:
        ws.append(r)
    for col, fmt in (formats or {}).items():
        for row in ws.iter_rows(min_row=head_row + 1, min_col=col, max_col=col):
            row[0].number_format = fmt
    for i, w in enumerate(widths or [], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = ws.cell(row=head_row + 1, column=1)
    if rows:
        ws.auto_filter.ref = f"A{head_row}:{get_column_letter(len(headers))}{head_row + len(rows)}"


def _xlsx(wb: Workbook, filename: str) -> Response:
    buf = io.BytesIO()
    wb.save(buf)
    ascii_name = re.sub(r"[^A-Za-z0-9._-]+", "-", filename)
    return Response(
        buf.getvalue(),
        media_type=XLSX,
        headers={
            "Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}",
            "Cache-Control": "private, no-store",
        },
    )


def _slug(s: str) -> str:
    return re.sub(r"[^\w-]+", "-", s, flags=re.UNICODE).strip("-")


def _local(dt: datetime | None) -> datetime | None:
    """Excel vaqt zonasini bilmaydi: Toshkent vaqtiga o'tkazib, zonasiz yoziladi."""
    if dt is None:
        return None
    return dt.astimezone(ZoneInfo(get_settings().timezone)).replace(tzinfo=None)


def _range(date_from: date, date_to: date) -> tuple[datetime, datetime]:
    if date_to < date_from:
        raise HTTPException(400, "Sana oralig'i noto'g'ri")
    if (date_to - date_from).days > 400:
        raise HTTPException(400, "Oraliq 400 kundan oshmasin")
    tz = ZoneInfo(get_settings().timezone)
    start = datetime.combine(date_from, time.min, tz).astimezone(UTC)
    end = datetime.combine(date_to + timedelta(days=1), time.min, tz).astimezone(UTC)
    return start, end


async def _group(session, group_id: int) -> tuple[Group, Package]:
    row = (await session.execute(
        select(Group, Package).join(Package, Package.id == Group.package_id).where(Group.id == group_id)
    )).first()
    if row is None:
        raise HTTPException(404, "Guruh topilmadi")
    return row[0], row[1]


def _log(session, request: Request, user: User, kind: str, params: dict) -> None:
    audit(session, action="report.export", entity="report", entity_id=None, user_id=user.id,
          new={"type": kind, **params}, ip=request.client.host if request.client else None)


AgentUser = aliased(User)


# ---------- Guruh hisobotlari ----------
@router.get("/group.xlsx")
async def group_list(group_id: int, request: Request, session: SessionDep, user: GroupReader):
    """Guruh ro'yxati: bronlar, mijozlar, to'lov holati."""
    group, package = await _group(session, group_id)
    rows = await session.execute(
        select(Booking, Client, AgentUser.full_name)
        .join(Client, Client.id == Booking.client_id)
        .outerjoin(Agent, Agent.id == Booking.agent_id)
        .outerjoin(AgentUser, AgentUser.id == Agent.user_id)
        .where(Booking.group_id == group_id, Booking.status != BookingStatus.cancelled)
        .order_by(Booking.id)
    )
    data = []
    for i, (b, c, agent) in enumerate(rows, 1):
        data.append([i, b.code, c.full_name, c.phone, b.passengers_count, ROOM.get(b.room_type, b.room_type),
                     BOOKING_STATUS.get(b.status, b.status), PAYMENT_STATUS.get(b.payment_status),
                     b.total_price, b.paid_amount, b.total_price - b.paid_amount, b.currency.value,
                     b.payment_due_date, agent or "ofis"])
    wb = Workbook()
    title = f"{package.name}, {group.departure_date:%d.%m.%Y} – {group.return_date:%d.%m.%Y}"
    _sheet(wb.active, "Guruh", f"Guruh ro'yxati: {title}",
           ["№", "Bron", "Mijoz", "Telefon", "Kishi", "Xona", "Holat", "To'lov", "Jami", "To'langan",
            "Qoldiq", "Valyuta", "To'lov muddati", "Agent"],
           data, {9: MONEY, 10: MONEY, 11: MONEY, 13: DATE},
           [5, 14, 26, 16, 7, 12, 16, 11, 12, 12, 12, 8, 13, 18])
    if data:
        total_row = ["", "Jami", "", "", sum(r[4] for r in data)]
        wb.active.append(total_row)
        wb.active.cell(wb.active.max_row, 2).font = Font(bold=True)
    _log(session, request, user, "group", {"group_id": group_id})
    await session.commit()
    return _xlsx(wb, f"guruh_{_slug(package.name)}_{group.departure_date}.xlsx")


async def _group_passengers(session, group_id: int):
    return (await session.execute(
        select(Passenger, Booking, Client)
        .join(Booking, Booking.id == Passenger.booking_id)
        .join(Client, Client.id == Booking.client_id)
        .where(Booking.group_id == group_id, Booking.status != BookingStatus.cancelled)
        .order_by(Booking.id, Passenger.id)
    )).all()


@router.get("/visa.xlsx")
async def visa_list(group_id: int, request: Request, session: SessionDep, user: GroupReader):
    """Viza ro'yxati: pasportdagidek ma'lumotlar. Shaxsiy ma'lumot — yuklab olish audit logga yoziladi."""
    group, package = await _group(session, group_id)
    data = []
    for i, (p, b, c) in enumerate(await _group_passengers(session, group_id), 1):
        ok = passport_valid(p.passport_expiry, group.departure_date)
        data.append([i, p.full_name, GENDER.get(p.gender, "") if p.gender else "", p.birth_date,
                     p.passport_number, p.passport_expiry,
                     "" if ok is None else ("ha" if ok else "YO'Q"),
                     VISA.get(p.visa_status, p.visa_status), p.visa_number, b.code, c.phone])
    wb = Workbook()
    _sheet(wb.active, "Viza ro'yxati",
           f"Viza ro'yxati: {package.name}, ketish {group.departure_date:%d.%m.%Y}",
           ["№", "Ism familiya (pasport)", "Jinsi", "Tug'ilgan sana", "Pasport raqami",
            "Amal qilish muddati", "Muddat yetarli", "Viza", "Viza raqami", "Bron", "Telefon"],
           data, {4: DATE, 6: DATE}, [5, 30, 7, 14, 15, 15, 10, 15, 14, 14, 16])
    _log(session, request, user, "visa", {"group_id": group_id, "rows": len(data)})
    await session.commit()
    return _xlsx(wb, f"viza-royxati_{_slug(package.name)}_{group.departure_date}.xlsx")


@router.get("/rooming.xlsx")
async def rooming_list(group_id: int, request: Request, session: SessionDep, user: GroupReader):
    """Rooming list: mehmonxona uchun xona turi va oila (bron) bo'yicha."""
    group, package = await _group(session, group_id)
    by_booking: dict[int, list] = defaultdict(list)
    bookings: dict[int, tuple[Booking, Client]] = {}
    for p, b, c in await _group_passengers(session, group_id):
        by_booking[b.id].append(p)
        bookings[b.id] = (b, c)
    # Yo'lovchisi hali kiritilmagan bronlar ham ko'rinsin — joy band
    for b, c in (await session.execute(
        select(Booking, Client).join(Client, Client.id == Booking.client_id)
        .where(Booking.group_id == group_id, Booking.status != BookingStatus.cancelled)
    )).all():
        bookings.setdefault(b.id, (b, c))
    order = {"quad": 0, "triple": 1, "double": 2}
    data = []
    for bid in sorted(bookings, key=lambda k: (order.get(bookings[k][0].room_type, 9), k)):
        b, c = bookings[bid]
        people = by_booking.get(bid, [])
        for n in range(b.passengers_count):
            p = people[n] if n < len(people) else None
            data.append([ROOM.get(b.room_type, b.room_type), b.code, c.full_name,
                         p.full_name if p else "(kiritilmagan)",
                         GENDER.get(p.gender, "") if p and p.gender else "", p.room_no if p else ""])
    wb = Workbook()
    _sheet(wb.active, "Rooming list",
           f"Rooming list: {package.name}, {group.departure_date:%d.%m.%Y} – {group.return_date:%d.%m.%Y}",
           ["Xona turi", "Bron (oila)", "Mijoz", "Yo'lovchi", "Jinsi", "Xona №"],
           data, None, [12, 14, 26, 30, 7, 9])
    _log(session, request, user, "rooming", {"group_id": group_id})
    await session.commit()
    return _xlsx(wb, f"rooming-list_{_slug(package.name)}_{group.departure_date}.xlsx")


# ---------- Moliyaviy hisobotlar ----------
@router.get("/payments.xlsx")
async def payments_report(date_from: date, date_to: date, request: Request, session: SessionDep,
                          user: CashReader):
    """Tasdiqlangan kirim va qaytarishlar (tasdiqlangan sana bo'yicha)."""
    start, end = _range(date_from, date_to)
    Receiver, Confirmer = aliased(User), aliased(User)
    rows = await session.execute(
        select(Payment, Booking.code, Booking.currency, Client.full_name, Receiver.full_name,
               Confirmer.full_name)
        .join(Booking, Booking.id == Payment.booking_id)
        .join(Client, Client.id == Booking.client_id)
        .outerjoin(Receiver, Receiver.id == Payment.received_by)
        .outerjoin(Confirmer, Confirmer.id == Payment.confirmed_by)
        .where(Payment.status == PaymentStatus.confirmed,
               Payment.confirmed_at >= start, Payment.confirmed_at < end)
        .order_by(Payment.confirmed_at)
    )
    data, totals = [], defaultdict(Decimal)
    for p, code, bcur, client, receiver, confirmer in rows:
        refund = p.kind == PaymentKind.refund
        sign = -1 if refund else 1
        totals[p.currency.value] += sign * p.amount
        data.append([_local(p.confirmed_at), code, client, "Qaytarish" if refund else "Kirim",
                     sign * p.amount, p.currency.value, p.usd_rate, sign * p.booking_amount, bcur.value,
                     METHOD.get(p.method, p.method), receiver, confirmer, p.comment])
    wb = Workbook()
    ws = wb.active
    _sheet(ws, "To'lovlar", f"To'lovlar: {date_from:%d.%m.%Y} – {date_to:%d.%m.%Y}",
           ["Sana", "Bron", "Mijoz", "Turi", "Summa", "Valyuta", "Kurs", "Bron valyutasida",
            "Bron valyutasi", "Usul", "Kiritdi", "Tasdiqladi", "Izoh"],
           data, {1: DATETIME, 5: MONEY, 7: MONEY, 8: MONEY}, [17, 14, 24, 11, 13, 8, 10, 14, 8, 10, 18, 18, 30])
    ws.append([])
    for cur, total in sorted(totals.items()):
        ws.append(["", "", "", f"Jami ({cur})", total, cur])
        ws.cell(ws.max_row, 4).font = Font(bold=True)
        ws.cell(ws.max_row, 5).number_format = MONEY
        ws.cell(ws.max_row, 5).font = Font(bold=True)
    _log(session, request, user, "payments", {"from": date_from, "to": date_to})
    await session.commit()
    return _xlsx(wb, f"tolovlar_{date_from}_{date_to}.xlsx")


@router.get("/commissions.xlsx")
async def commissions_report(date_from: date, date_to: date, request: Request, session: SessionDep,
                             user: Director):
    """Agentlar komissiyasi (hisoblangan sana bo'yicha) va agentlar kesimida jami."""
    start, end = _range(date_from, date_to)
    rows = await session.execute(
        select(Commission, AgentUser.full_name, Booking.code, Booking.currency, Client.full_name,
               Package.name, Group.departure_date)
        .join(Agent, Agent.id == Commission.agent_id)
        .join(AgentUser, AgentUser.id == Agent.user_id)
        .join(Booking, Booking.id == Commission.booking_id)
        .join(Client, Client.id == Booking.client_id)
        .join(Group, Group.id == Booking.group_id)
        .join(Package, Package.id == Group.package_id)
        .where(Commission.created_at >= start, Commission.created_at < end)
        .order_by(AgentUser.full_name, Commission.id)
    )
    data = []
    summary: dict[tuple[str, str], dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    for c, agent, code, cur, client, pkg, dep in rows:
        data.append([agent, code, client, f"{pkg}, {dep:%d.%m.%Y}", c.amount, cur.value,
                     COMMISSION.get(c.status, c.status), _local(c.created_at), _local(c.approved_at),
                     _local(c.paid_at)])
        if c.status != "cancelled":
            summary[(agent, cur.value)][c.status.value] += c.amount
    wb = Workbook()
    _sheet(wb.active, "Komissiyalar", f"Agentlar komissiyasi: {date_from:%d.%m.%Y} – {date_to:%d.%m.%Y}",
           ["Agent", "Bron", "Mijoz", "Guruh", "Summa", "Valyuta", "Holat", "Hisoblangan",
            "Tasdiqlangan", "To'langan"],
           data, {5: MONEY, 8: DATETIME, 9: DATETIME, 10: DATETIME}, [20, 14, 24, 28, 12, 8, 13, 17, 17, 17])
    ws2 = wb.create_sheet()
    sum_rows = [[agent, cur, s.get("calculated", Decimal(0)), s.get("approved", Decimal(0)),
                 s.get("paid", Decimal(0))] for (agent, cur), s in sorted(summary.items())]
    _sheet(ws2, "Agentlar bo'yicha", "Agentlar bo'yicha jami (bekor qilinganlarsiz)",
           ["Agent", "Valyuta", "Hisoblangan", "Tasdiqlangan (to'lash kerak)", "To'langan"],
           sum_rows, {3: MONEY, 4: MONEY, 5: MONEY}, [22, 8, 14, 22, 14])
    _log(session, request, user, "commissions", {"from": date_from, "to": date_to})
    await session.commit()
    return _xlsx(wb, f"komissiyalar_{date_from}_{date_to}.xlsx")
