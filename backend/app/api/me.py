"""Mijoz (Mini App) endpointlari. Faqat `client` turidagi token qabul qilinadi."""

from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel

from app.config import get_settings
from app.core.audit import audit
from app.core.permissions import ClientDep, SessionDep
from app.core.security import TokenType, create_token
from app.models import Booking
from app.models.enums import DocumentType
from app.schemas.common import (
    BookingCreateClient,
    BookingOut,
    ClientBookingListItem,
    ClientBookingOut,
    ClientDocumentOut,
    ClientPassengerIn,
    ClientPassengerOut,
    FileLinkOut,
)
from app.services import booking_service, trip_service
from app.services import document_service as ds

router = APIRouter(prefix="/me", tags=["me (Mini App)"])

# Rozilik matni o'zgarsa versiyani oshiring (rejadagi 15.3). Matn Mini App'da aynan shu ko'rinishda chiqadi.
CURRENT_CONSENT_VERSION = "2026-12-v1"
CONSENT_TEXT = (
    "Hikmat Travel menga Umra safarini tashkil qilish uchun ism-familiyam, telefon raqamim, "
    "pasport ma'lumotlarim va fotosuratimni (shuningdek men bron qilgan yo'lovchilarnikini) "
    "qayta ishlashiga roziman.\n\n"
    "Bu ma'lumotlar viza olish uchun Saudiya Arabistoni davlat organlariga, shuningdek "
    "mehmonxonalar va aviakompaniyaga uzatiladi. Ular kompaniyaning himoyalangan serverida "
    "saqlanadi va faqat mas'ul xodimlarga ko'rinadi.\n\n"
    "Ma'lumotlarimni o'chirishni so'rab istalgan vaqtda ofisga murojaat qilishim mumkin."
)


class ConsentIn(BaseModel):
    version: str


class MeOut(BaseModel):
    id: int
    full_name: str
    phone: str | None
    consent_required: bool
    consent_version: str
    consent_text: str


@router.get("", response_model=MeOut)
async def me(client: ClientDep):
    return MeOut(
        id=client.id,
        full_name=client.full_name,
        phone=client.phone,
        consent_required=client.consent_version != CURRENT_CONSENT_VERSION,
        consent_version=CURRENT_CONSENT_VERSION,
        consent_text=CONSENT_TEXT,
    )


@router.post("/consent", status_code=204)
async def give_consent(data: ConsentIn, client: ClientDep, session: SessionDep):
    if data.version != CURRENT_CONSENT_VERSION:
        raise HTTPException(409, "Rozilik matni yangilangan, sahifani qayta oching")
    client.consent_at = datetime.now(UTC)
    client.consent_version = data.version
    audit(session, action="consent", entity="client", entity_id=client.id, client_id=client.id,
          new={"version": data.version})
    await session.commit()


@router.get("/bookings", response_model=list[ClientBookingListItem])
async def my_bookings(client: ClientDep, session: SessionDep):
    return await trip_service.client_bookings(session, client.id)


@router.get("/bookings/{booking_id}", response_model=ClientBookingOut)
async def my_booking(booking_id: int, client: ClientDep, session: SessionDep):
    out = await trip_service.client_booking(session, client.id, booking_id)
    if out is None:
        raise HTTPException(404, "Bron topilmadi")
    return out


@router.post("/bookings", response_model=BookingOut, status_code=201)
async def create_my_booking(data: BookingCreateClient, client: ClientDep, session: SessionDep):
    if client.consent_version != CURRENT_CONSENT_VERSION:
        raise HTTPException(403, "Avval shaxsiy ma'lumotlarga rozilik bering")
    name = (data.full_name or "").strip()
    if len(name) >= 2 and name != client.full_name:
        audit(session, action="update", entity="client", entity_id=client.id, client_id=client.id,
              old={"full_name": client.full_name}, new={"full_name": name})
        client.full_name = name
    booking = await booking_service.create_booking(
        session,
        client_id=client.id,
        group_id=data.group_id,
        room_type=data.room_type,
        passengers_count=data.passengers_count,
        agent_id=client.agent_id,  # referal orqali kelgan bo'lsa agentga yoziladi
        created_by=None,
        notes=data.notes,
    )
    await session.commit()
    return booking


# ---------- Yo'lovchilar va hujjatlar (mijozning o'zi) ----------
@router.post("/bookings/{booking_id}/passengers", response_model=ClientPassengerOut, status_code=201)
async def add_my_passenger(booking_id: int, data: ClientPassengerIn, client: ClientDep, session: SessionDep):
    booking = await session.get(Booking, booking_id)
    if booking is None or booking.client_id != client.id:
        raise HTTPException(404, "Bron topilmadi")
    p = await ds.add_passenger(session, booking.id, data.model_dump(), None, client_id=client.id)
    await session.commit()
    return ClientPassengerOut(id=p.id, full_name=p.full_name, visa_status=p.visa_status, documents=[])


@router.post("/passengers/{passenger_id}/documents", response_model=ClientDocumentOut, status_code=201)
async def upload_my_document(
    passenger_id: int,
    client: ClientDep,
    session: SessionDep,
    file: UploadFile,
    type: Annotated[DocumentType, Form()],
):
    p = await ds.client_passenger(session, client.id, passenger_id)
    # Limitdan bir bayt ko'p o'qiladi: katta fayl xotiraga to'liq yuklanmaydi
    data = await file.read(get_settings().max_upload_mb * 1024 * 1024 + 1)
    doc = await ds.upload_document(session, p, type, data, user=None)
    await session.commit()
    return doc


@router.get("/documents/{document_id}/link", response_model=FileLinkOut)
async def my_document_link(document_id: int, request: Request, client: ClientDep, session: SessionDep):
    """Viza yoki chiptani ochish uchun bir necha daqiqalik havola. Har bir ochish audit logga yoziladi."""
    doc = await ds.client_document(session, client.id, document_id)
    minutes = get_settings().file_link_minutes
    token = create_token(doc.id, TokenType.file, ttl=timedelta(minutes=minutes))
    audit(session, action="document.view", entity="document", entity_id=doc.id, client_id=client.id,
          ip=request.client.host if request.client else None)
    await session.commit()
    return FileLinkOut(url=f"/files/{token}", expires_in=minutes * 60)
