"""Yo'lovchilar, hujjatlar va safar bosqichlari (panel)."""

from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.config import get_settings
from app.core.audit import audit
from app.core.permissions import SessionDep, agent_id_of, require_roles
from app.core.security import InvalidToken, TokenKind, TokenType, create_token, decode_token
from app.models import Booking, Client, Document, Group, Package, Passenger, User
from app.models.enums import BookingStatus, DocumentStatus, DocumentType, UserRole
from app.schemas.common import (
    BookingOut,
    BookingPassengersOut,
    DocumentOut,
    DocumentQueueItem,
    FileLinkOut,
    PassengerIn,
    PassengerOut,
    PassengerUpdate,
    ReviewIn,
    StatusIn,
)
from app.services import document_service as ds
from app.services import storage

router = APIRouter(tags=["documents"])

# Pasport ma'lumotlari faqat kerakli xodimlarga ko'rinadi (rejadagi 15.4): kassirga kerak emas
DocViewer = Annotated[
    User, Depends(require_roles(UserRole.director, UserRole.manager, UserRole.agent))
]
Manager = Annotated[User, Depends(require_roles(UserRole.director, UserRole.manager))]

VISA_FIELDS = {"visa_status", "visa_number", "room_no"}


def _is_manager(user: User) -> bool:
    return user.role in (UserRole.director, UserRole.manager)


async def _visible_booking(session, booking_id: int, user: User) -> Booking:
    booking = await session.get(Booking, booking_id)
    agent_id = agent_id_of(user)
    if booking is None or (agent_id is not None and booking.agent_id != agent_id):
        raise HTTPException(404, "Bron topilmadi")
    return booking


async def _visible_passenger(session, passenger_id: int, user: User) -> Passenger:
    p = await session.get(Passenger, passenger_id)
    if p is None:
        raise HTTPException(404, "Yo'lovchi topilmadi")
    await _visible_booking(session, p.booking_id, user)
    return p


def _passenger_out(p: Passenger, departure, docs: list[Document]) -> PassengerOut:
    out = PassengerOut.model_validate(p)
    out.passport_valid = ds.passport_valid(p.passport_expiry, departure)
    out.documents = [DocumentOut.model_validate(d) for d in docs]
    return out


@router.get("/bookings/{booking_id}/passengers", response_model=BookingPassengersOut)
async def booking_passengers(booking_id: int, session: SessionDep, user: DocViewer):
    booking = await _visible_booking(session, booking_id, user)
    group = await session.get(Group, booking.group_id)
    assert group is not None
    passengers = await ds.passengers_with_documents(session, booking_id)
    docs = await ds.documents_of(session, [p.id for p in passengers])
    readiness = await ds.documents_readiness(session, booking, group)
    allowed = ds.MANUAL_TRANSITIONS.get(booking.status, set())
    next_statuses = [s for s in BookingStatus if s in allowed]
    return BookingPassengersOut(
        passengers=[_passenger_out(p, group.departure_date, docs[p.id]) for p in passengers],
        passengers_count=booking.passengers_count,
        departure_date=group.departure_date,
        passport_valid_until=ds.add_months(group.departure_date, ds.PASSPORT_MIN_MONTHS),
        required_documents=list(ds.REQUIRED_DOCUMENTS),
        missing=readiness.missing,
        next_statuses=next_statuses if _is_manager(user) else [],
    )


@router.post("/bookings/{booking_id}/passengers", response_model=PassengerOut, status_code=201)
async def add_passenger(booking_id: int, data: PassengerIn, session: SessionDep, user: DocViewer):
    booking = await _visible_booking(session, booking_id, user)
    p = await ds.add_passenger(session, booking.id, data.model_dump(), user)
    group = await session.get(Group, booking.group_id)
    await session.commit()
    return _passenger_out(p, group.departure_date, [])  # type: ignore[union-attr]


@router.patch("/passengers/{passenger_id}", response_model=PassengerOut)
async def update_passenger(
    passenger_id: int, data: PassengerUpdate, session: SessionDep, user: DocViewer
):
    p = await _visible_passenger(session, passenger_id, user)
    changes = data.model_dump(exclude_unset=True)
    if VISA_FIELDS & changes.keys() and not _is_manager(user):
        raise HTTPException(403, "Viza holatini faqat menejer o'zgartiradi")
    await ds.update_passenger(session, p, changes, user)
    booking = await session.get(Booking, p.booking_id)
    group = await session.get(Group, booking.group_id)  # type: ignore[union-attr]
    docs = await ds.documents_of(session, [p.id])
    await session.commit()
    return _passenger_out(p, group.departure_date, docs[p.id])  # type: ignore[union-attr]


