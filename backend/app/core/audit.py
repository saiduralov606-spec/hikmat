from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_jsonable(v) for v in value]
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, Enum):
        return value.value
    return value


def audit(
    session: AsyncSession,
    *,
    action: str,
    entity: str,
    entity_id: int | None,
    user_id: int | None = None,
    client_id: int | None = None,
    old: dict | None = None,
    new: dict | None = None,
    ip: str | None = None,
) -> None:
    """Audit yozuvini sessiyaga qo'shadi. O'zgarish bilan birga, bitta tranzaksiyada saqlanadi."""
    session.add(
        AuditLog(
            user_id=user_id,
            client_id=client_id,
            action=action,
            entity=entity,
            entity_id=entity_id,
            old_value=_jsonable(old),
            new_value=_jsonable(new),
            ip=ip,
        )
    )
