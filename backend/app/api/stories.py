from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile

from app.core.permissions import SessionDep, require_roles
from app.models import Story, StoryComment, StoryLike, User
from app.models.enums import UserRole
from app.schemas.common import StoryOut, StoryReactionOut, StoryUpdate
from app.services import story_service
from app.services.story_media import Edit

router = APIRouter(prefix="/stories", tags=["stories"])

Manager = Annotated[User, Depends(require_roles(UserRole.director, UserRole.manager))]


async def _story(session, story_id: int) -> Story:
    story = await session.get(Story, story_id, with_for_update=True)
    if story is None:
        raise HTTPException(404, "Istoriya topilmadi")
    return story


@router.get("", response_model=list[StoryOut])
async def list_stories(session: SessionDep, _: Manager):
    stories = await story_service.list_all(session)
    likes, comments = await story_service.counts(session)
    return [
        StoryOut.model_validate(s).model_copy(update={"likes_count": likes.get(s.id, 0), "comments_count": comments.get(s.id, 0)})
        for s in stories
    ]


# Statik yo'llar /{story_id} dan oldin turadi
@router.get("/comments", response_model=list[StoryReactionOut])
async def list_comments(session: SessionDep, _: Manager, story_id: int | None = None):
    return await story_service.list_reactions(session, StoryComment, story_id)


@router.get("/likes", response_model=list[StoryReactionOut])
async def list_likes(session: SessionDep, _: Manager, story_id: int | None = None):
    return await story_service.list_reactions(session, StoryLike, story_id)


@router.delete("/comments/{comment_id}", status_code=204)
async def delete_comment(comment_id: int, session: SessionDep, user: Manager):
    await story_service.delete_comment(session, comment_id, user=user)
    await session.commit()


@router.post("", response_model=StoryOut, status_code=201)
async def create_story(
    session: SessionDep,
    user: Manager,
    file: UploadFile,
    caption: Annotated[str | None, Form()] = None,
    package_id: Annotated[int | None, Form()] = None,
    expires_hours: Annotated[int, Form()] = 24,
    # Paneldagi tahrirlash oynasi: 9:16 kadrga moslash, video kesish, ovozsiz
    fit: Annotated[str, Form()] = "contain",
    zoom: Annotated[float, Form()] = 1.0,
    focus_x: Annotated[float, Form()] = 0.5,
    focus_y: Annotated[float, Form()] = 0.5,
    trim_start: Annotated[float, Form()] = 0.0,
    trim_end: Annotated[float | None, Form()] = None,
    mute: Annotated[bool, Form()] = False,
):
    # Limitdan bir bayt ko'p o'qiladi: katta fayl xotiraga to'liq yuklanmaydi
    data = await file.read(story_service.max_bytes() + 1)
    story = await story_service.create(
        session, data=data, caption=caption, package_id=package_id, expires_hours=expires_hours,
        user=user, now=datetime.now(UTC),
        edit=Edit(fit=fit, zoom=zoom, focus_x=focus_x, focus_y=focus_y,  # type: ignore[arg-type]
                  trim_start=trim_start, trim_end=trim_end, mute=mute),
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
