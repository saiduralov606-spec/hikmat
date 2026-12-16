from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, CreatedAt
from app.models.enums import BroadcastStatus, NotificationStatus
from app.models.types import pg_enum


class Notification(Base):
    """Bot orqali yuboriladigan har bir xabar (navbat va tarix): mijozga yoki xodimga.

    Xabar voqea (bron, to'lov, hujjat) bilan bitta tranzaksiyada `queued` bo'lib yoziladi,
    worker uni Telegram'ga yuboradi. Bir xil eslatma ikki marta ketmasligi uchun ham kerak.
    Qabul qiluvchi aniq bitta: `client_id` (mijoz) yoki `user_id` (xodim, agent).
    """

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint("num_nonnulls(client_id, user_id) = 1", name="one_recipient"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int | None] = mapped_column(ForeignKey("clients.id"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    booking_id: Mapped[int | None] = mapped_column(ForeignKey("bookings.id"), index=True)
    # payment_reminder, doc_missing, departure_7d, departure_1d, ...
    type: Mapped[str] = mapped_column(String(50), index=True)
    text: Mapped[str] = mapped_column(Text)
    status: Mapped[NotificationStatus] = mapped_column(
        pg_enum(NotificationStatus, "notification_status"), index=True
    )
    # Xabar ostidagi tugma: {"open": "/trip?b=12"} — Mini App'ni shu sahifada ochadi (mijoz);
    # {"panel": "/bookings/12"} — panelni ochadi (xodim). Kunlik xabarlarda {"date": "2026-12-16"}.
    payload: Mapped[dict | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[CreatedAt]
    sent_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))


class Broadcast(Base):
    """Rassilka navbati."""

    __tablename__ = "broadcasts"

    id: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(Text)
    # {"all": true} yoki {"group_id": 3} yoki {"booking_status": "confirmed"}
    target: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[BroadcastStatus] = mapped_column(
        pg_enum(BroadcastStatus, "broadcast_status"), default=BroadcastStatus.queued
    )
    total: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    sent: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    failed: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[CreatedAt]
    finished_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
