"""Foydalanuvchiga ko'rinadigan sana va pul formati (DESIGN.md 8: "$1 450", "15-yanvar")."""

from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Tashkent")
MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr",
          "noyabr", "dekabr"]


def today() -> date:
    """Bugungi sana Toshkent vaqti bilan. Server UTC da: date.today() 00:00–05:00 da kechagi kunni beradi."""
    return datetime.now(TZ).date()


def day(d: date) -> str:
    s = f"{d.day}-{MONTHS[d.month - 1]}"
    return s if d.year == datetime.now(TZ).year else f"{s}, {d.year}"


def date_time(dt: datetime) -> str:
    """UTC vaqt -> Toshkent vaqti: "18-dekabr, 09:30"."""
    local = dt.astimezone(TZ)
    return f"{day(local.date())}, {local:%H:%M}"


def money(amount: Decimal | int | str, currency: str) -> str:
    v = Decimal(str(amount))
    whole = v == v.to_integral_value()
    s = f"{abs(v):,.0f}" if whole else f"{abs(v):,.2f}"
    s = s.replace(",", " ").replace(".", ",")
    sign = "−" if v < 0 else ""
    return f"{sign}${s}" if currency == "USD" else f"{sign}{s} so'm"
