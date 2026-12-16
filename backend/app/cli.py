"""Birinchi direktorni yaratish:

    python -m app.cli create-user --role director --phone 901234567 --name "Ism Familiya"

Parol so'raladi (ekranda ko'rinmaydi).
"""

import argparse
import getpass
import sys

from sqlalchemy import select

from app.core.phone import normalize_phone
from app.core.runtime import run
from app.core.security import hash_password
from app.db import get_sessionmaker
from app.models import User
from app.models.enums import UserRole


async def create_user(role: UserRole, phone: str, name: str, password: str) -> None:
    async with get_sessionmaker()() as session:
        phone = normalize_phone(phone)
        if (await session.execute(select(User).where(User.phone == phone))).scalar_one_or_none():
            sys.exit(f"Bu telefon bilan foydalanuvchi bor: {phone}")
        session.add(User(full_name=name, phone=phone, role=role, password_hash=hash_password(password)))
        await session.commit()
        print(f"Yaratildi: {name} ({role.value}), login: {phone}")


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    cu = sub.add_parser("create-user")
    cu.add_argument("--role", choices=[r.value for r in UserRole if r != UserRole.agent],
                    required=True)
    cu.add_argument("--phone", required=True)
    cu.add_argument("--name", required=True)
    args = parser.parse_args()

    password = getpass.getpass("Parol: ")
    if len(password) < 8:
        sys.exit("Parol kamida 8 belgi bo'lishi kerak")
    if password != getpass.getpass("Parolni takrorlang: "):
        sys.exit("Parollar mos emas")
    run(create_user(UserRole(args.role), args.phone, args.name, password))


if __name__ == "__main__":
    main()
