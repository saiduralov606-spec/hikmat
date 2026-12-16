from datetime import datetime

from sqlalchemy import (
    BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, CreatedAt
from app.models.enums import StoryMedia
from app.models.types import pg_enum


class Story(Base):
    """Mini App logotipidagi istoriya (rasm yoki video). Paneldan qo'yiladi."""

    __tablename__ = "stories"
    __table_args__ = (Index("ix_stories_active", "is_active", "expires_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    media_type: Mapped[StoryMedia] = mapped_column(pg_enum(StoryMedia, "story_media"))
    # Tasodifiy nom: <STORAGE_DIR>/stories/<32 hex>.<jpg|mp4|webm>
    file: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    caption: Mapped[str | None] = mapped_column(Text)
    # Bo'lsa — istoriya ostida "Paketni ko'rish" tugmasi chiqadi
    package_id: Mapped[int | None] = mapped_column(ForeignKey("packages.id", ondelete="SET NULL"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    # Bo'sh — muddatsiz (o'chirilguncha turadi)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[CreatedAt]


class StoryLike(Base):
    """Mijozning istoriyaga bosgan like'i. Bir kishi bir istoriyaga bitta like."""

    __tablename__ = "story_likes"
    __table_args__ = (UniqueConstraint("story_id", "telegram_id", name="uq_story_likes_story_user"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), index=True)
    # Telegram initData'dan (backendda imzosi tekshirilgan). Mijoz ro'yxatdan o'tmagan bo'lishi ham mumkin.
    telegram_id: Mapped[int] = mapped_column(BigInteger)
    author_name: Mapped[str] = mapped_column(String(128), default="")
    username: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[CreatedAt]


class StoryComment(Base):
    """Istoriyaga yozilgan izoh. Faqat panelda ko'rinadi (boshqa mijozlarga emas)."""

    __tablename__ = "story_comments"
    __table_args__ = (Index("ix_story_comments_telegram_created", "telegram_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), index=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger)
    author_name: Mapped[str] = mapped_column(String(128), default="")
    username: Mapped[str | None] = mapped_column(String(64))
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[CreatedAt]
