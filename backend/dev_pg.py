"""Faqat lokal ishlab chiqish va testlar uchun: pgserver'ni ishonchli ishga tushirish.

pgserver PostgreSQL ishga tushishini qat'iy 10 soniya kutadi. Bu kompyuterda (Windows Defender,
yuklama) start ba'zan 10 soniyadan oshadi — shuning uchun kutish vaqti 90 soniyaga uzaytiriladi.
Ma'lumot papkasi OneDrive'dan TASHQARIDA turadi: OneDrive baza fayllarini sinxronlashga urinib,
hammasini sekinlashtiradi va fayllarni buzishi mumkin.
"""

import os
from pathlib import Path

import pgserver
from pgserver import postgres_server

START_TIMEOUT = 90
BASE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "hikmat-dev"

_orig_pg_ctl = postgres_server.pg_ctl


def _pg_ctl_patient(*args, **kwargs):
    if "timeout" in kwargs and kwargs["timeout"] is not None:
        kwargs["timeout"] = max(kwargs["timeout"], START_TIMEOUT)
    return _orig_pg_ctl(*args, **kwargs)


postgres_server.pg_ctl = _pg_ctl_patient


def get_server(name: str) -> "pgserver.PostgresServer":
    """name: "pgdata" (dev) yoki "pgdata-test" (testlar). Server jarayon tugagach ham ishlab turadi."""
    path = BASE / name
    path.parent.mkdir(parents=True, exist_ok=True)
    return pgserver.get_server(path, cleanup_mode=None)
