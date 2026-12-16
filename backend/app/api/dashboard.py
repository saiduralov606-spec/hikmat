"""Dashboard (rejadagi 2 va 4.3-bo'lim). Hisob-kitob: app/services/dashboard_service.py."""

from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends

from app.core import fmt
from app.core.permissions import SessionDep, require_roles
from app.models import User
from app.models.enums import UserRole
from app.services import dashboard_service as ds

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

Viewer = Annotated[
    User, Depends(require_roles(UserRole.director, UserRole.manager, UserRole.cashier))
]


@router.get("/overview", response_model=ds.Overview)
async def overview(
    session: SessionDep,
    _: Viewer,
    period: ds.Preset = ds.Preset.month,
    start: date | None = None,
    end: date | None = None,
    granularity: ds.Granularity | None = None,
):
    """period: today | week | month | last_month | year | custom (start, end bilan).
    granularity: day | week | month | year — grafik qadami (berilmasa davrga qarab tanlanadi)."""
    return await ds.overview(
        session, today=fmt.today(), now=datetime.now(fmt.TZ), preset=period,
        start=start, end=end, granularity=granularity,
    )
