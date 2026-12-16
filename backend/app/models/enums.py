"""Barcha holat va turlar. Bazada inglizcha qiymat saqlanadi, o'zbekcha nomi interfeysda ko'rsatiladi."""

from enum import StrEnum


class UserRole(StrEnum):
    director = "director"
    manager = "manager"
    cashier = "cashier"
    agent = "agent"


class CommissionType(StrEnum):
    percent = "percent"  # bron narxidan foiz
    fixed = "fixed"  # har bir yo'lovchi uchun belgilangan summa


class ClientSource(StrEnum):
    bot = "bot"
    agent = "agent"
    office = "office"
    instagram = "instagram"
    other = "other"


class Currency(StrEnum):
    USD = "USD"
    UZS = "UZS"


class GroupStatus(StrEnum):
    open = "open"  # ochiq
    full = "full"  # to'ldi
    closed = "closed"  # yopildi (qo'lda)
    departed = "departed"  # ketdi
    finished = "finished"  # qaytdi


class RoomType(StrEnum):
    quad = "quad"  # 4 kishilik
    triple = "triple"  # 3 kishilik
    double = "double"  # 2 kishilik


class BookingStatus(StrEnum):
    """Safar holati (rejadagi 8.2)."""

    new = "new"  # YANGI
    confirmed = "confirmed"  # TASDIQLANDI
    documents = "documents"  # HUJJATLAR
    visa_processing = "visa_processing"  # VIZA_JARAYONIDA
    visa_ready = "visa_ready"  # VIZA_TAYYOR
    ticket_ready = "ticket_ready"  # CHIPTA_TAYYOR
    traveling = "traveling"  # SAFARDA
    completed = "completed"  # YAKUNLANDI
    cancelled = "cancelled"  # BEKOR


class BookingPaymentStatus(StrEnum):
    unpaid = "unpaid"
    partial = "partial"
    paid = "paid"


class PaymentKind(StrEnum):
    payment = "payment"  # kirim
    refund = "refund"  # mijozga qaytarilgan pul


class PaymentMethod(StrEnum):
    cash = "cash"
    card = "card"
    transfer = "transfer"
    click = "click"
    payme = "payme"


class PaymentStatus(StrEnum):
    pending = "pending"  # tasdiq kutilmoqda
    confirmed = "confirmed"
    rejected = "rejected"


class Gender(StrEnum):
    male = "male"
    female = "female"


class VisaStatus(StrEnum):
    not_started = "not_started"
    submitted = "submitted"
    issued = "issued"
    rejected = "rejected"


class DocumentType(StrEnum):
    passport = "passport"
    photo = "photo"
    vaccine = "vaccine"  # meningit ACWY emlash sertifikati
    visa = "visa"
    ticket = "ticket"
    other = "other"


class DocumentStatus(StrEnum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"


class CommissionStatus(StrEnum):
    calculated = "calculated"
    approved = "approved"
    paid = "paid"
    cancelled = "cancelled"


class NotificationStatus(StrEnum):
    queued = "queued"  # voqea bilan birga yozildi, worker yuboradi
    sending = "sending"  # worker oldi; shu holatda qolsa qayta yuborilmaydi (ikki marta ketmasin)
    sent = "sent"
    failed = "failed"


class BroadcastStatus(StrEnum):
    queued = "queued"
    sending = "sending"
    done = "done"
    failed = "failed"


class StoryMedia(StrEnum):
    image = "image"
    video = "video"
