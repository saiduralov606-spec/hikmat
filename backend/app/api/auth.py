import hmac
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Header, HTTPException, Request, status
from sqlalchemy import select

from app.config import get_settings
from app.core.audit import audit
from app.core.permissions import SessionDep, StaffDep
from app.core.phone import InvalidPhone, normalize_phone
from app.core.security import (
    InvalidToken,
    TokenKind,
    TokenType,
    create_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.core.telegram_auth import InitDataError, validate_init_data
from app.models import Client, User
from app.schemas.common import (
    BotSeenIn,
    LoginIn,
    RefreshIn,
    StaffMeOut,
    StaffTelegramIn,
    StaffTelegramLinkOut,
    StaffTokenOut,
    TelegramAuthIn,
    TelegramAuthOut,
    TelegramContactIn,
    TokenOut,
)
from app.services import audience_service, staff_telegram_service
from app.services.client_service import link_telegram_contact
from app.services.staff_telegram_service import LinkResult

router = APIRouter(tags=["auth"])

# Telefon topilmaganda ham bcrypt ishlasin: javob vaqtidan raqam mavjudligini bilib bo'lmasin
_DUMMY_HASH = hash_password("dummy-password-for-timing")


def _tokens(subject_id: int, typ: TokenType, extra: dict | None = None) -> dict:
    return {
        "access_token": create_token(subject_id, typ, TokenKind.access, extra),
        "refresh_token": create_token(subject_id, typ, TokenKind.refresh),
    }


@router.post("/auth/login", response_model=StaffTokenOut)
async def login(data: LoginIn, request: Request, session: SessionDep):
    s = get_settings()
    bad = HTTPException(status.HTTP_401_UNAUTHORIZED, "Telefon yoki parol noto'g'ri")
    try:
        phone = normalize_phone(data.phone)
    except InvalidPhone:
        raise bad from None

    user = (
        await session.execute(select(User).where(User.phone == phone).with_for_update())
    ).scalar_one_or_none()
    now = datetime.now(UTC)

    if user is None:
        verify_password(data.password, _DUMMY_HASH)
        raise bad
    if user.locked_until and user.locked_until > now:
        minutes = int((user.locked_until - now).total_seconds() // 60) + 1
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Ko'p noto'g'ri urinish. {minutes} daqiqadan keyin qayta urinib ko'ring",
        )
    if not verify_password(data.password, user.password_hash) or not user.is_active:
        user.failed_logins += 1
        if user.failed_logins >= s.login_max_attempts:
            user.locked_until = now + timedelta(minutes=s.login_block_minutes)
            user.failed_logins = 0
        audit(session, action="login_failed", entity="user", entity_id=user.id,
              user_id=user.id, ip=request.client.host if request.client else None)
        await session.commit()
        raise bad

    user.failed_logins = 0
    user.locked_until = None
    audit(session, action="login", entity="user", entity_id=user.id, user_id=user.id,
          ip=request.client.host if request.client else None)
    await session.commit()
    return StaffTokenOut(
        **_tokens(user.id, TokenType.staff, {"role": user.role.value}),
        role=user.role,
        full_name=user.full_name,
    )


@router.post("/auth/refresh", response_model=TokenOut)
async def refresh(data: RefreshIn, session: SessionDep):
    for typ in (TokenType.staff, TokenType.client):
        try:
            payload = decode_token(data.refresh_token, typ, TokenKind.refresh)
        except InvalidToken:
            continue
        sub = int(payload["sub"])
        if typ == TokenType.staff:
            user = await session.get(User, sub)
            if user is None or not user.is_active:
                break
            return TokenOut(**_tokens(sub, typ, {"role": user.role.value}))
        if await session.get(Client, sub) is None:
            break
        return TokenOut(**_tokens(sub, typ))
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Refresh token noto'g'ri yoki eskirgan")


@router.get("/auth/me", response_model=StaffMeOut)
async def staff_me(user: StaffDep):
    return user


@router.post("/auth/telegram-link", response_model=StaffTelegramLinkOut)
async def staff_telegram_link(user: StaffDep):
    """Xodim o'z akkauntini botga ulash uchun 10 daqiqalik havola oladi."""
    info = staff_telegram_service.link_url(user)
    return StaffTelegramLinkOut(url=info.url, expires_in=info.expires_in)


@router.delete("/auth/telegram-link", response_model=StaffMeOut)
async def staff_telegram_unlink(user: StaffDep, session: SessionDep):
    await staff_telegram_service.unlink(session, user)
    await session.commit()
    return user


@router.post("/auth/telegram", response_model=TelegramAuthOut)
async def telegram_auth(data: TelegramAuthIn, session: SessionDep):
    """Mini App kirishi (rejadagi 8.6). initData imzosi faqat shu yerda tekshiriladi."""
    s = get_settings()
    try:
        tg = validate_init_data(data.init_data, s.bot_token, s.telegram_auth_max_age_seconds)
    except InitDataError as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"Ruxsat yo'q: {e}") from None

    # Mini App ochildi — dashboarddagi "Foydalanuvchilar" uchun (ro'yxatdan o'tmagan bo'lsa ham)
    await audience_service.touch(
        session, telegram_id=tg.id, first_name=" ".join(filter(None, [tg.first_name, tg.last_name])),
        username=tg.username, now=datetime.now(UTC), miniapp=True,
    )
    await session.commit()

    client = (
        await session.execute(select(Client).where(Client.telegram_id == tg.id))
    ).scalar_one_or_none()
    if client is None:
        # Birinchi kirish: Mini App requestContact chaqiradi, bot kontaktni
        # /internal/telegram-contact ga yuboradi, keyin Mini App shu so'rovni takrorlaydi.
        return TelegramAuthOut(status="contact_required")
    return TelegramAuthOut(status="ok", tokens=TokenOut(**_tokens(client.id, TokenType.client)))


