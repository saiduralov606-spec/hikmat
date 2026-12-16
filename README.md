# Hikmat Travel — Umra bron va boshqaruv tizimi

To'liq reja: [docs/Hikmat_Travel_Tizim_Rejasi.md](docs/Hikmat_Travel_Tizim_Rejasi.md)

| Papka | Nima | Holat |
|---|---|---|
| `backend/` | FastAPI + PostgreSQL + worker | API tayyor; worker: muddati o'tgan bronlarni bekor qilish, mijozga bot xabarlari |
| `bot/` | Telegram bot (aiogram) | /start, telefon orqali bog'lash, referal, paketlar, aloqa |
| `miniapp/` | Mijozlar uchun Mini App (React + Tailwind) | katalog, paket sahifasi, bron formasi (Telegram orqali kirish), "Mening safarim", hujjat yuklash |
| `panel/` | Admin va agent paneli (React + Vite) | kirish, dashboard, bronlar, to'lovlar, mijozlar, paketlar va guruhlar, yo'lovchilar va hujjatlar, agentlar va komissiyalar, hisobotlar, sozlamalar — barcha bo'limlar tayyor |

## Lokal ishga tushirish (Windows, Docker'siz)

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt

python dev_db.py                  # PostgreSQL'ni ishga tushiradi, .env yaratadi
python -m alembic upgrade head    # jadvallarni yaratadi
python -m app.cli create-user --role director --phone 901234567 --name "Ism Familiya"
python run_dev.py                 # http://127.0.0.1:8000/docs
python -m app.worker.main         # fon vazifalari: muddati o'tgan bronlar, bot xabarlari (alohida oynada)
```

Kompyuter qayta yoqilgandan keyin `python dev_db.py` ni yana ishga tushiring.

Demo ma'lumot (bo'sh bazaga, boshliqqa ko'rsatish uchun):

```bash
python -m app.seed_demo           # loginlar va parol ekranga chiqadi
```

### Panel

```bash
cd panel
npm install
npm run dev                       # http://localhost:5173 (backend 8000-portda ishlab turishi kerak)
```

Telefondan ko'rish: kompyuter bilan bir Wi-Fi tarmog'ida `npm run dev` ko'rsatgan `Network:` manzilini oching.

> **Nega Docker'siz?** Bu kompyuterda WSL o'rnatilmagan, Docker Desktop esa usiz ishlamaydi.
> Smart App Control `asyncpg`/`psycopg-binary` DLL'larini bloklaydi, shuning uchun lokalda
> psycopg toza Python rejimida `pgserver` bilan kelgan `libpq.dll` orqali ishlaydi (`app/db.py`).
> Serverda (Linux) hammasi odatdagidek Docker Compose bilan ishlaydi.

### Mini App

```bash
cd miniapp
npm install
npm run dev                       # http://localhost:5174 (komponentlar namunasi: /ui)
```

Ranglar, shrift va o'lchamlar `docs/design/DESIGN.md` dan olingan (`tailwind.config.js`).

**Telegram ichida sinash.** Telegram Mini App'ni faqat `https://` manzil orqali ochadi. Lokalda vaqtinchalik tunnel ishlatiladi (Cloudflare, akkauntsiz):

```bash
cloudflared tunnel --url http://localhost:5174   # https://xxxx.trycloudflare.com manzilini beradi
```

Shu manzilni `backend/.env` dagi `MINIAPP_URL=` ga yozing va botni qayta ishga tushiring: botdagi "Ilova" menyusi va "Ilovani ochish" tugmasi Mini App'ni ochadi. Tunnel har safar yangi manzil beradi, shuning uchun qayta ishga tushirganda `MINIAPP_URL` ni ham yangilang. Tunnel orqali faqat Mini App ishlatadigan API yo'llari ochiq (`vite.config.ts`), panel va `/internal/*` tashqaridan ko'rinmaydi.

### Bot

`BOT_TOKEN` va `BOT_USERNAME` ni `backend/.env` ga yozing (bot o'sha faylni o'qiydi, kalitlar takrorlanmaydi).

```bash
cd bot
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python -m hikmat_bot              # backend 8000-portda ishlab turishi kerak
python -m pytest -q               # Telegram'ga ulanmasdan tekshiradi
```

Ixtiyoriy: `MINIAPP_URL` (faqat `https://`) — "Ilovani ochish" tugmasi; `OFFICE_PHONE`, `OFFICE_ADDRESS` — "Aloqa" bo'limi.

## Testlar

```bash
cd backend
python -m pytest -q
```

Testlar vaqtinchalik haqiqiy PostgreSQL'da ishlaydi va sxemani migratsiya orqali yaratadi.

## Serverda (Docker Compose)

Xizmatlar: `db`, `backend` (ishga tushganda migratsiya qiladi), `worker`, `bot`, `nginx` (Mini App va panelni yig'ib beradi, `/api` → backend, HTTPS).

Birinchi marta:

```bash
cp .env.example .env    # qiymatlarni to'ldiring, APP_DOMAIN / PANEL_DOMAIN ham
mkdir -p certbot/www
# HTTPS sertifikati (80-port bo'sh bo'lishi kerak, ya'ni nginx hali ishlamayotgan bo'lsin)
sudo docker run --rm -p 80:80 -v /etc/letsencrypt:/etc/letsencrypt -v /var/lib/letsencrypt:/var/lib/letsencrypt \
  certbot/certbot certonly --standalone --non-interactive --agree-tos --register-unsafely-without-email \
  --cert-name hikmat -d "$APP_DOMAIN" -d "$PANEL_DOMAIN"
sudo docker compose up -d --build
sudo docker compose exec backend python -m app.cli create-user --role director --phone ... --name "..."
```

Kod yangilanganda: `sh deploy/deploy.sh` (zaxira → build → migratsiya → `/health` tekshiruvi).

### CI/CD (GitHub Actions)

[.github/workflows/ci-cd.yml](.github/workflows/ci-cd.yml): har bir push va PR'da backend va bot testlari, panel lint, miniapp/panel build, Docker image'lar build qilinadi. `main` ga push bo'lsa va hammasi o'tsa, kod `rsync` bilan serverga yuboriladi va `deploy/deploy.sh` ishga tushadi. Serverdagi `.env` va `certbot/` ga tegilmaydi.

Repo → Settings → Secrets and variables → Actions: `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_SSH_KEY` (alohida deploy kaliti, `hikmat.pem` emas), `DEPLOY_KNOWN_HOSTS` (`ssh-keyscan <IP>`), `PANEL_URL`. Loglar: `sudo docker compose logs -f backend`.

Cron (root): `deploy/renew-cert.sh` (sertifikat yangilash) va `deploy/backup.sh` (har kecha `pg_dump` + `uploads`, 14 kun, `~/backups`).

Haqiqiy domen olinganda: DNS'da ikkala subdomenni server IP'siga yo'naltiring, `.env` dagi `APP_DOMAIN`, `PANEL_DOMAIN`, `MINIAPP_URL`, `PANEL_URL` ni almashtiring, sertifikatni yangi domenlar bilan qayta oling (`--cert-name hikmat` o'sha qoladi, `docker compose stop nginx` dan keyin) va `sudo docker compose up -d`.

⚠️ `PASSPORT_ENC_KEY` ni yo'qotmang va o'zgartirmang: busiz bazadagi pasport raqamlarini o'qib bo'lmaydi.
