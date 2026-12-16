"""Paket rasmlari (Mini App katalogi va paket sahifasi uchun).

Pasport fayllaridan farqli, bu rasmlar ochiq: katalogni hamma ko'radi, shuning uchun
`GET /public/photos/{nom}` orqali imzosiz beriladi. Fayllar alohida papkada turadi
(`<STORAGE_DIR>/package_photos/`), hujjatlar bilan aralashmaydi.

Yuklangan rasm qayta ishlanadi: telefon rasmi (3–8 MB, 4000 px) Mini App'da sekin ochiladi,
shuning uchun eng uzun tomoni 1600 px gacha kichraytiriladi va JPEG ga o'tkaziladi.
Qayta saqlashda EXIF (GPS joylashuv, telefon modeli) tushib qoladi.
"""

import io
import re
import secrets
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.audit import audit
from app.models import Package, User
from app.services import storage
from app.services.errors import Conflict, NotFound, ServiceError

MAX_PHOTOS = 8
MAX_SIDE = 1600
JPEG_QUALITY = 82
# Juda katta o'lchamli "rasm-bomba" xotirani to'ldirmasin (40 megapiksel yetarli)
Image.MAX_IMAGE_PIXELS = 40_000_000

NAME_RE = re.compile(r"^[0-9a-f]{32}\.jpg$")
SUBDIR = "package_photos"


def photos_dir() -> Path:
    return Path(get_settings().storage_dir).resolve() / SUBDIR


def path_of(name: str) -> Path:
    """Ochiq URL dagi nomdan fayl yo'li. Nom qat'iy tekshiriladi: boshqa faylga yetib bo'lmaydi."""
    if not NAME_RE.fullmatch(name):
        raise NotFound("Rasm topilmadi")
    return photos_dir() / name


def process_image(data: bytes, max_side: int = MAX_SIDE) -> bytes:
    detected = storage.detect_type(data)
    if detected is None or detected[0] == "application/pdf":
        raise ServiceError("Faqat JPG, PNG yoki WEBP rasm yuklash mumkin")
    try:
        with Image.open(io.BytesIO(data)) as img:
            img = ImageOps.exif_transpose(img)  # telefonda burilgan rasm to'g'ri turadi
            if img.mode not in ("RGB", "L"):
                # Shaffof PNG oq fonga qo'yiladi (JPEG shaffoflikni bilmaydi)
                bg = Image.new("RGB", img.size, (255, 255, 255))
                rgba = img.convert("RGBA")
                bg.paste(rgba, mask=rgba.getchannel("A"))
                img = bg
            img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            img.convert("RGB").save(out, "JPEG", quality=JPEG_QUALITY, optimize=True, progressive=True)
            return out.getvalue()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError):
        raise ServiceError("Rasmni o'qib bo'lmadi. Boshqa rasm tanlang") from None


def _check_size(data: bytes) -> None:
    if not data:
        raise ServiceError("Fayl bo'sh")
    if len(data) > get_settings().max_upload_mb * 1024 * 1024:
        raise ServiceError(f"Rasm {get_settings().max_upload_mb} MB dan katta")


def _save(jpeg: bytes) -> str:
    name = f"{secrets.token_hex(16)}.jpg"
    folder = photos_dir()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(jpeg)
    return name


async def add_photo(session: AsyncSession, package: Package, data: bytes, user: User) -> Package:
    _check_size(data)
    photos = list(package.photos or [])
    if len(photos) >= MAX_PHOTOS:
        raise Conflict(f"Bir paketga ko'pi bilan {MAX_PHOTOS} ta rasm")

    jpeg = process_image(data)
    name = _save(jpeg)

    package.photos = [*photos, name]  # yangi ro'yxat: JSONB o'zgargani SQLAlchemy'ga ko'rinadi
    audit(session, action="package.photo_add", entity="package", entity_id=package.id,
          user_id=user.id, new={"photo": name, "size": len(jpeg)})
    return package


async def replace_photo(
    session: AsyncSession, package: Package, name: str, data: bytes, user: User
) -> Package:
    """Rasmni o'sha o'rnida almashtirish (qayta kesilganda): tartib va asosiy rasm saqlanadi.

    Nom yangi bo'ladi — brauzer va Telegram eski rasmni keshdan ko'rsatib qolmasin.
    """
    photos = list(package.photos or [])
    if name not in photos:
        raise NotFound("Rasm topilmadi")
    _check_size(data)
    new_name = _save(process_image(data))
    package.photos = [new_name if p == name else p for p in photos]
    audit(session, action="package.photo_replace", entity="package", entity_id=package.id,
          user_id=user.id, old={"photo": name}, new={"photo": new_name})
    if NAME_RE.fullmatch(name):
        path_of(name).unlink(missing_ok=True)
    return package


async def remove_photo(session: AsyncSession, package: Package, name: str, user: User) -> Package:
    photos = list(package.photos or [])
    if name not in photos:
        raise NotFound("Rasm topilmadi")
    package.photos = [p for p in photos if p != name]
    audit(session, action="package.photo_remove", entity="package", entity_id=package.id,
          user_id=user.id, old={"photo": name})
    if NAME_RE.fullmatch(name):
        path_of(name).unlink(missing_ok=True)
    return package


async def make_cover(session: AsyncSession, package: Package, name: str, user: User) -> Package:
    """Asosiy rasm — ro'yxatdagi birinchisi: katalog kartasida va paket sahifasida shu chiqadi."""
    photos = list(package.photos or [])
    if name not in photos:
        raise NotFound("Rasm topilmadi")
    package.photos = [name, *(p for p in photos if p != name)]
    audit(session, action="package.photo_cover", entity="package", entity_id=package.id,
          user_id=user.id, new={"photo": name})
    return package
