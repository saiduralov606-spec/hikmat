from datetime import datetime

from sqlalchemy import BigInteger, String, func
from sqlalchemy.dialects.postgresql import TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class BotUser(Base):
    """Botga yozgan yoki Mini App'ni ochgan har bir Telegram akkaunt.

    Mijoz kartasi (clients) faqat telefon yuborilgandan keyin yaratiladi, bu jadval esa
    /start bosgan, lekin hali ro'yxatdan o'tmaganlarni ham sanaydi (dashboarddagi "Foydalanuvchilar").
    """

    __tablename__ = "bot_users"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    first_name: Mapped[str] = mapped_column(String(128), default="", server_default="")
    username: Mapped[str | None] = mapped_column(String(64))
    first_seen_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    # Mini App birinchi va oxirgi marta ochilgan vaqt (bo'sh — hali ochmagan)
    miniapp_first_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    miniapp_last_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
