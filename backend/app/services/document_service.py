"""Yo'lovchilar, hujjatlar va safar bosqichlari (rejadagi 8.2 va 8.5).

Qoidalar:
- Pasport ketish sanasidan kamida 6 oy keyingacha amal qilishi kerak.
- Mijoz/agent yuklagan hujjat "tekshirilmoqda" holatida bo'ladi, menejer qabul yoki rad qiladi.
- Viza va chipta fayllarini faqat menejer yuklaydi, ular darhol qabul qilingan hisoblanadi.
- Bron VIZA JARAYONIDA bosqichiga faqat barcha yo'lovchilar ma'lumoti va hujjatlari to'liq bo'lsa o'tadi.
"""

import calendar
from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core import fmt
from app.core.audit import audit
from app.models import Booking, Document, Group, Passenger, User
from app.models.enums import (
    BookingPaymentStatus,
    BookingStatus,
    DocumentStatus,
    DocumentType,
    Gender,
    VisaStatus,
)
from app.services import notification_service, storage
from app.services.booking_service import lock_booking
from app.services.errors import Conflict, Forbidden, NotFound, ServiceError

PASSPORT_MIN_MONTHS = 6

# Har bir yo'lovchidan viza uchun talab qilinadigan hujjatlar.
# ⚠️ Emlash sertifikati (meningit ACWY) majburiymi — boshliq bilan kelishiladi (18-bo'lim).
REQUIRED_DOCUMENTS: tuple[DocumentType, ...] = (DocumentType.passport, DocumentType.photo)

# Viza va chipta — kompaniya mijozga beradigan hujjatlar
STAFF_ONLY_DOCUMENTS = {DocumentType.visa, DocumentType.ticket}
# Mijoz Mini App'da o'zi yuklay oladigan hujjatlar
CLIENT_DOCUMENTS = {DocumentType.passport, DocumentType.photo, DocumentType.vaccine}

# Qo'lda o'tkaziladigan bosqichlar. YANGI -> TASDIQLANDI to'lov bilan, SAFARDA va YAKUNLANDI
# worker tomonidan avtomatik; bekor qilish alohida (cancel_booking).
MANUAL_TRANSITIONS: dict[BookingStatus, set[BookingStatus]] = {
    BookingStatus.confirmed: {BookingStatus.documents},
    BookingStatus.documents: {BookingStatus.visa_processing},
    BookingStatus.visa_processing: {BookingStatus.documents, BookingStatus.visa_ready},
    BookingStatus.visa_ready: {BookingStatus.visa_processing, BookingStatus.ticket_ready},
}

CLOSED_STATUSES = {BookingStatus.cancelled, BookingStatus.completed}


def add_months(d: date, months: int) -> date:
    m = d.month - 1 + months
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def passport_valid(expiry: date | None, departure: date) -> bool | None:
    """None — muddat hali kiritilmagan."""
    if expiry is None:
        return None
    return expiry >= add_months(departure, PASSPORT_MIN_MONTHS)


def normalize_passport_number(v: str) -> str:
    s = "".join(v.split()).upper()
    if not (6 <= len(s) <= 12 and s.isascii() and s.isalnum()):
        raise ServiceError("Pasport raqami noto'g'ri (masalan: FA1234567)")
    return s


def normalize_latin_name(v: str) -> str:
    s = " ".join(v.split()).upper()
    allowed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ '-")
    if len(s) < 3 or not set(s) <= allowed:
        raise ServiceError("Ism pasportdagidek lotin harflarida yozilishi kerak")
    return s


# ---------- Yo'lovchilar ----------
async def _booking_with_group(session: AsyncSession, booking_id: int) -> tuple[Booking, Group]:
    booking = await session.get(Booking, booking_id)
    if booking is None:
        raise NotFound("Bron topilmadi")
    group = await session.get(Group, booking.group_id)
    assert group is not None
    return booking, group


PASSENGER_FIELDS = ("full_name", "birth_date", "gender", "passport_number", "passport_expiry")


def _apply_passenger_fields(p: Passenger, data: dict) -> None:
    if "full_name" in data:
        p.full_name = normalize_latin_name(data["full_name"] or "")
    if "passport_number" in data:
        v = data["passport_number"]
        p.passport_number = normalize_passport_number(v) if v else None
    if "birth_date" in data:
        bd = data["birth_date"]
        if bd is not None and bd >= fmt.today():
            raise ServiceError("Tug'ilgan sana noto'g'ri")
        p.birth_date = bd
    if "gender" in data:
        p.gender = Gender(data["gender"]) if data["gender"] else None
    if "passport_expiry" in data:
        p.passport_expiry = data["passport_expiry"]