@router.post("/passengers/{passenger_id}/documents", response_model=DocumentOut, status_code=201)
async def upload_document(
    passenger_id: int,
    session: SessionDep,
    user: DocViewer,
    file: UploadFile,
    type: Annotated[DocumentType, Form()],
):
    p = await _visible_passenger(session, passenger_id, user)
    # Limitdan bir bayt ko'p o'qiladi: katta fayl xotiraga to'liq yuklanmaydi
    data = await file.read(get_settings().max_upload_mb * 1024 * 1024 + 1)
    doc = await ds.upload_document(
        session, p, type, data, user=user, staff_can_issue=_is_manager(user)
    )
    await session.commit()
    return doc


@router.get("/documents/{document_id}/link", response_model=FileLinkOut)
async def document_link(document_id: int, request: Request, session: SessionDep, user: DocViewer):
    """Faylni ochish uchun bir necha daqiqalik havola. Har bir ochish audit logga yoziladi."""
    doc = await session.get(Document, document_id)
    if doc is None:
        raise HTTPException(404, "Hujjat topilmadi")
    await _visible_passenger(session, doc.passenger_id, user)
    minutes = get_settings().file_link_minutes
    token = create_token(doc.id, TokenType.file, ttl=timedelta(minutes=minutes))
    audit(session, action="document.view", entity="document", entity_id=doc.id, user_id=user.id,
          ip=request.client.host if request.client else None)
    await session.commit()
    return FileLinkOut(url=f"/files/{token}", expires_in=minutes * 60)


@router.get("/files/{token}", include_in_schema=False)
async def serve_file(token: str, session: SessionDep):
    try:
        payload = decode_token(token, TokenType.file, TokenKind.access)
    except InvalidToken:
        raise HTTPException(403, "Havola eskirgan. Hujjatni qayta oching") from None
    doc = await session.get(Document, int(payload["sub"]))
    if doc is None:
        raise HTTPException(404, "Hujjat topilmadi")
    path = storage.path_of(doc.file_key)
    if not path.exists():
        raise HTTPException(404, "Fayl topilmadi")
    ext = path.suffix
    return FileResponse(
        path,
        media_type=doc.content_type,
        filename=f"{doc.type.value}-{doc.id}{ext}",
        content_disposition_type="inline",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/documents/queue", response_model=list[DocumentQueueItem])
async def documents_queue(session: SessionDep, _: Manager, limit: int = 100):
    """Tekshirish navbati: ketish sanasi yaqin guruhlar birinchi."""
    rows = await session.execute(
        select(Document, Passenger, Booking, Client.full_name, Package.name, Group.departure_date)
        .join(Passenger, Passenger.id == Document.passenger_id)
        .join(Booking, Booking.id == Passenger.booking_id)
        .join(Client, Client.id == Booking.client_id)
        .join(Group, Group.id == Booking.group_id)
        .join(Package, Package.id == Group.package_id)
        # Bekor qilingan yoki yakunlangan bronning hujjatini tekshirish kerak emas
        .where(Document.status == DocumentStatus.pending, Booking.status.not_in(ds.CLOSED_STATUSES))
        .order_by(Group.departure_date, Document.id)
        .limit(min(limit, 300))
    )
    return [
        DocumentQueueItem(
            **DocumentOut.model_validate(d).model_dump(),
            passenger_id=p.id,
            passenger_name=p.full_name,
            birth_date=p.birth_date,
            gender=p.gender,
            passport_number=p.passport_number,
            passport_expiry=p.passport_expiry,
            passport_valid=ds.passport_valid(p.passport_expiry, dep),
            booking_id=b.id,
            booking_code=b.code,
            client_name=client_name,
            package_name=package_name,
            departure_date=dep,
        )
        for d, p, b, client_name, package_name, dep in rows
    ]


@router.post("/documents/{document_id}/review", response_model=DocumentOut)
async def review_document(document_id: int, data: ReviewIn, session: SessionDep, user: Manager):
    doc = await ds.review_document(
        session, document_id, accept=data.accept, reason=data.reason, user=user
    )
    await session.commit()
    return doc


@router.patch("/bookings/{booking_id}/status", response_model=BookingOut)
async def change_booking_status(booking_id: int, data: StatusIn, session: SessionDep, user: Manager):
    booking = await ds.change_status(session, booking_id, data.status, user)
    await session.commit()
    return booking
