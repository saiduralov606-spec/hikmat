from datetime import date

from sqlalchemy import Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, CreatedAt
from app.models.enums import Gender, VisaStatus
from app.models.types import EncryptedString, pg_enum


class Passenger(Base):
    """Bron ichidagi har bir odam."""

    __tablename__ = "passengers"

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id"), index=True)
    # Pasportdagidek, lotin harflarida
    full_name: Mapped[str] = mapped_column(String(200))
    birth_date: Mapped[date | None] = mapped_column(Date)
    gender: Mapped[Gender | None] = mapped_column(pg_enum(Gender, "gender"))
    passport_number: Mapped[str | None] = mapped_column(EncryptedString)
    # Ketish sanasidan kamida 6 oy amal qilishi kerak
    passport_expiry: Mapped[date | None] = mapped_column(Date)
    visa_status: Mapped[VisaStatus] = mapped_column(
        pg_enum(VisaStatus, "visa_status"),
        default=VisaStatus.not_started,
        server_default=VisaStatus.not_started.value,
    )
    visa_number: Mapped[str | None] = mapped_column(String(50))
    room_no: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[CreatedAt]

    booking: Mapped["Booking"] = relationship(back_populates="passengers")  # noqa: F821
