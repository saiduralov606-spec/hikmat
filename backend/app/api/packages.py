from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.audit import audit
from app.core.permissions import SessionDep, require_roles
from app.models import Group, Package, User
from app.models.enums import GroupStatus, UserRole
from app.schemas.common import GroupIn, GroupOut, GroupUpdate, PackageIn, PackageOut, PackageUpdate
from app.config import get_settings
from app.services import package_photos
from app.services.booking_service import lock_group

router = APIRouter(tags=["packages"])

Manager = Annotated[User, Depends(require_roles(UserRole.director, UserRole.manager))]
# Ro'yxatni kassir va agent ham ko'radi (bron qilish uchun)
AnyStaff = Annotated[
    User,
    Depends(require_roles(UserRole.director, UserRole.manager, UserRole.cashier, UserRole.agent)),
]


def _prices_json(prices) -> dict | None:
    return None if prices is None else {k.value: str(v) for k, v in prices.items()}


# ---------- Paketlar ----------
@router.get("/packages", response_model=list[PackageOut])
async def list_packages(session: SessionDep, _: AnyStaff):
    return (await session.execute(select(Package).order_by(Package.id.desc()))).scalars().all()


@router.post("/packages", response_model=PackageOut, status_code=201)
async def create_package(data: PackageIn, session: SessionDep, user: Manager):
    values = data.model_dump()
    values["room_prices"] = _prices_json(data.room_prices)
    package = Package(**values)
    session.add(package)
    await session.flush()
    audit(session, action="create", entity="package", entity_id=package.id, user_id=user.id,
          new=values)
    await session.commit()
    return package


@router.patch("/packages/{package_id}", response_model=PackageOut)
async def update_package(package_id: int, data: PackageUpdate, session: SessionDep, user: Manager):
    package = await session.get(Package, package_id)
    if package is None:
        raise HTTPException(404, "Paket topilmadi")
    changes = data.model_dump(exclude_unset=True)
    if "room_prices" in changes:
        changes["room_prices"] = _prices_json(data.room_prices)
    old = {k: getattr(package, k) for k in changes}
    for k, v in changes.items():
        setattr(package, k, v)
    audit(session, action="update", entity="package", entity_id=package.id, user_id=user.id,
          old=old, new=changes)
    await session.commit()
    return package


# ---------- Paket rasmlari ----------
async def _package(session, package_id: int) -> Package:
    package = await session.get(Package, package_id, with_for_update=True)
    if package is None:
        raise HTTPException(404, "Paket topilmadi")
    return package


@router.post("/packages/{package_id}/photos", response_model=PackageOut, status_code=201)
async def add_package_photo(package_id: int, file: UploadFile, session: SessionDep, user: Manager):
    package = await _package(session, package_id)
    # Limitdan bir bayt ko'p o'qiladi: katta fayl xotiraga to'liq yuklanmaydi
    data = await file.read(get_settings().max_upload_mb * 1024 * 1024 + 1)
    await package_photos.add_photo(session, package, data, user)
    await session.commit()
    return package


@router.put("/packages/{package_id}/photos/{name}", response_model=PackageOut)
async def replace_package_photo(
    package_id: int, name: str, file: UploadFile, session: SessionDep, user: Manager
):
    package = await _package(session, package_id)
    data = await file.read(get_settings().max_upload_mb * 1024 * 1024 + 1)
    await package_photos.replace_photo(session, package, name, data, user)
    await session.commit()
    return package


@router.delete("/packages/{package_id}/photos/{name}", response_model=PackageOut)
async def remove_package_photo(package_id: int, name: str, session: SessionDep, user: Manager):
    package = await _package(session, package_id)
    await package_photos.remove_photo(session, package, name, user)
    await session.commit()
    return package


@router.post("/packages/{package_id}/photos/{name}/cover", response_model=PackageOut)
async def make_package_cover(package_id: int, name: str, session: SessionDep, user: Manager):
    package = await _package(session, package_id)
    await package_photos.make_cover(session, package, name, user)
    await session.commit()
    return package


# ---------- Guruhlar ----------
@router.get("/groups", response_model=list[GroupOut])
async def list_groups(
    session: SessionDep, _: AnyStaff, package_id: int | None = None,
    status: GroupStatus | None = None,
):
    q = select(Group).order_by(Group.departure_date).options(selectinload(Group.package))
    if package_id is not None:
        q = q.where(Group.package_id == package_id)
    if status is not None:
        q = q.where(Group.status == status)
    return (await session.execute(q)).scalars().all()


@router.post("/groups", response_model=GroupOut, status_code=201)
async def create_group(data: GroupIn, session: SessionDep, user: Manager):
    if data.return_date < data.departure_date:
        raise HTTPException(400, "Qaytish sanasi ketish sanasidan oldin bo'lishi mumkin emas")
    if await session.get(Package, data.package_id) is None:
        raise HTTPException(404, "Paket topilmadi")
    values = data.model_dump()
    values["room_prices"] = _prices_json(data.room_prices)
    group = Group(**values, status=GroupStatus.open)
    session.add(group)
    await session.flush()
    audit(session, action="create", entity="group", entity_id=group.id, user_id=user.id,
          new=values)
    await session.commit()
    await session.refresh(group, ["package"])
    return group


@router.patch("/groups/{group_id}", response_model=GroupOut)
async def update_group(group_id: int, data: GroupUpdate, session: SessionDep, user: Manager):
    group = await lock_group(session, group_id)
    changes = data.model_dump(exclude_unset=True)
    if "room_prices" in changes:
        changes["room_prices"] = _prices_json(data.room_prices)

    new_total = changes.get("total_seats", group.total_seats)
    if new_total < group.reserved_seats:
        raise HTTPException(
            409, f"Joylar sonini {group.reserved_seats} dan kam qilib bo'lmaydi: shuncha joy band"
        )
    dep = changes.get("departure_date", group.departure_date)
    ret = changes.get("return_date", group.return_date)
    if ret < dep:
        raise HTTPException(400, "Qaytish sanasi ketish sanasidan oldin bo'lishi mumkin emas")

    if "status" in changes:
        # Qo'lda faqat ochish/yopish mumkin. "To'ldi" avtomatik, "ketdi/qaytdi" — worker ishi.
        if group.status in (GroupStatus.departed, GroupStatus.finished):
            raise HTTPException(409, "Ketib bo'lgan guruhning holatini o'zgartirib bo'lmaydi")
        if changes["status"] not in (GroupStatus.open, GroupStatus.closed):
            raise HTTPException(400, "Holatni qo'lda faqat 'ochiq' yoki 'yopiq' qilish mumkin")

    old = {k: getattr(group, k) for k in changes}
    for k, v in changes.items():
        setattr(group, k, v)
    if group.status == GroupStatus.open and group.free_seats == 0:
        group.status = GroupStatus.full
    # Joy qo'shilsa to'lgan guruh qayta ochiladi, kamaytirilsa — to'ladi
    if "status" not in changes:
        if group.status == GroupStatus.full and group.free_seats > 0:
            group.status = GroupStatus.open
        elif group.status == GroupStatus.open and group.free_seats == 0:
            group.status = GroupStatus.full
    audit(session, action="update", entity="group", entity_id=group.id, user_id=user.id,
          old=old, new=changes)
    await session.commit()
    await session.refresh(group)
    return group


@router.get("/groups/{group_id}", response_model=GroupOut)
async def get_group(group_id: int, session: SessionDep, _: AnyStaff):
    group = await session.get(Group, group_id, options=[selectinload(Group.package)])
    if group is None:
        raise HTTPException(404, "Guruh topilmadi")
    return group
