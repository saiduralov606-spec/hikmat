"""Demo ma'lumot (boshliqqa ko'rsatish uchun). Faqat BO'SH bazada ishlaydi.

    python -m app.seed_demo

Ism va telefonlar o'ylab topilgan. Haqiqiy paket va narxlar kelgach, bu skript kerak bo'lmaydi.
Hamma ma'lumot backend servislari orqali yaratiladi — raqamlar o'zaro mos bo'ladi.
"""

import random
import sys
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from app.core.runtime import run
from app.core.security import hash_password
from app.db import get_sessionmaker
from app.models import Agent, Booking, Client, Group, Package, Passenger, Payment, User
from app.models.enums import (
    BookingStatus,
    ClientSource,
    CommissionType,
    Currency,
    Gender,
    GroupStatus,
    PaymentMethod,
    RoomType,
    UserRole,
)
from app.services import booking_service, payment_service

DEMO_PASSWORD = "demo-parol-123"
TZ = ZoneInfo("Asia/Tashkent")

FIRST = ["Karim", "Anvar", "Dilshod", "Jasur", "Sardor", "Bobur", "Rustam", "Otabek", "Aziz",
         "Ulug'bek", "Shoxrux", "Farrux", "Nodira", "Gulnora", "Dilnoza", "Malika", "Zarina",
         "Feruza", "Mohira", "Sevara", "Hilola", "Barno", "Nilufar", "Umida"]
LAST = ["Karimov", "Toshmatov", "Rahimov", "Yusupov", "Aliyev", "Qodirov", "Nazarov", "Saidov",
        "Ergashev", "Xolmatov", "Abdullayev", "Mirzayev", "Sobirov", "Jo'rayev"]


def _name(rng: random.Random) -> str:
    first = rng.choice(FIRST)
    last = rng.choice(LAST)
    if first in FIRST[12:]:  # ayol ismlari
        last += "a"
    return f"{first} {last}"


def _at(d: date, hour: int) -> datetime:
    return datetime.combine(d, time(hour, random.randint(0, 59)), TZ).astimezone(UTC)


