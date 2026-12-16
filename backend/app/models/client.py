from datetime import datetime

from sqlalchemy import BigInteger, Boolean, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, CreatedAt
from app.models.enums import ClientSource
from app.models.types import Phone, pg_enum


class Client(Base):
    """Mijozlar. Mini App orqali kelganlar ham, agent/ofis kiritganlar ham."""

    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    full_name: Mapped[str] = mapped_column(String(200))
    # +998XXXXXXXXX. Mijozni bog'lash kaliti (rejadagi 8.6). Unique emas:
    # eski ma'lumotlarda takrorlar bo'lishi mumkin, bog'lashda tekshiriladi.
    phone: Mapped[str | None] = mapped_column(Phone, index=True)
    agent_id: Mapped[int | None] = mapped_column(ForeignKey("agents.id"), index=True)
    source: Mapped[ClientSource] = mapped_column(pg_enum(ClientSource, "client_source"))
    consent_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    consent_version: Mapped[str | None] = mapped_column(String(20))
    # Botni bloklagan bo'lsa rassilka yuborilmaydi
    bot_blocked: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[CreatedAt]