async def add_passenger(
    session: AsyncSession, booking_id: int, data: dict, user: User | None, *, client_id: int | None = None
) -> Passenger:
    """user=None — mijozning o'zi qo'shgan (Mini App), audit logga client_id yoziladi."""
    booking = await lock_booking(session, booking_id)
    if booking.status in CLOSED_STATUSES:
        raise Conflict("Bu bronga yo'lovchi qo'shib bo'lmaydi")
    count = len(
        (await session.execute(select(Passenger.id).where(Passenger.booking_id == booking_id))).all()
    )
    if count >= booking.passengers_count:
        raise Conflict(f"Bronda {booking.passengers_count} ta yo'lovchi, hammasi kiritilgan")
    p = Passenger(booking_id=booking_id, full_name="")
    _apply_passenger_fields(p, {k: v for k, v in data.items() if k in PASSENGER_FIELDS})
    session.add(p)
    await session.flush()
    audit(session, action="passenger.create", entity="passenger", entity_id=p.id,
          user_id=user.id if user else None, client_id=None if user else client_id,
          new={"booking_id": booking_id, "full_name": p.full_name})
    return p


async def update_passenger(session: AsyncSession, p: Passenger, data: dict, user: User) -> Passenger:
    booking = await session.get(Booking, p.booking_id)
    assert booking is not None
    if booking.status in CLOSED_STATUSES:
        raise Conflict("Bu bron yopilgan, ma'lumotni o'zgartirib bo'lmaydi")
    old = {k: getattr(p, k) for k in (*PASSENGER_FIELDS, "visa_status", "visa_number", "room_no")}
    _apply_passenger_fields(p, data)
    if "visa_status" in data and data["visa_status"] is not None:
        p.visa_status = VisaStatus(data["visa_status"])
    if "visa_number" in data:
        p.visa_number = (data["visa_number"] or "").strip() or None
    if "room_no" in data:
        p.room_no = (data["room_no"] or "").strip() or None
    new = {k: getattr(p, k) for k in old}
    changed = {k: v for k, v in new.items() if old[k] != v}
    if changed:
        # Pasport raqami audit logga ochiq yozilmaydi
        if "passport_number" in changed:
            changed["passport_number"] = "***"
        audit(session, action="passenger.update", entity="passenger", entity_id=p.id,
              user_id=user.id, new=changed)
        if changed.get("visa_status") == VisaStatus.rejected:
            await notification_service.staff_visa_rejected(session, booking, p, actor_id=user.id)
    return p


