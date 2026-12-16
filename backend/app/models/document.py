from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, CreatedAt
from app.models.enums import DocumentStatus, DocumentType
from app.models.types import pg_enum


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    passenger_id: Mapped[int] = mapped_column(ForeignKey("passengers.id"), index=True)
    type: Mapped[DocumentType] = mapped_column(pg_enum(DocumentType, "document_type"))
    # Storage ichidagi yo'l. Ochiq havola emas: faqat qisqa muddatli imzolangan URL beriladi.
    file_key: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    status: Mapped[DocumentStatus] = mapped_column(
        pg_enum(DocumentStatus, "document_status"), default=DocumentStatus.pending, index=True
    )
    reject_reason: Mapped[str | None] = mapped_column(Text)
    uploaded_by_client: Mapped[bool] = mapped_column(Boolean, default=False)
    # Xodim yuklagan bo'lsa kim; mijoz yuklagan bo'lsa null
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    created_at: Mapped[CreatedAt]
