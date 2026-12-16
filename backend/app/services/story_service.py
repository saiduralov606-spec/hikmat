"""Mini App istoriyalari: paneldan qo'yiladigan rasm yoki video.

Istoriya bor bo'lsa, Mini App katalogidagi logotip atrofida rangli halqa chiqadi,
bosilganda istoriyalar ketma-ket ko'rsatiladi.

Fayllar ochiq (`GET /public/stories/files/{nom}`), alohida papkada turadi
(`<STORAGE_DIR>/stories/`). Yuklangan fayl paneldagi tahrirlash sozlamalari bo'yicha 9:16 kadrga
moslanadi (`story_media`): rasm — 1080×1920 JPEG, video — 720×1280 H.264 MP4. Turi faylning
o'zidan aniqlanadi, nomi yoki Content-Type ga ishonilmaydi.
"""

import re
import secrets
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import delete as sa_delete
from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.audit import audit
from app.core.telegram_auth import TelegramUser
from app.models import Client, Package, Story, StoryComment, StoryLike, User
from app.models.enums import StoryMedia
from app.services import storage, story_media
from app.services.story_media import Edit
from app.services.errors import NotFound, ServiceError, TooManyRequests

SUBDIR = "stories"
NAME_RE = re.compile(r"^[0-9a-f]{32}\.(jpg|mp4|webm)$")
MEDIA_TYPES = {"jpg": "image/jpeg", "mp4": "video/mp4", "webm": "video/webm"}
MAX_CAPTION = 300
MAX_ACTIVE = 20
# Panelda tanlanadigan muddatlar (soat). 0 — muddatsiz.
EXPIRY_HOURS = (0, 24, 72, 168)


def stories_dir() -> Path:
    return Path(get_settings().storage_dir).resolve() / SUBDIR


def path_of(name: str) -> Path:
    """Ochiq URL dagi nomdan fayl yo'li. Nom qat'iy tekshiriladi: boshqa faylga yetib bo'lmaydi."""
    if not NAME_RE.fullmatch(name):
        raise NotFound("Fayl topilmadi")
    return stories_dir() / name


def media_type_of(name: str) -> str:
    return MEDIA_TYPES[name.rsplit(".", 1)[1]]


def _video_ext(data: bytes) -> str | None:
    if data[4:8] == b"ftyp":  # MP4 / MOV (ISO BMFF)
        return "mp4"
    if data.startswith(b"\x1a\x45\xdf\xa3"):  # WEBM (Matroska)
        return "webm"
    return None


def max_bytes() -> int:
    """Endpoint shuncha (+1) baytdan ortiq o'qimaydi."""
    s = get_settings()
    return max(s.max_upload_mb, s.max_story_video_mb) * 1024 * 1024


async def _prepare(data: bytes, edit: Edit) -> tuple[StoryMedia, bytes]:
    """Fayl turini aniqlaydi va 9:16 kadrga moslaydi: (tur, tayyor baytlar). Natija: JPEG yoki MP4."""
    s = get_settings()
    if not data:
        raise ServiceError("Fayl bo'sh")
    edit = edit.checked()
    if _video_ext(data):
        if len(data) > s.max_story_video_mb * 1024 * 1024:
            raise ServiceError(f"Video {s.max_story_video_mb} MB dan katta")
        content, _ = await story_media.process_video(data, edit)
        return StoryMedia.video, content
    detected = storage.detect_type(data)
    if detected is None or detected[0] == "application/pdf":
        raise ServiceError("Faqat rasm (JPG, PNG, WEBP) yoki video (MP4, MOV, WEBM) yuklash mumkin")
    if len(data) > s.max_upload_mb * 1024 * 1024:
        raise ServiceError(f"Rasm {s.max_upload_mb} MB dan katta")
    return StoryMedia.image, story_media.process_image(data, edit)


def _expires(hours: int, now: datetime) -> datetime | None:
    if hours not in EXPIRY_HOURS:
        raise ServiceError("Muddat noto'g'ri")
    return now + timedelta(hours=hours) if hours else None


