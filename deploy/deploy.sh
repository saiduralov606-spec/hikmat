#!/bin/sh
# Serverda ishlaydi (GitHub Actions yoki qo'lda: sh ~/hikmat/deploy/deploy.sh).
# Zaxira nusxa -> build -> ishga tushirish (backend o'zi migratsiya qiladi) -> /health tekshiruvi.
set -e
cd "$(dirname "$0")/.."

[ -f .env ] || { echo "XATO: .env topilmadi ($(pwd)/.env)"; exit 1; }

# Migratsiyadan oldin zaxira (baza ishlab turgan bo'lsa)
if [ -n "$(docker compose ps -q --status running db 2>/dev/null)" ]; then
  BACKUP_DIR="${BACKUP_DIR:-$HOME/backups}" sh deploy/backup.sh
fi

docker compose up -d --build --remove-orphans
docker image prune -f >/dev/null

echo "Backend tekshirilmoqda..."
i=0
while [ $i -lt 45 ]; do
  if docker compose exec -T backend python -c \
      "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" \
      >/dev/null 2>&1; then
    docker compose ps --format "table {{.Service}}\t{{.Status}}"
    echo "Deploy muvaffaqiyatli."
    exit 0
  fi
  i=$((i + 1))
  sleep 2
done

echo "XATO: backend 90 soniyada javob bermadi"
docker compose ps
docker compose logs --tail 60 backend
exit 1
