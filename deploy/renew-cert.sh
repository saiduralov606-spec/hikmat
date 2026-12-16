#!/bin/sh
# HTTPS sertifikatini yangilaydi (muddatiga 30 kundan kam qolgandagina) va nginx'ni qayta o'qitadi.
# Cron: har kuni 03:30 da (crontab -l ga qarang).
set -e
cd "$(dirname "$0")/.."

docker run --rm \
  -v /etc/letsencrypt:/etc/letsencrypt \
  -v /var/lib/letsencrypt:/var/lib/letsencrypt \
  -v "$(pwd)/certbot/www:/var/www/certbot" \
  certbot/certbot renew --quiet --webroot -w /var/www/certbot "$@"

docker compose exec -T nginx nginx -s reload
