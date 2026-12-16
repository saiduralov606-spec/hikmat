"""Lokal ishga tushirish (Windows, Docker'siz):

    python dev_db.py                 # baza va .env (kompyuter qayta yoqilgandan keyin ham)
    python -m alembic upgrade head   # jadvallar
    python run_dev.py                # http://127.0.0.1:8000/docs

Serverda buning o'rniga docker compose ishlatiladi.
"""

import sys

import uvicorn

import app.db  # noqa: F401  — Windows'da libpq yo'lini sozlaydi
from app.core.runtime import run

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    server = uvicorn.Server(uvicorn.Config("app.main:app", host="127.0.0.1", port=port))
    run(server.serve())
