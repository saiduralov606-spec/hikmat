"""Testlar haqiqiy PostgreSQL'da ishlaydi (pgserver: alohida vaqtinchalik baza).

SQLite emas, chunki SELECT ... FOR UPDATE, enum va jsonb ni aynan PostgreSQL'da tekshirish kerak.
"""

import asyncio
import os
import sys
import tempfile
from pathlib import Path

import pgserver
from cryptography.fernet import Fernet

# --- Muhit: app import qilinishidan OLDIN sozlanadi ---
_PG_BIN = Path(pgserver.__file__).parent / "pginstall" / "bin"
os.environ["PATH"] = f"{_PG_BIN}{os.pathsep}{os.environ['PATH']}"  # libpq.dll (Windows)
os.environ.setdefault("PSYCOPG_IMPL", "python")

# Doimiy test klasteri (OneDrive'dan tashqarida): har safar initdb qilinmaydi.
# Server testlardan keyin ham ishlab turadi; har yugurishda faqat test bazasi qayta yaratiladi.
sys.path.insert(0, str(Path(__file__).parent.parent))
from dev_pg import get_server  # noqa: E402

_SERVER = get_server("pgdata-test")
_SERVER.psql("DROP DATABASE IF EXISTS hikmat_test WITH (FORCE);")
_SERVER.psql("CREATE DATABASE hikmat_test;")

TEST_BOT_TOKEN = "123456:TEST-BOT-TOKEN"
TEST_INTERNAL_KEY = "internal-test-key"
os.environ.update(
    DATABASE_URL=_SERVER.get_uri("hikmat_test").replace("postgresql://", "postgresql+psycopg://", 1),
    JWT_SECRET="test-secret-" + "x" * 40,
    PASSPORT_ENC_KEY=Fernet.generate_key().decode(),
    BOT_TOKEN=TEST_BOT_TOKEN,
    INTERNAL_API_KEY=TEST_INTERNAL_KEY,
    # Yuklangan hujjatlar vaqtinchalik papkaga tushadi
    STORAGE_DIR=tempfile.mkdtemp(prefix="hikmat-uploads-"),
)

if sys.platform == "win32":
    # psycopg async ProactorEventLoop bilan ishlamaydi
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402

import app.db as app_db  # noqa: E402
from app.db import Base  # noqa: E402
from app.main import app  # noqa: E402

BACKEND = Path(__file__).parent.parent


def pytest_sessionstart(session):
    # Sxema migratsiya orqali yaratiladi — shu bilan migratsiyaning o'zi ham tekshiriladi
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.attributes["database_url"] = os.environ["DATABASE_URL"]
    command.upgrade(cfg, "head")

    # Pool: Windows'da har yangi ulanish ~1.5 s (postgres.exe jarayoni + antivirus tekshiruvi).
    # Barcha testlar bitta event loop'da ishlaydi, shuning uchun ulanishlarni qayta ishlatish xavfsiz.
    engine = create_async_engine(os.environ["DATABASE_URL"], pool_size=5, max_overflow=5)
    app_db._engine = engine
    app_db._sessionmaker = async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture(autouse=True)
async def _clean_db():
    yield
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    async with app_db.get_engine().begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
async def session():
    async with app_db.get_sessionmaker()() as s:
        yield s


@pytest.fixture
async def http():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
