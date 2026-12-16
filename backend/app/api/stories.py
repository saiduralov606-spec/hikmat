from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile

from app.core.permissions import SessionDep, require_roles
from app.models import Story, User
from app.models.enums import UserRole
from app.schemas.common import StoryOut, StoryUpdate
from app.services import story_service

router = APIRouter(prefix="/stories", tags=["stories"])

Manager = Annotated[User, Depends(require_roles(UserRole.director, UserRole.manager))]


async def _story(session, story_id: int) -> Story:
    story = await session.get(Story, story_id, with_for_update=True)
    if story is None:
        raise HTTPException(404, "Istoriya topilmadi")
    return story


@router.get("", response_model=list[StoryOut])
async def list_stories(session: SessionDep, _: Manager):
    return await story_service.list_all(session)


@router.post("", response_model=StoryOut, status_code=201)
async def create_story(
    session: SessionDep,
    user: Manager,
    file: UploadFile,
    caption: Annotated[str | None, Form()] = None,
    package_id: Annotated[int | None, Form()] = None,
    expires_hours: Annotated[int, Form()] = 24,
):
    # Limitdan bir bayt ko'p o'qiladi: katta fayl xotiraga to'liq yuklanmaydi
    data = await file.read(story_service.max_bytes() + 1)
    story = await story_service.create(
        session, data=data, caption=caption, package_id=package_id, expires_hours=expires_hours,
        user=user, now=datetime.now(UTC),
    )
    await session.commit()
    return story


@router.patch("/{story_id}", response_model=StoryOut)
async def update_story(story_id: int, data: StoryUpdate, session: SessionDep, user: Manager):
    story = await _story(session, story_id)
    changes = data.model_dump(exclude_unset=True)
    # null — faqat matn va paket uchun ma'noli (olib tashlash)
    changes = {k: v for k, v in changes.items() if v is not None or k in ("caption", "package_id")}
    await story_service.update(session, story, changes, user=user, now=datetime.now(UTC))
    await session.commit()
    return story


@router.delete("/{story_id}", status_code=204)
async def delete_story(story_id: int, session: SessionDep, user: Manager):
    story = await _story(session, story_id)
    await story_service.delete(session, story, user=user)
    await session.commit()