# ---------- Hujjatlar ----------
async def upload_document(
    session: AsyncSession,
    passenger: Passenger,
    doc_type: DocumentType,
    data: bytes,
    *,
    user: User | None = None,
    staff_can_issue: bool = False,
) -> Document:
    """user=None — mijozning o'zi yuklagan (Mini App)."""
    booking = await session.get(Booking, passenger.booking_id)
    assert booking is not None
    if booking.status in CLOSED_STATUSES:
        raise Conflict("Bu bronga hujjat yuklab bo'lmaydi")
    if doc_type in STAFF_ONLY_DOCUMENTS and not staff_can_issue:
        raise Forbidden("Viza va chiptani faqat menejer yuklaydi")
    if user is None:
        if doc_type not in CLIENT_DOCUMENTS:
            raise Forbidden("Bu turdagi hujjatni yuklab bo'lmaydi")
        # Mijoz bir hujjatni qayta-qayta yuklab menejer navbatini to'ldirmasin:
        # yangi fayl faqat hali yuklanmagan yoki rad etilgan bo'lsa qabul qilinadi
        last = (
            await session.execute(
                select(Document.status)
                .where(Document.passenger_id == passenger.id, Document.type == doc_type)
                .order_by(Document.id.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if last == DocumentStatus.pending:
            raise Conflict("Bu hujjat tekshirilmoqda. Natijasini kuting")
        if last == DocumentStatus.accepted:
            raise Conflict("Bu hujjat allaqachon qabul qilingan")
    limit = get_settings().max_upload_mb * 1024 * 1024
    if not data:
        raise ServiceError("Fayl bo'sh")
    if len(data) > limit:
        raise ServiceError(f"Fayl {get_settings().max_upload_mb} MB dan katta")
    detected = storage.detect_type(data)
    if detected is None:
        raise ServiceError("Faqat JPG, PNG, WEBP rasm yoki PDF yuklash mumkin")
    mime, ext = detected
    key = storage.save(data, ext)

    issued = doc_type in STAFF_ONLY_DOCUMENTS
    doc = Document(
        passenger_id=passenger.id,
        type=doc_type,
        file_key=key,
        content_type=mime,
        size_bytes=len(data),
        status=DocumentStatus.accepted if issued else DocumentStatus.pending,
        uploaded_by_client=user is None,
        uploaded_by=user.id if user else None,
        reviewed_by=user.id if (issued and user) else None,
        reviewed_at=datetime.now(UTC) if issued else None,
    )
    session.add(doc)
    await session.flush()
    audit(session, action="document.upload", entity="document", entity_id=doc.id,
          user_id=user.id if user else None,
          client_id=None if user else booking.client_id,
          new={"passenger_id": passenger.id, "type": doc_type, "size": len(data)})
    return doc


async def review_document(
    session: AsyncSession, doc_id: int, *, accept: bool, reason: str | None, user: User
) -> Document:
    doc = (
        await session.execute(select(Document).where(Document.id == doc_id).with_for_update())
    ).scalar_one_or_none()
    if doc is None:
        raise NotFound("Hujjat topilmadi")
    if doc.status != DocumentStatus.pending:
        raise Conflict("Hujjat allaqachon ko'rib chiqilgan")
    passenger = await session.get(Passenger, doc.passenger_id)
    assert passenger is not None
    if accept and doc.type == DocumentType.passport:
        _, group = await _booking_with_group(session, passenger.booking_id)
        ok = passport_valid(passenger.passport_expiry, group.departure_date)
        if ok is None:
            raise Conflict("Avval yo'lovchining pasport amal qilish muddatini kiriting")
        if not ok:
            raise Conflict(
                f"Pasport ketish sanasidan keyin {PASSPORT_MIN_MONTHS} oydan kam amal qiladi. "
                "Rad eting va yangi pasport so'rang"
            )
    if not accept and not (reason and reason.strip()):
        raise ServiceError("Rad etish sababini yozing — mijoz nimani tuzatishni bilishi kerak")
    doc.status = DocumentStatus.accepted if accept else DocumentStatus.rejected
    doc.reject_reason = None if accept else reason.strip()  # type: ignore[union-attr]
    doc.reviewed_by = user.id
    doc.reviewed_at = datetime.now(UTC)
    audit(session, action="document.review", entity="document", entity_id=doc.id,
          user_id=user.id, new={"status": doc.status, "reason": doc.reject_reason})
    if not accept:
        booking = await session.get(Booking, passenger.booking_id)
        assert booking is not None
        await notification_service.document_rejected(session, booking, passenger, doc)
    return doc


# ---------- Bosqichlar ----------
@dataclass
class Readiness:
    """Bron hujjatlari to'liqmi: nima yetishmayotgani ro'yxati."""

    missing: list[str]

    @property
    def ok(self) -> bool:
        return not self.missing


async def documents_readiness(session: AsyncSession, booking: Booking, group: Group) -> Readiness:
    passengers = (
        await session.execute(
            select(Passenger).where(Passenger.booking_id == booking.id).order_by(Passenger.id)
        )
    ).scalars().all()
    docs = (
        await session.execute(
            select(Document.passenger_id, Document.type).where(
                Document.passenger_id.in_([p.id for p in passengers]),
                Document.status == DocumentStatus.accepted,
            )
        )
    ).all() if passengers else []
    accepted = {(pid, t) for pid, t in docs}
    missing: list[str] = []
    if len(passengers) < booking.passengers_count:
        missing.append(f"{booking.passengers_count - len(passengers)} ta yo'lovchi kiritilmagan")
    labels = {DocumentType.passport: "pasport", DocumentType.photo: "rasm",
              DocumentType.vaccine: "emlash sertifikati"}
    for i, p in enumerate(passengers, 1):
        name = p.full_name or f"{i}-yo'lovchi"
        empty = [label for f, label in (("birth_date", "tug'ilgan sana"), ("gender", "jinsi"),
                                         ("passport_number", "pasport raqami"),
                                         ("passport_expiry", "pasport muddati"))
                 if getattr(p, f) is None]
        if empty:
            missing.append(f"{name}: {', '.join(empty)} yo'q")
        if passport_valid(p.passport_expiry, group.departure_date) is False:
            missing.append(f"{name}: pasport muddati yetarli emas")
        for t in REQUIRED_DOCUMENTS:
            if (p.id, t) not in accepted:
                missing.append(f"{name}: {labels.get(t, t.value)} qabul qilinmagan")
    return Readiness(missing)


async def client_missing(session: AsyncSession, booking: Booking) -> list[str]:
    """Mijozning o'zi tuzata oladigan kamchiliklar (eslatma uchun): yo'lovchi kiritilmagan yoki
    majburiy hujjat yuklanmagan / rad etilgan. Pasport raqami kabi maydonlarni menejer to'ldiradi,
    ular bu yerga kirmaydi (to'liq tekshiruv — documents_readiness)."""
    passengers = (
        await session.execute(
            select(Passenger).where(Passenger.booking_id == booking.id).order_by(Passenger.id)
        )
    ).scalars().all()
    missing: list[str] = []
    if len(passengers) < booking.passengers_count:
        missing.append(f"{booking.passengers_count - len(passengers)} ta yo'lovchi kiritilmagan")
    if not passengers:
        return missing
    have = {
        (pid, t)
        for pid, t in (
            await session.execute(
                select(Document.passenger_id, Document.type).where(
                    Document.passenger_id.in_([p.id for p in passengers]),
                    Document.status.in_([DocumentStatus.pending, DocumentStatus.accepted]),
                )
            )
        ).all()
    }
    labels = {DocumentType.passport: "pasport", DocumentType.photo: "rasm"}
    for i, p in enumerate(passengers, 1):
        lacking = [labels.get(t, t.value) for t in REQUIRED_DOCUMENTS if (p.id, t) not in have]
        if lacking:
            missing.append(f"{p.full_name or f"{i}-yo'lovchi"}: {', '.join(lacking)}")
    return missing


async def change_status(
    session: AsyncSession, booking_id: int, new_status: BookingStatus, user: User
) -> Booking:
    booking = await lock_booking(session, booking_id)
    allowed = MANUAL_TRANSITIONS.get(booking.status, set())
    if new_status not in allowed:
        raise Conflict("Bron bu bosqichga o'tkazilmaydi")
    group = await session.get(Group, booking.group_id)
    assert group is not None

    if new_status == BookingStatus.visa_processing and booking.status == BookingStatus.documents:
        ready = await documents_readiness(session, booking, group)
        if not ready.ok:
            raise Conflict("Hujjatlar to'liq emas: " + "; ".join(ready.missing[:5]))
    if new_status == BookingStatus.visa_ready:
        passengers = (
            await session.execute(select(Passenger).where(Passenger.booking_id == booking.id))
        ).scalars().all()
        if not passengers or any(p.visa_status != VisaStatus.issued for p in passengers):
            raise Conflict("Hamma yo'lovchida viza berilgan bo'lishi kerak")
    if new_status == BookingStatus.ticket_ready and booking.payment_status != BookingPaymentStatus.paid:
        raise Conflict("Bron to'liq to'lanmaguncha chipta bosqichiga o'tkazilmaydi")

    old = booking.status
    booking.status = new_status
    audit(session, action="booking.status", entity="booking", entity_id=booking.id,
          user_id=user.id, old={"status": old}, new={"status": new_status})
    await notification_service.status_changed(session, booking, old, new_status)
    return booking


async def passengers_with_documents(session: AsyncSession, booking_id: int) -> list[Passenger]:
    return list(
        (
            await session.execute(
                select(Passenger).where(Passenger.booking_id == booking_id).order_by(Passenger.id)
            )
        ).scalars()
    )


async def documents_of(session: AsyncSession, passenger_ids: list[int]) -> dict[int, list[Document]]:
    out: dict[int, list[Document]] = {pid: [] for pid in passenger_ids}
    if not passenger_ids:
        return out
    rows = await session.execute(
        select(Document).where(Document.passenger_id.in_(passenger_ids)).order_by(Document.id)
    )
    for d in rows.scalars():
        out[d.passenger_id].append(d)
    return out



async def client_document(session: AsyncSession, client_id: int, document_id: int) -> Document:
    """Mijoz ochadigan hujjat: faqat o'z bronidagi, kompaniya bergan (viza, chipta)."""
    doc = await session.get(Document, document_id)
    if doc is not None:
        passenger = await session.get(Passenger, doc.passenger_id)
        booking = await session.get(Booking, passenger.booking_id) if passenger else None
        if booking is not None and booking.client_id == client_id and doc.type in STAFF_ONLY_DOCUMENTS:
            return doc
    raise NotFound("Hujjat topilmadi")


async def client_passenger(session: AsyncSession, client_id: int, passenger_id: int) -> Passenger:
    p = await session.get(Passenger, passenger_id)
    booking = await session.get(Booking, p.booking_id) if p else None
    if p is None or booking is None or booking.client_id != client_id:
        raise NotFound("Yo'lovchi topilmadi")
    return p
