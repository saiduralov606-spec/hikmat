from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    jwt_secret: str
    access_token_minutes: int = 60
    refresh_token_days: int = 30
    passport_enc_key: str

    bot_token: str = ""
    # Referal havola uchun: t.me/<bot_username>?start=ag_<kod>
    bot_username: str = ""
    # Bot -> backend ichki so'rovlari uchun (kontakt bog'lash). Tashqariga berilmaydi.
    internal_api_key: str = ""
    # initData shu muddatdan eski bo'lsa qabul qilinmaydi
    telegram_auth_max_age_seconds: int = 24 * 3600

    miniapp_url: str = ""
    # Mini App "Yordam" sahifasi va botdagi "Aloqa" uchun. Bo'sh bo'lsa ko'rsatilmaydi.
    office_phone: str = ""
    office_address: str = ""
    panel_url: str = ""

    timezone: str = "Asia/Tashkent"

    # Hujjat fayllari (pasport, rasm, viza). Ochiq papka EMAS: fayl faqat imzolangan havola orqali beriladi.
    # Serverda O'zbekistondagi diskda turadi (rejadagi 15.2).
    storage_dir: str = "uploads"
    max_upload_mb: int = 10
    # Istoriya videosi (Mini App) — yuklanadigan asl fayl; serverda 720p MP4 ga siqiladi.
    # Nginx'dagi client_max_body_size bundan katta bo'lishi kerak.
    max_story_video_mb: int = 100
    file_link_minutes: int = 5

    # Login urinishlari: 5 ta xatodan keyin 15 daqiqa blok
    login_max_attempts: int = 5
    login_block_minutes: int = 15

    @field_validator("jwt_secret")
    @classmethod
    def _secret_long_enough(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError("JWT_SECRET kamida 32 belgi bo'lishi kerak")
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
