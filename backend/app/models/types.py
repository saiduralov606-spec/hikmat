from enum import StrEnum

from cryptography.fernet import Fernet
from sqlalchemy import Enum, String, Text
from sqlalchemy.types import TypeDecorator

from app.config import get_settings


_ENUMS: dict[str, Enum] = {}


def pg_enum(enum_cls: type[StrEnum], name: str) -> Enum:
    """PostgreSQL ENUM; bazaga Python nomi emas, qiymati yoziladi.

    Bir nomli tur (masalan `currency`) bir nechta jadvalda ishlatilsa ham
    bitta obyekt qaytariladi, aks holda bazada ikki marta yaratilishga urinadi.
    """
    if name not in _ENUMS:
        _ENUMS[name] = Enum(enum_cls, name=name, values_callable=lambda e: [m.value for m in e])
    return _ENUMS[name]


class EncryptedString(TypeDecorator):
    """Bazada Fernet bilan shifrlangan holda saqlanadi (pasport raqami uchun).

    Shifrlangan qiymat bo'yicha qidirib bo'lmaydi — bu atayin shunday.
    """

    impl = Text
    cache_ok = True

    @staticmethod
    def _fernet() -> Fernet:
        return Fernet(get_settings().passport_enc_key.encode())

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return self._fernet().encrypt(value.encode()).decode()

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return self._fernet().decrypt(value.encode()).decode()


Phone = String(20)
