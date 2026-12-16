"""Faqat lokal ishlab chiqish uchun: Docker'siz PostgreSQL (pgserver paketi).

    python dev_db.py          # bazani ishga tushiradi va backend/.env yaratadi (yo'q bo'lsa)
    python dev_db.py stop     # bazani to'xtatadi

Serverda bu kerak emas — u yerda docker-compose dagi postgres ishlaydi.
"""

import secrets
import sys
from pathlib import Path

from cryptography.fernet import Fernet

from dev_pg import BASE, get_server

HERE = Path(__file__).parent
ENV = HERE / ".env"
DB_NAME = "hikmat"
# Yuklangan hujjatlar ham OneDrive'dan tashqarida: pasport skanlari bulutga sinxronlanmasin
STORAGE = BASE / "uploads"


def main() -> None:
    srv = get_server("pgdata")  # OneDrive'dan tashqarida, jarayon tugasa ham ishlab turadi
    if len(sys.argv) > 1 and sys.argv[1] == "stop":
        srv.cleanup()
        print("To'xtatildi")
        return

    exists = srv.psql(f"SELECT 1 FROM pg_database WHERE datname = '{DB_NAME}';")
    if "1 row" not in exists:
        srv.psql(f"CREATE DATABASE {DB_NAME};")

    uri = srv.get_uri(DB_NAME).replace("postgresql://", "postgresql+psycopg://", 1)
    print("DATABASE_URL =", uri)

    if ENV.exists():
        # Port qayta ishga tushganda o'zgarishi mumkin — faqat DATABASE_URL yangilanadi
        lines = ENV.read_text(encoding="utf-8").splitlines()
        lines = [f"DATABASE_URL={uri}" if ln.startswith("DATABASE_URL=") else ln for ln in lines]
        if not any(ln.startswith("STORAGE_DIR=") for ln in lines):
            lines.append(f"STORAGE_DIR={STORAGE}")
        ENV.write_text("\n".join(lines) + "\n", encoding="utf-8")
    else:
        ENV.write_text(
            "\n".join(
                [
                    f"DATABASE_URL={uri}",
                    f"JWT_SECRET={secrets.token_urlsafe(48)}",
                    f"PASSPORT_ENC_KEY={Fernet.generate_key().decode()}",
                    f"INTERNAL_API_KEY={secrets.token_urlsafe(32)}",
                    "BOT_TOKEN=",
                    f"STORAGE_DIR={STORAGE}",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        print(f"{ENV} yaratildi")


if __name__ == "__main__":
    main()