async def seed() -> None:
    rng = random.Random(2026)
    random.seed(2026)
    today = datetime.now(TZ).date()
    month_start = today.replace(day=1)

    async with get_sessionmaker()() as s:
        if await s.scalar(select(func.count()).select_from(Agent).where(Agent.referral_code == "demo1")):
            sys.exit("Demo ma'lumot allaqachon yozilgan.")

        pw = hash_password(DEMO_PASSWORD)

        async def user(name: str, phone: str, role: UserRole) -> User:
            existing = (await s.execute(select(User).where(User.phone == phone))).scalar_one_or_none()
            if existing:
                return existing
            u = User(full_name=name, phone=phone, role=role, password_hash=pw)
            s.add(u)
            await s.flush()
            return u

        director = await user("Direktor (demo)", "+998901000001", UserRole.director)
        await user("Menejer (demo)", "+998901000002", UserRole.manager)
        cashier = await user("Kassir (demo)", "+998901000003", UserRole.cashier)

        agents: list[User] = []
        for i, (name, pct) in enumerate([("Anvar Toshmatov", 5), ("Bobur Rahimov", 4),
                                         ("Dilnoza Saidova", 5)], start=1):
            u = await user(name, f"+99890100001{i}", UserRole.agent)
            s.add(Agent(user_id=u.id, referral_code=f"demo{i}", commission_type=CommissionType.percent,
                        commission_value=Decimal(pct)))
            await s.flush()
            await s.refresh(u, ["agent"])
            agents.append(u)

        specs = [
            Package(name="Ekonom 10 kun", hotel_makkah="Makkah, Haramdan 900 m",
                    hotel_madinah="Madina, Haramdan 700 m", nights_makkah=5, nights_madinah=5,
                    includes=["Viza", "Aviachipta", "Transfer", "Nonushta"], currency=Currency.USD,
                    room_prices={"quad": "1150", "triple": "1250", "double": "1400"}),
            Package(name="Standart 14 kun", hotel_makkah="Makkah, Haramdan 400 m",
                    hotel_madinah="Madina, Haramdan 300 m", nights_makkah=7, nights_madinah=7,
                    includes=["Viza", "Aviachipta", "Transfer", "Nonushta", "Ziyorat"],
                    currency=Currency.USD,
                    room_prices={"quad": "1450", "triple": "1550", "double": "1750"}),
            Package(name="VIP 14 kun", hotel_makkah="Makkah, Haram yonida",
                    hotel_madinah="Madina, Haram yonida", nights_makkah=7, nights_madinah=7,
                    includes=["Viza", "Aviachipta", "VIP transfer", "3 mahal ovqat", "Ziyorat"],
                    currency=Currency.USD,
                    room_prices={"triple": "2300", "double": "2600"}),
        ]
        # Bazada shu nomli paket bo'lsa o'shani ishlatamiz (rasmlari va narxlari saqlanadi)
        existing_pkgs = {p.name: p for p in (await s.execute(select(Package))).scalars()}
        packages = [existing_pkgs.get(p.name) or p for p in specs]
        s.add_all([p for p in packages if p.id is None])
        await s.flush()

        def grp(pkg: Package, days: int, seats: int, nights: int) -> Group:
            dep = today + timedelta(days=days)
            return Group(package_id=pkg.id, departure_date=dep,
                         return_date=dep + timedelta(days=nights), total_seats=seats,
                         flight_info="Toshkent – Jidda, Uzbekistan Airways (demo)")

        # Kelajakdagi ochiq guruhlar bo'lsa, bronlar o'shalarga yoziladi
        groups = list((await s.execute(
            select(Group).where(Group.status == GroupStatus.open, Group.departure_date > today)
            .order_by(Group.departure_date))).scalars())
        if not groups:
            groups = [
                grp(packages[1], 12, 40, 14),
                grp(packages[0], 26, 45, 10),
                grp(packages[1], 47, 45, 14),
                grp(packages[2], 61, 20, 14),
                grp(packages[0], 82, 45, 10),
            ]
            s.add_all(groups)
        await s.commit()

        # Bronlar: ketishi yaqin guruhlar ko'proq to'lgan
        fill = [0.85, 0.6, 0.4, 0.45, 0.25, 0.11]
        plan = [(g, max(0, min(round(g.total_seats * (fill[i] if i < len(fill) else 0.1)),
                               g.total_seats) - g.reserved_seats))
                for i, g in enumerate(groups)]
        n_bookings = 0
        for group, target in plan:
            await s.refresh(group, ["package"])
            rooms = [RoomType(r) for r in group.package.room_prices]
            filled = 0
            while filled < target:
                pax = min(rng.choice([1, 2, 2, 3, 3, 4]), target - filled)
                agent = rng.choice(agents + [None, None])
                client = Client(full_name=_name(rng), phone=f"+99899{rng.randint(1000000, 9999999)}",
                                agent_id=agent.agent.id if agent else None,
                                source=ClientSource.agent if agent else rng.choice(
                                    [ClientSource.office, ClientSource.instagram, ClientSource.bot]))
                s.add(client)
                await s.flush()
                room = RoomType.quad if pax == 4 and RoomType.quad in rooms else rng.choice(rooms)
                booking = await booking_service.create_booking(
                    s, client_id=client.id, group_id=group.id, room_type=room, passengers_count=pax,
                    agent_id=client.agent_id, created_by=(agent or director).id)
                created = month_start - timedelta(days=rng.randint(0, 40)) + timedelta(
                    days=rng.randint(0, (today - month_start).days))
                created = min(created, today)
                if n_bookings % 9 == 4:  # bir nechta bron bugun tushgan
                    created = today
                booking.created_at = _at(created, rng.randint(9, 18))
                await s.commit()

                # To'lovlar: ko'pchiligi oldindan to'lov qilgan, bir qismi to'liq to'lagan
                r = rng.random()
                if r < 0.12:
                    pass  # hali to'lamagan (YANGI, band qilingan)
                else:
                    share = Decimal("1") if r > 0.55 else Decimal(rng.choice(["0.35", "0.5", "0.7"]))
                    total = (booking.total_price * share).quantize(Decimal("1"))
                    parts = [total] if share < 1 or rng.random() < 0.5 else [
                        (total * Decimal("0.4")).quantize(Decimal("1")),
                        total - (total * Decimal("0.4")).quantize(Decimal("1"))]
                    for i, amount in enumerate(parts):
                        in_uzs = rng.random() < 0.25
                        p = await payment_service.add_payment(
                            s, booking_id=booking.id, actor=cashier,
                            amount=amount * 12800 if in_uzs else amount,
                            currency=Currency.UZS if in_uzs else Currency.USD,
                            usd_rate=Decimal(12800) if in_uzs else None,
                            method=rng.choice(list(PaymentMethod)[:3]))
                        paid_day = min(created + timedelta(days=i * rng.randint(3, 15) + rng.randint(0, 3)), today)
                        p.confirmed_at = _at(paid_day, rng.randint(9, 18))
                        p.created_at = p.confirmed_at
                    await s.commit()
                n_bookings += 1
                filled += pax

        # Muddati o'tgan qarzdorlar: bir nechta tasdiqlangan bronning to'lov muddatini o'tkazib yuboramiz
        partial = (await s.execute(
            select(Booking).where(Booking.status == BookingStatus.confirmed,
                                  Booking.paid_amount < Booking.total_price).limit(4))).scalars().all()
        for b in partial:
            b.payment_due_date = today - timedelta(days=rng.randint(1, 10))

        # Agent kiritgan, kassir tasdiqlashini kutayotgan to'lovlar
        waiting = (await s.execute(
            select(Booking).where(Booking.status == BookingStatus.new, Booking.agent_id.is_not(None))
            .limit(2))).scalars().all()
        await s.commit()
        for b in waiting:
            agent_user = next(a for a in agents if a.agent.id == b.agent_id)
            await payment_service.add_payment(
                s, booking_id=b.id, actor=agent_user, amount=Decimal(500), currency=Currency.USD,
                method=PaymentMethod.cash, comment="Mijozdan naqd oldim (demo)")
        await s.commit()

        # Eng yaqin guruh: tasdiqlangan bronlarning yo'lovchilari kiritilgan, hujjat yig'ilmoqda.
        # Pasport raqamlari ataylab soxta ("DEMO..."), bittasining muddati yetmaydi — ogohlantirish ko'rinsin.
        near = (await s.execute(
            select(Booking, Client).join(Client, Client.id == Booking.client_id)
            .where(Booking.group_id == groups[0].id, Booking.status == BookingStatus.confirmed)
            .order_by(Booking.id))).all()
        n_pax = 0
        for bi, (b, c) in enumerate(near):
            for k in range(b.passengers_count):
                name = c.full_name if k == 0 else _name(rng)
                first, last = name.split(" ", 1)
                female = first in FIRST[12:]
                expiry = groups[0].departure_date + timedelta(days=rng.randint(400, 2500))
                if bi == 1 and k == 0:
                    expiry = groups[0].departure_date + timedelta(days=90)  # 6 oydan kam
                n_pax += 1
                s.add(Passenger(
                    booking_id=b.id, full_name=f"{last} {first}".replace("'", "").upper(),
                    birth_date=date(rng.randint(1950, 2005), rng.randint(1, 12), rng.randint(1, 28)),
                    gender=Gender.female if female else Gender.male,
                    passport_number=f"DEMO{n_pax:05d}", passport_expiry=expiry))
            b.status = BookingStatus.documents
        await s.commit()

        n_pay = await s.scalar(select(func.count()).select_from(Payment))
        print(f"Demo tayyor: {len(packages)} paket, {len(groups)} guruh, {n_bookings} bron, {n_pay} to'lov.")
        print(f"Loginlar (parol: {DEMO_PASSWORD}):")
        print("  direktor +998901000001 | menejer +998901000002 | kassir +998901000003")
        print("  agentlar +998901000011, +998901000012, +998901000013")


if __name__ == "__main__":
    run(seed())