def _caption(text: str | None) -> str | None:
    text = (text or "").strip()
    if len(text) > MAX_CAPTION:
        raise ServiceError(f"Matn {MAX_CAPTION} belgidan oshmasin")
    return text or None


async def _check_package(session: AsyncSession, package_id: int | None) -> None:
    if package_id is not None and await session.get(Package, package_id) is None:
        raise NotFound("Paket topilmadi")


def active_filter(now: datetime):
    return (Story.is_active.is_(True), or_(Story.expires_at.is_(None), Story.expires_at > now))


async def create(
    session: AsyncSession, *, data: bytes, caption: str | None, package_id: int | None,
    expires_hours: int, user: User, now: datetime, edit: Edit | None = None,
) -> Story:
    caption = _caption(caption)
    expires_at = _expires(expires_hours, now)
    await _check_package(session, package_id)
    media, content = await _prepare(data, edit or Edit())

    name = f"{secrets.token_hex(16)}.{'mp4' if media == StoryMedia.video else 'jpg'}"
    folder = stories_dir()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(content)

    story = Story(media_type=media, file=name, size_bytes=len(content), caption=caption,
                  package_id=package_id, expires_at=expires_at, created_by=user.id)
    session.add(story)
    await session.flush()
    audit(session, action="story.create", entity="story", entity_id=story.id, user_id=user.id,
          new={"media_type": media.value, "file": name, "size": len(content),
               "package_id": package_id, "expires_at": expires_at.isoformat() if expires_at else None})
    return story


async def update(
    session: AsyncSession, story: Story, changes: dict, *, user: User, now: datetime,
) -> Story:
    old: dict = {}
    new: dict = {}
    if "caption" in changes:
        old["caption"], story.caption = story.caption, _caption(changes["caption"])
        new["caption"] = story.caption
    if "package_id" in changes:
        await _check_package(session, changes["package_id"])
        old["package_id"], story.package_id = story.package_id, changes["package_id"]
        new["package_id"] = story.package_id
    if "is_active" in changes:
        old["is_active"], story.is_active = story.is_active, bool(changes["is_active"])
        new["is_active"] = story.is_active
    if "expires_hours" in changes:
        old["expires_at"] = story.expires_at.isoformat() if story.expires_at else None
        story.expires_at = _expires(changes["expires_hours"], now)
        new["expires_at"] = story.expires_at.isoformat() if story.expires_at else None
    if new:
        audit(session, action="story.update", entity="story", entity_id=story.id, user_id=user.id,
              old=old, new=new)
    return story


async def delete(session: AsyncSession, story: Story, *, user: User) -> None:
    audit(session, action="story.delete", entity="story", entity_id=story.id, user_id=user.id,
          old={"file": story.file, "caption": story.caption})
    await session.delete(story)
    if NAME_RE.fullmatch(story.file):
        path_of(story.file).unlink(missing_ok=True)


async def list_all(session: AsyncSession) -> list[Story]:
    return list((await session.execute(select(Story).order_by(Story.id.desc()))).scalars())


async def list_active(session: AsyncSession, now: datetime) -> list[Story]:
    """Mini App uchun: eskisidan yangisiga (Instagram'dagidek), ko'pi bilan MAX_ACTIVE ta eng yangisi."""
    rows = (await session.execute(
        select(Story).where(*active_filter(now)).order_by(Story.id.desc()).limit(MAX_ACTIVE)
    )).scalars().all()
    return list(reversed(rows))


# ---------- Like va izohlar (Mini App) ----------
MAX_COMMENT = 500
# Spamga qarshi: bitta odam 10 daqiqada ko'pi bilan shuncha izoh
COMMENT_WINDOW = timedelta(minutes=10)
COMMENT_LIMIT = 10


def _name(tg: TelegramUser) -> str:
    name = " ".join(filter(None, [tg.first_name, tg.last_name])).strip()
    return (name or (f"@{tg.username}" if tg.username else f"ID {tg.id}"))[:128]


async def _visible_story(session: AsyncSession, story_id: int, now: datetime) -> Story:
    story = (await session.execute(
        select(Story).where(Story.id == story_id, *active_filter(now))
    )).scalar_one_or_none()
    if story is None:
        raise NotFound("Istoriya topilmadi")
    return story


