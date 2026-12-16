# Hikmat Travel — loyiha qoidalari (AI yordamchi uchun)

To'liq reja, sxemalar va baza tuzilmasi: `docs/Hikmat_Travel_Tizim_Rejasi.md`.
Har bir yangi vazifadan oldin o'sha fayldagi tegishli bo'limni o'qi.
Dizayn: docs/design/DESIGN.md va docs/design/screens/*.png. Frontend bo'yicha har bir ishdan oldin shularni ko'r. source/*.dc.html faqat namuna, ishga tushmaydi.

Dizayn: `docs/design/DESIGN.md` va `docs/design/screens/*.png`. Frontend (`miniapp/`, `panel/`) bo'yicha har bir ishdan oldin shularni ko'r. Ranglar, shrift va komponentlar aynan o'sha yerdagidek bo'lsin. `docs/design/source/*.dc.html` faqat namuna, ular ishga tushmaydi.

## Loyiha nima
Hikmat Umra Travel (Toshkent) uchun boshqaruv tizimi. Bitta backend va bitta baza, uch xil kirish:
- `miniapp/` — mijozlar uchun Telegram Mini App
- `panel/` — admin va agentlar uchun bitta web ilova (menyu rolga qarab o'zgaradi)
- `bot/` — Telegram bot (/start, referal kod, Mini App tugmasi, AI yordamchi)
- `backend/` — FastAPI API va `backend/app/worker/` (APScheduler fon vazifalari)

## Texnologiyalar
- Python 3.12, FastAPI, SQLAlchemy 2 (async), Alembic, Pydantic v2, PostgreSQL
- aiogram 3, APScheduler 3.x (`>=3.10,<4`)
- React + Vite + TypeScript, shadcn/ui, Recharts, Telegram WebApp SDK
- Docker Compose, Nginx
- n8n ishlatilmaydi. Fon vazifalari faqat worker orqali bajariladi.

## Buyruqlar
```bash
docker compose up -d db                  # faqat baza
cd backend && uvicorn app.main:app --reload
cd backend && alembic revision --autogenerate -m "izoh" && alembic upgrade head
cd backend && pytest
cd backend && python -m app.worker.main  # worker
cd miniapp && npm run dev
cd panel && npm run dev
docker compose up -d --build             # hammasi
```

## Kod qoidalari
- Kod, o'zgaruvchi va fayl nomlari **inglizcha**, foydalanuvchiga ko'rinadigan matnlar **o'zbekcha (lotin)**.
- Biznes mantiq faqat `backend/app/services/` ichida bo'ladi. Routerlar (`api/`) ingichka: tekshiradi, servisni chaqiradi, javob qaytaradi.
- Pul faqat `Decimal` / `numeric` bo'ladi, hech qachon `float` emas. Summa bilan birga valyuta ham saqlanadi.
- Vaqt bazada `timestamptz` (UTC) da saqlanadi, foydalanuvchiga `Asia/Tashkent` da ko'rsatiladi.
- Model o'zgarsa, albatta Alembic migratsiyasi yoziladi. Bazani qo'lda o'zgartirma.
- Sirlar faqat `.env` dan olinadi (`app/config.py`). `.env` hech qachon Git'ga tushmaydi.

## Muhim biznes qoidalari (buzilmasin)
1. **Ruxsatlar backendda tekshiriladi** (`core/permissions.py`). Frontendda tugmani yashirish yetarli emas.
2. **Agent faqat o'z ma'lumotini ko'radi:** agent so'rovlari har doim `agent_id` bo'yicha backendda filtrlanadi.
3. **Mini App autentifikatsiyasi:** Telegram `initData` imzosi bot tokeni bilan backendda tekshiriladi. Frontenddan kelgan `telegram_id` ga ishonilmaydi.
4. **Joy band qilish** bitta tranzaksiyada `SELECT ... FOR UPDATE` bilan bajariladi (rejadagi 8.8-bo'lim). Ikki kishi bitta joyni ololmasligi kerak.
5. **To'lovlar o'chirilmaydi.** Faqat `rejected` yoki `refunded` qilinadi, sababi yoziladi.
6. To'lov tasdiqlanganda bronning `payment_status` qayta hisoblanadi. To'liq to'lansa, komissiya hisoblanadi (`commission_service`).
7. Bron narxi (`total_price`) bron vaqtida yoziladi va keyin paket narxi o'zgarsa ham o'zgarmaydi.
8. Pul, bron holati, hujjat va rollarga oid har bir o'zgarish `audit_log` ga yoziladi.
9. Pasport fayllari ochiq havolasiz saqlanadi va faqat qisqa muddatli imzolangan URL orqali beriladi.
10. Worker bitta eslatmani ikki marta yubormasligi kerak: yuborishdan oldin `notifications` jadvali tekshiriladi.

## Ish tartibi
- Rejadagi bosqichlar bo'yicha ishlanadi (13-bo'lim). Bitta vaqtda bitta funksiya qilinadi.
- Funksiya tugagach, rejadagi checklistda `- [x]` qilib belgilanadi.
- Bron, to'lov, komissiya va joy band qilish servislari uchun albatta `pytest` testi yoziladi.
- Rejaga zid narsa kerak bo'lsa, avval so'ra, keyin qil.
