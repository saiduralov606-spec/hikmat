from datetime import datetime

from sqlalchemy import BigInteger, Boolean, Integer, String, Text
from sqlalchemy.dialects.postgresql import TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, CreatedAt
from app.models.enums import UserRole
from app.models.types import Phone, pg_enum


class User(Base):
    """Panelga kiradigan xodimlar va agentlar."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str] = mapped_column(Phone, unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[UserRole] = mapped_column(pg_enum(UserRole, "user_role"))
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    # Login cheklovi (rejadagi 8.7)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))

    created_at: Mapped[CreatedAt]

    agent: Mapped["Agent | None"] = relationship(back_populates="user", uselist=False)  # noqa: F821

    @property
    def telegram_linked(self) -> bool:
        return self.telegram_id is not None
