from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, CreatedAt
from app.models.enums import BookingPaymentStatus, BookingStatus, Currency, RoomType
from app.models.types import pg_enum


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (CheckConstraint("passengers_count > 0", name="passengers_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # HT-2027-0001. Bron yaratilgach id asosida qo'yiladi.
    code: Mapped[str | None] = mapped_column(String(20), unique=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"), index=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), index=True)
    agent_id: Mapped[int | None] = mapped_column(ForeignKey("agents.id"), index=True)
    passengers_count: Mapped[int] = mapped_column(Integer)
    room_type: Mapped[RoomType] = mapped_column(pg_enum(RoomType, "room_type"))
    # Bron vaqtidagi narx, keyin o'zgarmaydi
    total_price: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    currency: Mapped[Currency] = mapped_column(pg_enum(Currency, "currency"))
    status: Mapped[BookingStatus] = mapped_column(
        pg_enum(BookingStatus, "booking_status"), default=BookingStatus.new, index=True
    )
    payment_status: Mapped[BookingPaymentStatus] = mapped_column(
        pg_enum(BookingPaymentStatus, "booking_payment_status"),
        default=BookingPaymentStatus.unpaid,
    )
    # Tasdiqlangan to'lovlar yig'indisi (bron valyutasida). payment_service hisoblaydi.
    paid_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), server_default="0"
    )
    # Oldindan to'lov muddati. Oldindan to'lov tasdiqlangach null.
    hold_until: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), index=True)
    # To'liq to'lov muddati
    payment_due_date: Mapped[date] = mapped_column(Date)
    cancel_reason: Mapped[str | None] = mapped_column(Text)
    # Mijoz yoki xodim izohi (masalan: nogironlar aravachasi kerak)
    notes: Mapped[str | None] = mapped_column(Text)
    # Mijozning o'zi Mini App'da yaratgan bo'lsa null
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[CreatedAt]

    client: Mapped["Client"] = relationship()  # noqa: F821
    group: Mapped["Group"] = relationship()  # noqa: F821
    passengers: Mapped[list["Passenger"]] = relationship(  # noqa: F821
        back_populates="booking", cascade="all, delete-orphan"
    )
    payments: Mapped[list["Payment"]] = relationship(back_populates="booking")  # noqa: F821

    @property
    def balance(self) -> Decimal:
        return self.total_price - self.paid_amount
