from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text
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
