from decimal import Decimal

from sqlalchemy import Boolean, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.enums import CommissionType
from app.models.types import pg_enum


class Agent(Base):
    __tablename__ = "agents"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    # t.me/HikmatBot?start=ag_<referral_code>
    referral_code: Mapped[str] = mapped_column(String(32), unique=True)
    commission_type: Mapped[CommissionType] = mapped_column(
        pg_enum(CommissionType, "commission_type")
    )
    # Masalan 5 (%) yoki 100 ($ har bir yo'lovchi uchun)
    commission_value: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    user: Mapped["User"] = relationship(back_populates="agent")  # noqa: F821
