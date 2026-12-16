from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, CreatedAt
from app.models.enums import GroupStatus
from app.models.types import pg_enum


class Group(Base):
    """Paketning aniq ketish sanasi."""

    __tablename__ = "groups"
    __table_args__ = (
        CheckConstraint("reserved_seats >= 0", name="reserved_non_negative"),
        CheckConstraint("reserved_seats <= total_seats", name="reserved_le_total"),
        CheckConstraint("return_date >= departure_date", name="dates_order"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    package_id: Mapped[int] = mapped_column(ForeignKey("packages.id"), index=True)
    departure_date: Mapped[date] = mapped_column(Date, index=True)
    return_date: Mapped[date] = mapped_column(Date)
    flight_info: Mapped[str | None] = mapped_column(Text)
    total_seats: Mapped[int] = mapped_column(Integer)
    reserved_seats: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Bo'sh bo'lsa paketning room_prices ishlatiladi
    room_prices: Mapped[dict | None] = mapped_column(JSONB)
    status: Mapped[GroupStatus] = mapped_column(
        pg_enum(GroupStatus, "group_status"), default=GroupStatus.open
    )
    created_at: Mapped[CreatedAt]

    package: Mapped["Package"] = relationship(back_populates="groups")  # noqa: F821

    @property
    def free_seats(self) -> int:
        return self.total_seats - self.reserved_seats

    def effective_room_prices(self) -> dict:
        return self.room_prices or self.package.room_prices or {}

    # API uchun (package oldindan yuklangan bo'lishi kerak: selectinload(Group.package))
    @property
    def package_name(self) -> str:
        return self.package.name

    @property
    def prices(self) -> dict:
        return self.effective_room_prices()

    @property
    def currency(self) -> str:
        return self.package.currency.value
