"""Hujjat fayllarini saqlash.

Hozircha serverning o'z diski (Docker volume). Keyin S3 ga o'tilsa, faqat shu fayl o'zgaradi.
Fayl nomi tasodifiy: mijoz ismi yoki pasport raqami yo'lda ko'rinmaydi.
"""

import secrets
from datetime import date
from pathlib import Path

from app.config import get_settings

# Ruxsat etilgan turlar faylning o'zidan (birinchi baytlaridan) aniqlanadi, nomi yoki
# brauzer yuborgan Content-Type ga ishonilmaydi.
_SIGNATURES: list[tuple[bytes, int, str, str]] = [
    (b"\xff\xd8\xff", 0, "image/jpeg", "jpg"),
    (b"\x89PNG\r\n\x1a\n", 0, "image/png", "png"),
    (b"%PDF-", 0, "application/pdf", "pdf"),
    (b"WEBP", 8, "image/webp", "webp"),
]


def detect_type(data: bytes) -> tuple[str, str] | None:
    for sig, offset, mime, ext in _SIGNATURES:
        if data[offset : offset + len(sig)] == sig:
            if mime == "image/webp" and not data.startswith(b"RIFF"):
                continue
            return mime, ext
    return None


def _root() -> Path:
    return Path(get_settings().storage_dir).resolve()


def save(data: bytes, ext: str) -> str:
    today = date.today()
    key = f"{today:%Y/%m}/{secrets.token_hex(16)}.{ext}"
    path = _root() / key
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return key


def path_of(key: str) -> Path:
    root = _root()
    path = (root / key).resolve()
    if root not in path.parents:  # "../" bilan tashqariga chiqib bo'lmaydi
        raise ValueError("noto'g'ri fayl kaliti")
    return path