async def set_like(session: AsyncSession, story_id: int, tg: TelegramUser, liked: bool, now: datetime) -> bool:
    """Like qo'yish yoki olib tashlash (takror bosish xato bermaydi). Qaytaradi: hozirgi holat."""
    await _visible_story(session, story_id, now)
    if liked:
        await session.execute(
            pg_insert(StoryLike)
            .values(story_id=story_id, telegram_id=tg.id, author_name=_name(tg), username=tg.username)
            .on_conflict_do_nothing(constraint="uq_story_likes_story_user")
        )
    else:
        await session.execute(
            sa_delete(StoryLike).where(StoryLike.story_id == story_id, StoryLike.telegram_id == tg.id)
        )
    return liked


async def add_comment(
    session: AsyncSession, story_id: int, tg: TelegramUser, text: str, now: datetime,
) -> StoryComment:
    text = (text or "").strip()
    if not text:
        raise ServiceError("Izoh bo'sh")
    if len(text) > MAX_COMMENT:
        raise ServiceError(f"Izoh {MAX_COMMENT} belgidan oshmasin")
    await _visible_story(session, story_id, now)
    recent = await session.scalar(
        select(func.count()).select_from(StoryComment)
        .where(StoryComment.telegram_id == tg.id, StoryComment.created_at > now - COMMENT_WINDOW)
    )
    if recent >= COMMENT_LIMIT:
        raise TooManyRequests("Juda ko'p izoh yuborildi. Birozdan keyin yozing")
    comment = StoryComment(story_id=story_id, telegram_id=tg.id, author_name=_name(tg),
                           username=tg.username, text=text)
    session.add(comment)
    await session.flush()
    return comment


async def liked_story_ids(session: AsyncSession, telegram_id: int, story_ids: list[int]) -> set[int]:
    if not story_ids:
        return set()
    rows = await session.execute(
        select(StoryLike.story_id).where(StoryLike.telegram_id == telegram_id, StoryLike.story_id.in_(story_ids))
    )
    return set(rows.scalars())


async def counts(session: AsyncSession) -> tuple[dict[int, int], dict[int, int]]:
    """Panel uchun: {istoriya: like soni}, {istoriya: izoh soni}."""
    likes = dict((await session.execute(
        select(StoryLike.story_id, func.count()).group_by(StoryLike.story_id))).tuples().all())
    comments = dict((await session.execute(
        select(StoryComment.story_id, func.count()).group_by(StoryComment.story_id))).tuples().all())
    return likes, comments


async def list_reactions(session: AsyncSession, model, story_id: int | None, limit: int = 500) -> list[dict]:
    """Panel uchun izohlar yoki like'lar (eng yangisi birinchi). Mijoz bazada bo'lsa — ismi va telefoni ham."""
    q = (
        select(model, Story.file, Story.media_type, Client.id, Client.full_name, Client.phone)
        .join(Story, Story.id == model.story_id)
        .outerjoin(Client, Client.telegram_id == model.telegram_id)
        .order_by(model.id.desc())
        .limit(limit)
    )
    if story_id is not None:
        q = q.where(model.story_id == story_id)
    out = []
    for row, file, media, client_id, client_name, phone in (await session.execute(q)).all():
        out.append({
            "id": row.id, "story_id": row.story_id, "story_file": file, "story_media_type": media.value,
            "telegram_id": row.telegram_id, "author_name": row.author_name, "username": row.username,
            "text": getattr(row, "text", None), "created_at": row.created_at,
            "client_id": client_id, "client_name": client_name, "client_phone": phone,
        })
    return out


async def delete_comment(session: AsyncSession, comment_id: int, *, user: User) -> None:
    comment = await session.get(StoryComment, comment_id)
    if comment is None:
        raise NotFound("Izoh topilmadi")
    audit(session, action="story.comment_delete", entity="story", entity_id=comment.story_id, user_id=user.id,
          old={"comment_id": comment.id, "telegram_id": comment.telegram_id, "text": comment.text})
    await session.delete(comment)
