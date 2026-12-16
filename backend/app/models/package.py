from decimal import Decimal

from sqlalchemy import Boolean, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, CreatedAt
from app.models.enums import Currency
from app.models.types import pg_enum


class Package(Base):
    """Umra paketi, masalan "Standart 14 kun"."""

    __tablename__ = "packages"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    hotel_makkah: Mapped[str | None] = mapped_column(String(200))
    hotel_madinah: Mapped[str | None] = mapped_column(String(200))
    nights_makkah: Mapped[int] = mapped_column(Integer, default=0)
    nights_madinah: Mapped[int] = mapped_column(Integer, default=0)
    # ["Viza", "Aviachipta", "Transfer", "Nonushta"]
    includes: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")
    # Bir kishi uchun narx, xona turiga qarab: {"quad": 1450, "triple": 1550, "double": 1750}
    # Guruhda alohida narx berilmasa shu ishlatiladi.
    room_prices: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    currency: Mapped[Currency] = mapped_column(pg_enum(Currency, "currency"))
    photos: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_at: Mapped[CreatedAt]

    groups: Mapped[list["Group"]] = relationship(back_populates="package")  # noqa: F821

    def min_price(self) -> Decimal | None:
        values = [Decimal(str(v)) for v in (self.room_prices or {}).values()]
        return min(values) if values else None
