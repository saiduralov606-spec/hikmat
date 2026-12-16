import os
import sys
from collections.abc import AsyncIterator
from datetime import datetime
from pathlib import Path


def _windows_dev_libpq() -> None:
    """Faqat lokal Windows: Smart App Control psycopg-binary DLL ni bloklaydi.

    Shunda psycopg toza Python rejimida pgserver bilan kelgan libpq.dll orqali ishlaydi.
    psycopg import qilinishidan oldin chaqirilishi kerak. Linux serverda hech narsa qilmaydi.
    """
    if sys.platform != "win32" or "PSYCOPG_IMPL" in os.environ:
        return
    try:
        import pgserver
    except ImportError:
        return
    bin_dir = Path(pgserver.__file__).parent / "pginstall" / "bin"
    os.environ["PATH"] = f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"
    os.environ["PSYCOPG_IMPL"] = "python"


_windows_dev_libpq()

from decimal import Decimal
from typing import Annotated

from sqlalchemy import MetaData, Numeric, func
from sqlalchemy.dialects.postgresql import TIMESTAMP
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, mapped_column

from app.config import get_settings

# Constraint nomlari bir xil bo'lishi Alembic migratsiyalari uchun muhim
NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


# Umumiy ustun turlari
Money = Annotated[Decimal, mapped_column(Numeric(14, 2))]
Rate = Annotated[Decimal, mapped_column(Numeric(14, 4))]
CreatedAt = Annotated[
    datetime, mapped_column(TIMESTAMP(timezone=True), server_default=func.now(), nullable=False)
]

_engine = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def get_engine():
    global _engine, _sessionmaker
    if _engine is None:
        _engine = create_async_engine(get_settings().database_url, pool_pre_ping=True)
        _sessionmaker = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    get_engine()
    assert _sessionmaker is not None
    return _sessionmaker


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: har bir so'rov uchun bitta sessiya."""
    async with get_sessionmaker()() as session:
        yield session
