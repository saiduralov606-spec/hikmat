"""Mijozning "Mening safarim" ko'rinishi (Mini App): bron, safar, to'lovlar va hujjatlar holati.

Mijozga faqat o'z bronlari, faqat tasdiqlangan to'lovlar va hujjatlarning holati beriladi:
pasport raqami, fayl manzili va xodimlar izohlari bu yerdan chiqmaydi.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Booking, Group, Package, Payment
from app.models.enums import PaymentStatus
from app.schemas.common import (
    BookingOut,
    ClientBookingListItem,
    ClientBookingOut,
    ClientDocumentOut,
    ClientPassengerOut,
    ClientPaymentOut,
)
from app.services import document_service as ds


async def client_bookings(session: AsyncSession, client_id: int) -> list[ClientBookingListItem]:
    rows = await session.execute(
        select(Booking, Group, Package)
        .join(Group, Group.id == Booking.group_id)
        .join(Package, Package.id == Group.package_id)
        .where(Booking.client_id == client_id)
        .order_by(Booking.id.desc())
    )
    return [
        ClientBookingListItem(
            **BookingOut.model_validate(b).model_dump(),
            package_name=p.name,
            departure_date=g.departure_date,
            return_date=g.return_date,
        )
        for b, g, p in rows.all()
    ]


async def client_booking(session: AsyncSession, client_id: int, booking_id: int) -> ClientBookingOut | None:
    row = (
        await session.execute(
            select(Booking, Group, Package)
            .join(Group, Group.id == Booking.group_id)
            .join(Package, Package.id == Group.package_id)
            .where(Booking.id == booking_id, Booking.client_id == client_id)
        )
    ).first()
    if row is None:
        return None
    booking, group, package = row

    payments = (
        await session.execute(
            select(Payment)
            .where(Payment.booking_id == booking.id, Payment.status == PaymentStatus.confirmed)
            .order_by(Payment.id)
        )
    ).scalars()
    passengers = await ds.passengers_with_documents(session, booking.id)
    docs = await ds.documents_of(session, [p.id for p in passengers])

    return ClientBookingOut(
        **BookingOut.model_validate(booking).model_dump(),
        package_name=package.name,
        departure_date=group.departure_date,
        return_date=group.return_date,
        nights_makkah=package.nights_makkah,
        nights_madinah=package.nights_madinah,
        flight_info=group.flight_info,
        required_documents=list(ds.REQUIRED_DOCUMENTS),
        payments=[ClientPaymentOut.model_validate(x) for x in payments],
        passengers=[
            ClientPassengerOut(
                id=p.id,
                full_name=p.full_name,
                visa_status=p.visa_status,
                documents=[ClientDocumentOut.model_validate(d) for d in docs[p.id]],
            )
            for p in passengers
        ],
    )