def _check_internal_key(x_internal_key: str) -> None:
    key = get_settings().internal_api_key
    if not key or not hmac.compare_digest(x_internal_key, key):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ruxsat yo'q")


@router.get("/internal/telegram-status/{telegram_id}", include_in_schema=False)
async def telegram_status(telegram_id: int, session: SessionDep, x_internal_key: str = Header(default="")):
    """Bot uchun: bu Telegram akkaunt mijoz kartasiga bog'langanmi (telefon qayta so'ralmasin)."""
    _check_internal_key(x_internal_key)
    client = (
        await session.execute(select(Client).where(Client.telegram_id == telegram_id))
    ).scalar_one_or_none()
    if client is None:
        return {"linked": False}
    if client.bot_blocked:
        client.bot_blocked = False  # botga qaytib yozdi — xabar yuborish mumkin
        await session.commit()
    return {"linked": True, "full_name": client.full_name}


@router.post("/internal/bot-seen", include_in_schema=False)
async def bot_seen(data: BotSeenIn, session: SessionDep, x_internal_key: str = Header(default="")):
    """Faqat bot chaqiradi: foydalanuvchi botga yozdi (dashboarddagi "Foydalanuvchilar")."""
    _check_internal_key(x_internal_key)
    await audience_service.touch(
        session, telegram_id=data.telegram_id, first_name=data.first_name, username=data.username,
        now=datetime.now(UTC),
    )
    await session.commit()
    return {"ok": True}


@router.post("/internal/staff-telegram", include_in_schema=False)
async def staff_telegram(data: StaffTelegramIn, session: SessionDep, x_internal_key: str = Header(default="")):
    """Faqat bot chaqiradi: /start st_<kod> — xodim akkauntini shu Telegram'ga ulash."""
    _check_internal_key(x_internal_key)
    res = await staff_telegram_service.link(session, data.telegram_id, data.code)
    await session.commit()
    out: dict = {"result": res.result.value}
    if res.user is not None and res.result in (LinkResult.linked, LinkResult.already):
        out.update(full_name=res.user.full_name, role=res.user.role.value)
    return out


@router.post("/internal/telegram-contact", include_in_schema=False)
async def telegram_contact(
    data: TelegramContactIn,
    session: SessionDep,
    x_internal_key: str = Header(default=""),
):
    """Faqat bot chaqiradi. Nginx bu yo'lni tashqariga ochmasligi kerak."""
    _check_internal_key(x_internal_key)
    try:
        client, result = await link_telegram_contact(
            session,
            telegram_id=data.telegram_id,
            phone=data.phone,
            full_name=data.full_name,
            referral_code=data.referral_code,
        )
    except InvalidPhone as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from None
    await session.commit()
    return {"client_id": client.id, "result": result}
