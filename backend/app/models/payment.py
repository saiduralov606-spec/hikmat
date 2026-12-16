from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, CreatedAt
from app.models.enums import Currency, PaymentKind, PaymentMethod, PaymentStatus
from app.models.types import pg_enum


class Payment(Base):
    """Kirim yoki qaytarish. Hech qachon o'chirilmaydi, summasi o'zgartirilmaydi."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        CheckConstraint("booking_amount > 0", name="booking_amount_positive"),
        CheckConstraint("usd_rate IS NULL OR usd_rate > 0", name="usd_rate_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id"), index=True)
    kind: Mapped[PaymentKind] = mapped_column(
        pg_enum(PaymentKind, "payment_kind"), default=PaymentKind.payment
    )
    refund_of: Mapped[int | None] = mapped_column(ForeignKey("payments.id"))
    # Har doim musbat; yo'nalishni kind bildiradi
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    currency: Mapped[Currency] = mapped_column(pg_enum(Currency, "currency"))
    # Kassir kiritgan kurs: 1 USD = N so'm. To'lov va bron valyutasi bir xil bo'lsa null.
    usd_rate: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    # Bron valyutasidagi summa — kiritishda BIR MARTA hisoblanadi va o'zgarmaydi.
    # Barcha hisob-kitob (to'langan, qarz, tushum) shu ustundan olinadi, shuning uchun
    # yaxlitlash farqi bron kartasi va dashboard orasida chiqmaydi.
    booking_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    method: Mapped[PaymentMethod] = mapped_column(pg_enum(PaymentMethod, "payment_method"))
    status: Mapped[PaymentStatus] = mapped_column(
        pg_enum(PaymentStatus, "payment_status"), index=True
    )
    receipt_file: Mapped[str | None] = mapped_column(Text)
    external_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    received_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    confirmed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    confirmed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    reject_reason: Mapped[str | None] = mapped_column(Text)
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[CreatedAt]

    booking: Mapped["Booking"] = relationship(back_populates="payments")  # noqa: F821
