"""Sozlamalar muhit o'zgaruvchilaridan. Lokal ishlaganda backend/.env ham o'qiladi (kalitlar takrorlanmasin)."""

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_env_files() -> None:
    candidates = [os.environ.get("BOT_ENV_FILE"), ROOT / ".env", ROOT.parent / "backend" / ".env"]
    for path in candidates:
        if not path or not Path(path).is_file():
            continue
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Config:
    bot_token: str
    backend_url: str
    internal_api_key: str
    miniapp_url: str  # bo'sh bo'lsa "Ilovani ochish" tugmasi ko'rsatilmaydi (Mini App faqat HTTPS)
    office_phone: str
    office_address: str


def load_config() -> Config:
    _load_env_files()
    token = os.environ.get("BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("BOT_TOKEN berilmagan (backend/.env yoki muhit o'zgaruvchisi)")
    miniapp = os.environ.get("MINIAPP_URL", "").strip()
    if miniapp and not miniapp.startswith("https://"):
        miniapp = ""  # Telegram Mini App'ni faqat HTTPS manzilda ochadi
    return Config(
        bot_token=token,
        backend_url=os.environ.get("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/"),
        internal_api_key=os.environ.get("INTERNAL_API_KEY", ""),
        miniapp_url=miniapp,
        office_phone=os.environ.get("OFFICE_PHONE", "").strip(),
        office_address=os.environ.get("OFFICE_ADDRESS", "").strip(),
    )
