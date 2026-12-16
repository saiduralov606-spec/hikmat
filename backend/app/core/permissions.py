"""Ruxsatlar backendda tekshiriladi (rejadagi 3-bo'lim). Frontendda tugmani yashirish yetarli emas."""

from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import InvalidToken, TokenKind, TokenType, decode_token
from app.db import get_session
from app.models import Client, User
from app.models.enums import UserRole

bearer = HTTPBearer(auto_error=False)

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def _unauthorized(detail: str = "Avtorizatsiya talab qilinadi") -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"}
    )


async def get_current_staff(
    session: SessionDep,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> User:
    if creds is None:
        raise _unauthorized()
    try:
        payload = decode_token(creds.credentials, TokenType.staff, TokenKind.access)
    except InvalidToken:
        raise _unauthorized("Token noto'g'ri yoki eskirgan") from None
    user = await session.get(User, int(payload["sub"]), options=[selectinload(User.agent)])
    if user is None or not user.is_active:
        raise _unauthorized("Foydalanuvchi faol emas")
    if user.role == UserRole.agent and (user.agent is None or not user.agent.is_active):
        raise _unauthorized("Agent profili faol emas")
    return user


async def get_current_client(
    session: SessionDep,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> Client:
    if creds is None:
        raise _unauthorized()
    try:
        payload = decode_token(creds.credentials, TokenType.client, TokenKind.access)
    except InvalidToken:
        raise _unauthorized("Token noto'g'ri yoki eskirgan") from None
    client = await session.get(Client, int(payload["sub"]))
    if client is None:
        raise _unauthorized()
    return client


StaffDep = Annotated[User, Depends(get_current_staff)]
ClientDep = Annotated[Client, Depends(get_current_client)]


def require_roles(*roles: UserRole) -> Callable[..., Coroutine[Any, Any, User]]:
    async def checker(user: StaffDep) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu amal uchun ruxsat yo'q")
        return user

    return checker


def agent_id_of(user: User) -> int | None:
    """Agent bo'lsa uning agent_id si, aks holda None (filtr kerak emas)."""
    if user.role == UserRole.agent:
        assert user.agent is not None
        return user.agent.id
    return None
