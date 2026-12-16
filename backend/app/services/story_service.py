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

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.audit import audit
from app.models import Package, Story, User
from app.models.enums import StoryMedia
from app.services import storage, story_media
from app.services.story_media import Edit
from app.services.errors import NotFound, ServiceError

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
