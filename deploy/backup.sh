#!/bin/sh
# Har kecha: baza (pg_dump) + hujjat fayllari (uploads volume). 14 kundan eskilari o'chiriladi.
# Muhim: bu nusxalar shu serverning o'zida turadi. Server yo'qolsa ular ham yo'qoladi,
# shuning uchun vaqti-vaqti bilan boshqa joyga (masalan, S3 yoki kompyuterga) ko'chirib turing.
set -e
cd "$(dirname "$0")/.."

BACKUP_DIR="${BACKUP_DIR:-$HOME/backups}"
KEEP_DAYS="${KEEP_DAYS:-14}"
STAMP="$(date +%Y%m%d_%H%M)"
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' \
  > "$BACKUP_DIR/db_$STAMP.dump"

docker compose exec -T backend tar -czf - -C /app uploads \
  > "$BACKUP_DIR/uploads_$STAMP.tar.gz"

find "$BACKUP_DIR" -type f \( -name 'db_*.dump' -o -name 'uploads_*.tar.gz' \) -mtime +"$KEEP_DAYS" -delete
echo "Zaxira tayyor: $BACKUP_DIR (db_$STAMP.dump, uploads_$STAMP.tar.gz)"
