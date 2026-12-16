from datetime import UTC, datetime
from decimal import Decimal

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.core import fmt
from app.core.permissions import SessionDep
from app.core.telegram_auth import InitDataError, TelegramUser, validate_init_data
from app.models import Group, Package
from app.models.enums import GroupStatus
from app.schemas.common import (
    BookingRulesOut, ContactsOut, PaymentInfoOut, PublicGroupOut, PublicPackageOut, PublicStoryOut, StoryCommentIn,
    StoryLikeIn,
)
from app.services import package_photos, story_service
from app.services.settings_service import (
    get_booking_settings, get_contact_settings, get_payment_info, get_usd_rate,
)

router = APIRouter(prefix="/public", tags=["public"])

VISIBLE_GROUP_STATUSES = (GroupStatus.open, GroupStatus.full)


def _to_public(p: Package, with_groups: bool) -> PublicPackageOut:
    today = fmt.today()
    groups = [
        PublicGroupOut(
            id=g.id,
            departure_date=g.departure_date,
            return_date=g.return_date,
            free_seats=g.free_seats,
            room_prices=g.effective_room_prices(),
            status=g.status,
        )
        for g in sorted(p.groups, key=lambda g: g.departure_date)
        if g.status in VISIBLE_GROUP_STATUSES and g.departure_date > today
    ]
    # JSON'da narx satr ko'rinishida turadi — raqamga aylantirmasdan min() olinsa "950" > "1450" bo'ladi
    prices = [Decimal(str(v)) for g in groups for v in g.room_prices.values()] or [
        Decimal(str(v)) for v in (p.room_prices or {}).values()
    ]
    return PublicPackageOut(
        id=p.id,
        name=p.name,
        description=p.description,
        hotel_makkah=p.hotel_makkah,
        hotel_madinah=p.hotel_madinah,
        nights_makkah=p.nights_makkah,
        nights_madinah=p.nights_madinah,
        includes=p.includes,
        currency=p.currency,
        photos=p.photos,
        min_price=min(prices) if prices else None,
        groups=groups if with_groups else [],
    )


def _query():
    return (
        select(Package)
        .where(Package.is_active.is_(True))
        .options(selectinload(Package.groups).selectinload(Group.package))
    )


@router.get("/packages", response_model=list[PublicPackageOut])
async def list_packages(session: SessionDep):
    packages = (await session.execute(_query().order_by(Package.id))).scalars().all()
    # Katalogda ham guruhlar bor: eng yaqin sana va bo'sh joy kartada ko'rinadi
    return [_to_public(p, with_groups=True) for p in packages]


@router.get("/packages/{package_id}", response_model=PublicPackageOut)
async def get_package(package_id: int, session: SessionDep):
    p = (await session.execute(_query().where(Package.id == package_id))).scalar_one_or_none()
    if p is None:
        raise HTTPException(404, "Paket topilmadi")
    return _to_public(p, with_groups=True)


@router.get("/booking-rules", response_model=BookingRulesOut)
async def booking_rules(session: SessionDep):
    """Bron formasidagi xulosa uchun: joy necha soat band turadi va oldindan to'lov qancha."""
    cfg = await get_booking_settings(session)
    return BookingRulesOut(
        hold_hours=cfg.hold_hours,
        prepayment_mode=cfg.prepayment_mode,
        prepayment_value=cfg.prepayment_value,
        full_payment_days=cfg.full_payment_days,
        usd_rate=await get_usd_rate(session),
    )


@router.get("/payment-info", response_model=PaymentInfoOut | None)
async def payment_info(session: SessionDep):
    """Oldindan to'lov qayerga qilinadi (karta / bank rekvizitlari). Kiritilmagan bo'lsa — null."""
    info = await get_payment_info(session)
    if info.is_empty():
        return None
    return PaymentInfoOut(card_number=info.card_number or None, card_holder=info.card_holder or None,
                          bank_details=info.bank_details or None, note=info.note or None)


@router.get("/contacts", response_model=ContactsOut)
async def contacts(session: SessionDep):
    """Mini App "Yordam" sahifasidagi aloqa bloki. Direktor panelda (Sozlamalar) o'zgartiradi."""
    s = get_settings()
    c = await get_contact_settings(session)
    phones = [p for p in c.phones if p.strip()]
    address = c.address.strip() or s.office_address.strip() or None
    return ContactsOut(
        phone=phones[0] if phones else None,
        phones=phones,
        address=address,
        bot_username=s.bot_username.strip().lstrip("@") or None,
        instagram=c.instagram or None,
        telegram_channel=c.telegram_channel or None,
        telegram_channel_title=(c.telegram_channel_title.strip() or None) if c.telegram_channel else None,
        note=c.note.strip() or None,
    )


@router.get("/photos/{name}", include_in_schema=False)
async def package_photo(name: str):
    """Paket rasmi (ochiq). Nom tasodifiy va o'zgarmas — brauzer uzoq keshlaydi."""
    path = package_photos.path_of(name)
    if not path.is_file():
        raise HTTPException(404, "Rasm topilmadi")
    return FileResponse(
        path,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"},
    )


def _viewer(init_data: str) -> TelegramUser:
    """Like/izoh egasi: Telegram initData imzosi bot tokeni bilan tekshiriladi (frontenddagi id'ga ishonilmaydi)."""
    s = get_settings()
    try:
        return validate_init_data(init_data, s.bot_token, s.telegram_auth_max_age_seconds)
    except InitDataError:
        raise HTTPException(401, "Telegram orqali oching") from None


@router.get("/stories", response_model=list[PublicStoryOut])
async def stories(session: SessionDep, x_telegram_init_data: str = Header(default="")):
    """Mini App logotipidagi istoriyalar (faol va muddati o'tmaganlar)."""
    items = await story_service.list_active(session, datetime.now(UTC))
    out = [PublicStoryOut.model_validate(s) for s in items]
    if x_telegram_init_data:
        try:
            viewer = _viewer(x_telegram_init_data)
        except HTTPException:
            return out  # ro'yxat baribir ochiq; faqat "like bosganmisiz" belgisi yo'q
        liked = await story_service.liked_story_ids(session, viewer.id, [s.id for s in items])
        out = [s.model_copy(update={"liked": s.id in liked}) for s in out]
    return out


@router.put("/stories/{story_id}/like")
async def like_story(story_id: int, data: StoryLikeIn, session: SessionDep,
                     x_telegram_init_data: str = Header(default="")):
    viewer = _viewer(x_telegram_init_data)
    liked = await story_service.set_like(session, story_id, viewer, data.liked, datetime.now(UTC))
    await session.commit()
    return {"liked": liked}


@router.post("/stories/{story_id}/comments", status_code=201)
async def comment_story(story_id: int, data: StoryCommentIn, session: SessionDep,
                        x_telegram_init_data: str = Header(default="")):
    viewer = _viewer(x_telegram_init_data)
    comment = await story_service.add_comment(session, story_id, viewer, data.text, datetime.now(UTC))
    await session.commit()
    return {"id": comment.id}


@router.get("/stories/files/{name}", include_in_schema=False)
async def story_file(name: str):
    """Istoriya fayli (ochiq). Video uchun Range so'rovlari qo'llanadi (iOS shunisiz o'ynatmaydi)."""
    path = story_service.path_of(name)
    if not path.is_file():
        raise HTTPException(404, "Fayl topilmadi")
    return FileResponse(
        path,
        media_type=story_service.media_type_of(name),
        headers={"Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"},
    )
