"""Parol hash va JWT.

Token ichida `typ` bo'ladi: "client" (Mini App) yoki "staff" (panel).
clients va users jadvallarining id lari takrorlanadi, shuning uchun `typ`
tekshirilmasa 5-mijoz tokeni bilan 5-xodim nomidan kirish mumkin bo'lib qoladi
(rejadagi 8.6).
"""

from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any

import bcrypt
import jwt

from app.config import get_settings

ALGORITHM = "HS256"


class TokenType(StrEnum):
    client = "client"
    staff = "staff"
    file = "file"  # hujjat faylini bir necha daqiqa ochish uchun havola


class TokenKind(StrEnum):
    access = "access"
    refresh = "refresh"


class InvalidToken(Exception):
    pass


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


def create_token(
    subject_id: int,
    typ: TokenType,
    kind: TokenKind = TokenKind.access,
    extra: dict[str, Any] | None = None,
    ttl: timedelta | None = None,
) -> str:
    s = get_settings()
    now = datetime.now(UTC)
    if ttl is None:
        ttl = (
            timedelta(minutes=s.access_token_minutes)
            if kind == TokenKind.access
            else timedelta(days=s.refresh_token_days)
        )
    payload = {
        "sub": str(subject_id),
        "typ": typ.value,
        "kind": kind.value,
        "iat": now,
        "exp": now + ttl,
        **(extra or {}),
    }
    return jwt.encode(payload, s.jwt_secret, algorithm=ALGORITHM)


def decode_token(token: str, expected_typ: TokenType, expected_kind: TokenKind) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "typ", "kind", "exp"]},
        )
    except jwt.PyJWTError as e:
        raise InvalidToken(str(e)) from e
    if payload["typ"] != expected_typ.value or payload["kind"] != expected_kind.value:
        raise InvalidToken("token turi mos emas")
    return payload
