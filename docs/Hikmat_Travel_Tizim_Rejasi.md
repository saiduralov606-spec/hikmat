# HIKMAT TRAVEL — Mini ilova va boshqaruv tizimi
### To'liq loyiha rejasi: 0 dan oxirigacha

> **VS Code'da ko'rish uchun:** `Markdown Preview Mermaid Support` kengaytmasini o'rnating, keyin `Ctrl + Shift + V` bosing. Shunda barcha sxemalar rasm bo'lib ko'rinadi.
>
> Bu faylni loyiha papkasidagi `docs/` ichiga qo'ying. Kod yozayotganda AI yordamchiga (Claude Code, Copilot) kontekst sifatida ham berishingiz mumkin.

---

## Mundarija

1. [Loyiha haqida](#1-loyiha-haqida)
2. [Boshliq uchun qiymat](#2-boshliq-uchun-qiymat)
3. [Foydalanuvchilar va rollar](#3-foydalanuvchilar-va-rollar)
4. [Funksiyalar](#4-funksiyalar)
5. [Umumiy arxitektura](#5-umumiy-arxitektura)
6. [Texnologiyalar](#6-texnologiyalar)
7. [Ma'lumotlar bazasi](#7-malumotlar-bazasi)
8. [Tizim qanday ishlaydi — jarayonlar](#8-tizim-qanday-ishlaydi--jarayonlar)
9. [Real hayotdagi ssenariy](#9-real-hayotdagi-ssenariy)
10. [API endpointlar](#10-api-endpointlar)
11. [Ekranlar ro'yxati](#11-ekranlar-royxati)
12. [Loyiha papka tuzilmasi](#12-loyiha-papka-tuzilmasi)
13. [Bosqichlar va vazifalar](#13-bosqichlar-va-vazifalar)
14. [Xavfsizlik](#14-xavfsizlik)
15. [Shaxsiy ma'lumotlar (huquqiy)](#15-shaxsiy-malumotlar-huquqiy)
16. [Deploy va zaxira nusxa](#16-deploy-va-zaxira-nusxa)
17. [Boshliqqa taqdimot](#17-boshliqqa-taqdimot)
18. [Boshliqqa beriladigan savollar](#18-boshliqqa-beriladigan-savollar)

---

## 1. Loyiha haqida

**Hozirgi holat:** Hikmat Umra Travel'da yagona tizim yo'q. Mijozlar, to'lovlar va hujjatlar turli joylarda (daftar, Excel, Telegram chatlar) yuritiladi.

**Maqsad:** bitta tizim, uch xil kirish:

| Kim | Qayerdan kiradi | Nima qiladi |
|---|---|---|
| **Mijoz** | Telegram Mini App | Paket tanlaydi, bron qiladi, hujjat yuklaydi, to'lov va safar holatini ko'radi |
| **Agent** | Web kabinet | O'z mijozlarini yuritadi, bron qiladi, komissiyasini ko'radi |
| **Admin / Direktor** | Web panel | Hamma narsani boshqaradi va nazorat qiladi, hisobot oladi |

Hamma bitta baza bilan ishlaydi. Har kim faqat o'ziga ruxsat berilgan qismni ko'radi.

**Muhim qaror:** agent kabineti va admin panel **bitta web ilova** bo'ladi. Menyu rolga qarab o'zgaradi. Bu ikki marta ish qilmaslik uchun.

---

## 2. Boshliq uchun qiymat

Boshliqni texnologiya qiziqtirmaydi. Uni quyidagilar qiziqtiradi:

- 💰 **Pul qayerda?** Bugun va shu oyda qancha tushdi, kim qancha qarz.
- 🪑 **Joylar:** qaysi guruhda nechta joy bo'sh, qaysi biri to'ldi.
- 🤝 **Agentlar:** kim qancha sotdi, kimga qancha komissiya berish kerak.
- 📄 **Nazorat:** hujjati yoki vizasi tayyor bo'lmagan mijozlar.
- 📱 **Telefondan ko'rish:** hammasi bir qarashda ko'rinsin.
- 🔒 **Ishonch:** kim, qachon, nimani o'zgartirgani yozib boriladi (audit log).

➡️ Loyiha muvaffaqiyati **admin dashboard**ga bog'liq. Unga eng ko'p e'tibor bering.

---

## 3. Foydalanuvchilar va rollar

| Ruxsat | Direktor | Menejer | Kassir | Agent | Mijoz |
|---|:-:|:-:|:-:|:-:|:-:|
| Dashboard va moliyaviy hisobotlar | ✅ | ⚠️ qisman | ⚠️ kassa | ⚠️ o'ziniki | ❌ |
| Paket va guruh yaratish/o'zgartirish | ✅ | ✅ | ❌ | ❌ | ❌ |
| Barcha mijozlarni ko'rish | ✅ | ✅ | ✅ | ❌ | ❌ |
| O'z mijozlarini ko'rish | ✅ | ✅ | ✅ | ✅ | ❌ |
| Bron yaratish | ✅ | ✅ | ❌ | ✅ | ✅ o'ziga |
| To'lov kiritish | ✅ | ❌ | ✅ | ⚠️ tasdiq kutadi | ❌ |
| To'lovni tasdiqlash | ✅ | ❌ | ✅ | ❌ | ❌ |
| Hujjat tekshirish | ✅ | ✅ | ❌ | ❌ | ❌ |
| Hujjat yuklash | ✅ | ✅ | ❌ | ✅ | ✅ o'ziniki |
| Agent qo'shish, komissiya sozlash | ✅ | ❌ | ❌ | ❌ | ❌ |
| Komissiyani to'langan deb belgilash | ✅ | ❌ | ✅ | ❌ | ❌ |
| Rassilka (ommaviy xabar) | ✅ | ✅ | ❌ | ❌ | ❌ |
| Audit logni ko'rish | ✅ | ❌ | ❌ | ❌ | ❌ |
| Foydalanuvchi va rollarni boshqarish | ✅ | ❌ | ❌ | ❌ | ❌ |

> ⚠️ Ruxsatlar **backendda** tekshiriladi. Frontendda tugmani yashirish yetarli emas.

---

## 4. Funksiyalar

### 4.1 Mijoz — Telegram Mini App
- Umra paketlari katalogi: sana, narx, mehmonxonalar (Makka / Madina), kunlar soni, nimalar kiradi, rasmlar
- Paket va ketish sanasini (guruhni) tanlash, bo'sh joylar sonini ko'rish
- Xona turini tanlash (4, 3 yoki 2 kishilik): narx shunga qarab o'zgaradi
- Ariza qoldirish / joy band qilish (bir nechta yo'lovchi, masalan oila bilan)
- Shaxsiy ma'lumotlarga rozilik berish
- Har bir yo'lovchi uchun pasport rasmi va fotosurat yuklash
- **Mening safarim** sahifasi:
  - To'lov holati: jami, to'langan, qoldiq, to'lovlar tarixi
  - Safar holati: ariza → tasdiqlandi → hujjatlar → viza → chipta → safarda
  - Viza va chipta fayllarini yuklab olish
- Bot orqali eslatmalar: to'lov muddati, yetishmayotgan hujjat, ketish sanasi
- AI yordamchi: tez-tez beriladigan savollarga javob (mavjud bot shu yerga ulanadi)
- Menejerga bog'lanish tugmasi

### 4.2 Agent — web kabinet
- Faqat o'z mijozlari va bronlarini ko'radi
- Yangi mijoz qo'shish va bron yaratish
- Mijozdan olingan to'lovni kiritish (kassir tasdiqlaguncha `TASDIQ KUTILMOQDA` holatida turadi)
- Mijoz hujjatlarini yuklash
- Shaxsiy **referal havola**: mijoz shu havola orqali botga kirsa, avtomatik shu agentga biriktiriladi
- Statistika: shu oy nechta sotuv, qancha summa, qancha komissiya (hisoblangan / to'langan)

### 4.3 Admin panel
- **Dashboard:**
  - Bugungi / shu oydagi tushum
  - Umumiy qarzdorlik va qarzdorlar ro'yxati
  - Guruhlarning to'lish darajasi (progress bar)
  - Eng yaxshi agentlar reytingi
  - Hujjati yetishmayotgan mijozlar soni
  - Yaqinlashayotgan ketishlar
- **Paketlar va guruhlar:** yaratish, narx, joylar soni, sana, reys ma'lumoti, holat (ochiq / to'ldi / yopildi / ketdi)
- **Mijozlar (CRM):** qidiruv, filtr (guruh, agent, holat, qarzdorlik), mijoz kartasi (bronlar, to'lovlar, hujjatlar, izohlar)
- **Bronlar:** ro'yxat, holatni o'zgartirish, yo'lovchilar
- **To'lovlar va kassa:** to'lov kiritish, agent to'lovlarini tasdiqlash, chek rasmi, valyuta va kurs
- **Hujjatlar:** tekshirish navbati, qabul qilish / rad etish (sababi bilan)
- **Agentlar:** qo'shish, komissiya turi (foiz yoki belgilangan summa), komissiyalarni tasdiqlash va to'langan deb belgilash
- **Rassilka:** barcha mijozlarga yoki tanlangan guruhga bot orqali xabar
- **Hisobotlar:** Excelga eksport (guruh ro'yxati, to'lovlar, agentlar komissiyasi)
  - **Viza ro'yxati:** viza topshirish uchun guruh yo'lovchilari (pasportdagidek ism, tug'ilgan sana, pasport raqami va muddati)
  - **Rooming list:** mehmonxonaga yuboriladigan xonalar bo'yicha taqsimot (oila, erkak/ayol)
- **Foydalanuvchilar va rollar**
- **Audit log:** kim, qachon, nimani o'zgartirgan

---

## 5. Umumiy arxitektura

```mermaid
flowchart LR
    subgraph USERS["Foydalanuvchilar"]
        C["Mijoz<br/>Telegram Mini App"]
        A["Agent<br/>Web kabinet"]
        D["Direktor / Menejer / Kassir<br/>Web panel"]
    end

    BOT["Telegram Bot<br/>aiogram"]
    API["Backend API<br/>FastAPI"]
    DB[("PostgreSQL")]
    FS[("Fayl ombori<br/>pasport, viza, chek")]
    WORKER["Worker<br/>APScheduler: eslatmalar, rassilka"]
    PAY["Click / Payme"]
    AI["OpenAI<br/>AI yordamchi"]
    GS["Google Sheets<br/>eksport / zaxira"]

    C -->|"HTTPS + JWT"| API
    A -->|"HTTPS + JWT"| API
    D -->|"HTTPS + JWT"| API
    BOT -->|"Mini App tugmasi"| C
    BOT --> API
    API --> DB
    API --> FS
    PAY -->|"callback"| API
    API --> AI
    WORKER -->|"bazadan o'qiydi"| DB
    WORKER -->|"Bot API orqali xabar yuboradi"| BOT
    API -->|"kunlik eksport"| GS
```

**Asosiy tamoyil:** barcha mantiq (narx hisoblash, joy band qilish, komissiya) faqat **backendda** bajariladi. Mini App, panel va bot faqat API bilan gaplashadi.

---

## 6. Texnologiyalar

| Qism | Texnologiya | Nega |
|---|---|---|
| Backend / API | **Python + FastAPI** | Python bilasiz, tez, avtomatik hujjat (Swagger) |
| ORM va migratsiya | SQLAlchemy 2 + Alembic | Baza sxemasini versiyalab boshqarish |
| Baza | **PostgreSQL** | Pul va joylar uchun ishonchli, tranzaksiyalar bor |
| Bot | aiogram 3 | Zamonaviy, asinxron |
| Mini App | React + Vite + Telegram WebApp SDK | Telegram ichida ochiladi |
| Admin / agent panel | React + Vite + shadcn/ui (yoki Refine) | Tayyor jadval, forma va grafiklar |
| Grafiklar | Recharts | Dashboard uchun |
| Fon vazifalari | **APScheduler** (alohida `worker` servisi) | Python ichida, backend kodini qayta ishlatadi, qo'shimcha dastur kerak emas |
| Fayllar | Hozircha server diski (Docker volume), keyin kerak bo'lsa S3-mos storage | Ochiq havolasiz, vaqtinchalik imzolangan URL |
| Deploy | Docker Compose + Nginx + VPS | Bitta buyruq bilan ishga tushadi |
| Xatolarni kuzatish | Sentry | Xato bo'lsa darhol bilasiz |

**Google Sheets'dan PostgreSQL'ga o'tish:** Sheets pul va joylar uchun ishonchsiz, chunki ikki kishi bir vaqtda yozsa ma'lumot buziladi va huquqlarni cheklab bo'lmaydi. Sheets faqat kunlik eksport va zaxira uchun qoladi.

---

## 7. Ma'lumotlar bazasi

### 7.1 Bog'lanishlar sxemasi (ER)

```mermaid
erDiagram
    USERS ||--o| AGENTS : "agent profili"
    USERS ||--o{ AUDIT_LOG : "amallar"
    USERS ||--o{ BROADCASTS : "yuboradi"
    AGENTS ||--o{ CLIENTS : "olib kelgan"
    AGENTS ||--o{ BOOKINGS : "sotgan"
    AGENTS ||--o{ COMMISSIONS : "oladi"
    PACKAGES ||--o{ GROUPS : "ketish sanalari"
    GROUPS ||--o{ BOOKINGS : "joylar"
    CLIENTS ||--o{ BOOKINGS : "bron qiladi"
    BOOKINGS ||--|{ PASSENGERS : "yo'lovchilar"
    BOOKINGS ||--o{ PAYMENTS : "to'lovlar"
    BOOKINGS ||--o| COMMISSIONS : "komissiya"
    PASSENGERS ||--o{ DOCUMENTS : "hujjatlar"
    CLIENTS ||--o{ NOTIFICATIONS : "xabarlar"
```

### 7.2 Jadvallar

**users** — panelga kiradigan xodimlar va agentlar
| Maydon | Turi | Izoh |
|---|---|---|
| id | serial PK | |
| full_name | text | |
| phone | text, unique | Login uchun |
| password_hash | text | bcrypt |
| role | enum | `director`, `manager`, `cashier`, `agent` |
| telegram_id | bigint, null | Xodimga bot orqali xabar yuborish uchun |
| is_active | bool | |
| created_at | timestamptz | |

**agents**
| Maydon | Turi | Izoh |
|---|---|---|
| id | serial PK | |
| user_id | FK → users | |
| referral_code | text, unique | `t.me/HikmatBot?start=ag_XXXX` |
| commission_type | enum | `percent`, `fixed` |
| commission_value | numeric | Masalan 5 (%) yoki 100 ($) |
| is_active | bool | |

**clients** — mijozlar
| Maydon | Turi | Izoh |
|---|---|---|
| id | serial PK | |
| telegram_id | bigint, unique, null | Mini App orqali kelganlar uchun |
| full_name | text | |
| phone | text, index | `+998XXXXXXXXX` formatida saqlanadi. Mijozni topishning asosiy kaliti (8.6 ga qarang) |
| agent_id | FK → agents, null | Kim olib kelgan |
| source | enum | `bot`, `agent`, `office`, `instagram`, `other` |
| consent_at | timestamptz, null | Shaxsiy ma'lumotlarga rozilik vaqti |
| consent_version | text, null | Mijoz rozilik matnining qaysi versiyasiga rozi bo'lgani (15.3) |
| notes | text | Menejer izohlari |
| created_at | timestamptz | |

**packages** — Umra paketlari
| Maydon | Turi | Izoh |
|---|---|---|
| id | serial PK | |
| name | text | Masalan "Standart 14 kun" |
| description | text | |
| hotel_makkah, hotel_madinah | text | |
| nights_makkah, nights_madinah | int | |
| includes | jsonb | Viza, chipta, transfer, ovqat... |
| room_prices | jsonb | Bir kishi uchun narx, xona turiga qarab: `{"quad": 1450, "triple": 1550, "double": 1750}`. Guruhda alohida narx berilmasa shu ishlatiladi |
| currency | enum | `USD`, `UZS` |
| photos | jsonb | Rasm havolalari |
| is_active | bool | |

**groups** — aniq ketish sanalari
| Maydon | Turi | Izoh |
|---|---|---|
| id | serial PK | |
| package_id | FK → packages | |
| departure_date, return_date | date | |
| flight_info | text | Reys raqami, aeroport |
| total_seats | int | |
| reserved_seats | int | Band qilingan joylar |
| room_prices | jsonb | Bir kishi uchun narx, xona turiga qarab: `{"quad": 1450, "triple": 1550, "double": 1750}`. Bo'sh bo'lsa paket narxi ishlatiladi |
| status | enum | `open`, `full`, `closed`, `departed`, `finished` |

**bookings** — bronlar
| Maydon | Turi | Izoh |
|---|---|---|
| id | serial PK | |
| code | text, unique | Masalan `HT-2027-0001` |
| client_id | FK → clients | |
| group_id | FK → groups | |
| agent_id | FK → agents, null | |
| passengers_count | int | |
| room_type | enum | `quad`, `triple`, `double` (4, 3, 2 kishilik xona) |
| total_price | numeric | Bron vaqtidagi narx, keyin o'zgarmaydi: `room_prices[room_type] × passengers_count` |
| currency | enum | |
| status | enum | Safar holati (8.2 ga qarang) |
| payment_status | enum | `unpaid`, `partial`, `paid` |
| hold_until | timestamptz, null | Oldindan to'lov muddati. Oldindan to'lov tasdiqlangach null qilinadi |
| payment_due_date | date | To'liq to'lov muddati. Bron vaqtida hisoblanadi: `departure_date - N kun` (N sozlamalarda) |
| cancel_reason | text, null | Bekor qilingan bo'lsa sababi |
| notes | text, null | Mijoz yoki xodim izohi (masalan: aravacha kerak) |
| created_by | FK → users, null | Mijozning o'zi yaratgan bo'lsa null |
| created_at | timestamptz | |

**passengers** — bron ichidagi har bir odam
| Maydon | Turi | Izoh |
|---|---|---|
| id | serial PK | |
| booking_id | FK → bookings | |
| full_name | text | Pasportdagidek lotin harflarida |
| birth_date | date | |
| gender | enum | |
| passport_number | text | Shifrlangan holda saqlang |
| passport_expiry | date | **Ketish sanasidan** kamida 6 oy amal qilishi kerak. Bron va hujjat qabul qilishda avtomatik tekshiriladi |
| visa_status | enum | `not_started`, `submitted`, `issued`, `rejected`. Viza har bir yo'lovchiga alohida beriladi |
| visa_number | text, null | |
| room_no | text, null | Mehmonxonada xona taqsimoti uchun (rooming list) |

**payments**
| Maydon | Turi | Izoh |
|---|---|---|
| id | serial PK | |
| booking_id | FK → bookings | |
| kind | enum | `payment` (kirim), `refund` (mijozga qaytarilgan pul) |
| refund_of | FK → payments, null | Qaytarish qaysi to'lov bo'yicha ekani (ixtiyoriy) |
| amount | numeric | Har doim musbat. Yo'nalishni `kind` bildiradi |
| currency | enum | |
| rate_to_booking_currency | numeric | Masalan so'mda to'lansa, dollar kursi |
| method | enum | `cash`, `card`, `transfer`, `click`, `payme` |
| status | enum | `pending`, `confirmed`, `rejected` |
| receipt_file | text, null | Chek rasmi |
| external_id | text, null | Click/Payme tranzaksiya ID |
| received_by | FK → users, null | Kim qabul qildi |
| confirmed_by | FK → users, null | Kim tasdiqladi |
| comment | text | |
| created_at | timestamptz | |

> ❗ To'lov hech qachon **o'chirilmaydi** va summasi o'zgartirilmaydi. Xato kiritilgan bo'lsa sababi bilan `rejected` qilinadi.
>
> 💸 **Pul qaytarish** asl to'lovni o'zgartirmaydi. Alohida `kind = refund` yozuvi qo'shiladi: qancha, qachon, kim qaytargani. Shunda qisman qaytarish ham mumkin, kassa hisobotida esa chiqim o'z sanasida ko'rinadi.
>
> **To'langan summa** = Σ(tasdiqlangan `payment` × kurs) − Σ(tasdiqlangan `refund` × kurs)

**documents**
| Maydon | Turi | Izoh |
|---|---|---|
| id | serial PK | |
| passenger_id | FK → passengers | |
| type | enum | `passport`, `photo`, `vaccine` (meningit ACWY emlash sertifikati), `visa`, `ticket`, `other` |
| file_key | text | Storage ichidagi yo'l |
| status | enum | `pending`, `accepted`, `rejected` |
| reject_reason | text, null | |
| uploaded_by_client | bool | |
| reviewed_by | FK → users, null | |
| created_at | timestamptz | |

**commissions**
| Maydon | Turi | Izoh |
|---|---|---|
| id | serial PK | |
| agent_id | FK → agents | |
| booking_id | FK → bookings, unique | |
| amount | numeric | |
| status | enum | `calculated`, `approved`, `paid`, `cancelled` |
| paid_at | timestamptz, null | |

**notifications**
| Maydon | Turi | Izoh |
|---|---|---|
| id | serial PK | |
| client_id | FK → clients | |
| type | text | `payment_reminder`, `doc_missing`, `departure` ... |
| text | text | |
| booking_id | FK → bookings, null | |
| status | enum | `queued`, `sending`, `sent`, `failed` |
| payload | jsonb, null | Xabar tugmasi: `{"open": "/trip?b=12"}` |
| error | text, null | Telegram xatosi |
| created_at | timestamptz | Navbatga yozilgan vaqt |
| sent_at | timestamptz, null | Yuborilgan vaqt |

**broadcasts** — rassilka navbati
| Maydon | Turi | Izoh |
|---|---|---|
| id | serial PK | |
| text | text | Xabar matni |
| target | jsonb | Kimga: hamma, guruh_id, holat bo'yicha filtr |
| status | enum | `queued`, `sending`, `done`, `failed` |
| total, sent, failed | int | Natija hisoblagichlari |
| created_by | FK → users | |
| created_at, finished_at | timestamptz | |

**audit_log**
| Maydon | Turi | Izoh |
|---|---|---|
| id | bigserial PK | |
| user_id | FK → users, null | |
| action | text | `create`, `update`, `delete`, `login` |
| entity, entity_id | text, int | Masalan `payment`, 42 |
| old_value, new_value | jsonb | |
| ip | text | |
| created_at | timestamptz | |

---

## 8. Tizim qanday ishlaydi — jarayonlar

### 8.1 Mijoz ariza qoldirishi va bron qilishi

```mermaid
flowchart TD
    S(["Mijoz botda /start bosadi"]) --> R{"Agent referal havolasi orqalimi?"}
    R -- "Ha" --> RA["Mijoz shu agentga biriktiriladi"]
    R -- "Yo'q" --> RO["Mijoz ofisga biriktiriladi"]
    RA --> M["Ilovani ochish tugmasi: Mini App ochiladi"]
    RO --> M
    M --> K["Paketlar katalogi"]
    K --> P["Paket va ketish sanasini tanlaydi"]
    P --> J{"Guruhda bo'sh joy bormi?"}
    J -- "Yo'q" --> W["Kutish ro'yxati yoki boshqa sana taklifi"]
    J -- "Ha" --> F["Ism, telefon, yo'lovchilar soni"]
    F --> RZ["Shaxsiy ma'lumotlarga rozilik"]
    RZ --> B["Bron yaratiladi: holat YANGI<br/>joy 48 soatga band qilinadi"]
    B --> N1["Menejer yoki agentga xabar"]
    B --> N2["Mijozga tasdiq xabari va bron kodi"]
    N1 --> CALL["Menejer mijoz bilan bog'lanadi"]
    CALL --> PR{"Muddat ichida oldindan to'lov keldimi?"}
    PR -- "Ha" --> OK["Holat TASDIQLANDI"]
    PR -- "Yo'q" --> PEND{"Tasdiq kutayotgan to'lov bormi?<br/>masalan agent kiritgan"}
    PEND -- "Ha" --> KUT["Bron bekor qilinmaydi<br/>kassir tasdiqlashini kutadi"]
    KUT --> PR
    PEND -- "Yo'q" --> X["Bron avtomatik bekor bo'ladi<br/>joy bo'shatiladi"]
```

> 48 soat va oldindan to'lov summasi boshliq bilan kelishiladi va sozlamalarda o'zgartiriladigan qilinadi.
>
> **"Oldindan to'lov keldi"** degani: tasdiqlangan to'lovlar yig'indisi ≥ sozlamalardagi oldindan to'lov summasi (yoki foizi). Shu shart bajarilgach `hold_until = null` qilinadi.
>
> ⚠️ Agent yoki kassir to'lovni kiritgan, lekin hali tasdiqlanmagan (`pending`) bo'lsa, bron **bekor qilinmaydi**. Aks holda kassir kech tasdiqlasa, mijoz pul to'lagan bo'lsa ham joyini yo'qotadi. Kassir bunday to'lovni rad etsa va muddat o'tgan bo'lsa, bron keyingi tekshiruvda bekor bo'ladi.

### 8.2 Bron holatlari (safar holati)

To'lov holati bilan safar holati **alohida** yuritiladi, chunki real hayotda to'lov va hujjatlar parallel ketadi.

```mermaid
stateDiagram-v2
    [*] --> YANGI
    YANGI --> TASDIQLANDI : oldindan to'lov keldi
    YANGI --> BEKOR : muddat o'tdi yoki rad etdi
    TASDIQLANDI --> HUJJATLAR : hujjat yig'ish boshlandi
    HUJJATLAR --> VIZA_JARAYONIDA : hujjatlar to'liq
    VIZA_JARAYONIDA --> HUJJATLAR : hujjatda xato
    VIZA_JARAYONIDA --> VIZA_TAYYOR
    VIZA_TAYYOR --> CHIPTA_TAYYOR
    CHIPTA_TAYYOR --> SAFARDA : ketish kuni
    SAFARDA --> YAKUNLANDI : qaytish kuni
    TASDIQLANDI --> BEKOR : mijoz voz kechdi
    HUJJATLAR --> BEKOR : mijoz voz kechdi
    BEKOR --> [*]
    YAKUNLANDI --> [*]
```

`SAFARDA` va `YAKUNLANDI` ga o'tishni worker avtomatik bajaradi (`trip_status_update`, 8.10 ga qarang). Qolgan o'tishlarni menejer qo'lda qiladi.

**Bronni bekor qilish qoidasi** — qaysi holatdan va qaysi sabab bilan bekor qilinishidan qat'i nazar (muddat o'tdi, mijoz voz kechdi, menejer rad etdi), hammasi `booking_service.cancel_booking()` orqali **bitta tranzaksiyada** bajariladi:
1. Guruh qatori bloklanadi (`SELECT ... FOR UPDATE`), `reserved_seats -= passengers_count`.
2. Guruh `full` holatida bo'lsa va endi bo'sh joy paydo bo'lsa, `open` ga qaytariladi.
3. Agent komissiyasi bo'lsa va hali `paid` bo'lmasa, `cancelled` qilinadi. Komissiya allaqachon to'langan bo'lsa, direktorga ogohlantirish yuboriladi.
4. `cancel_reason` yoziladi, audit logga tushadi.
5. Mijoz to'lagan pul avtomatik qaytarilmaydi. Qaytarish kassir tomonidan alohida `refund` yozuvi bilan kiritiladi (7.2, `payments`).

**To'lov holati** avtomatik hisoblanadi (to'langan = tasdiqlangan kirimlar − tasdiqlangan qaytarishlar):
- `unpaid` — to'langan = 0
- `partial` — 0 < to'langan < jami
- `paid` — to'langan ≥ jami

> Qoida: bron to'liq to'lanmaguncha `CHIPTA_TAYYOR` ga o'tkazib bo'lmaydi (boshliq bilan kelishiladi).

**Viza — har bir yo'lovchiga alohida.** Bron holati butun oila uchun bitta, viza esa har bir yo'lovchiga alohida beriladi va bittasi rad etilishi mumkin. Shuning uchun `passengers.visa_status` alohida yuritiladi:
- Bron `VIZA_TAYYOR` ga faqat **barcha** yo'lovchilarda `visa_status = issued` bo'lganda o'tadi.
- Bitta yo'lovchining vizasi rad etilsa, menejerga ogohlantirish boradi. Keyin u bronni qisman bekor qiladi (yo'lovchi va joyni olib tashlaydi) yoki hujjatni qayta topshiradi.
- Mijoz Mini App'da har bir yo'lovchining viza holatini alohida ko'radi.

### 8.3 To'lov jarayoni

```mermaid
flowchart TD
    A(["To'lov keldi"]) --> T{"Qanday usulda?"}
    T -- "Ofisda naqd yoki karta" --> K["Kassir panelda kiritadi<br/>summa, valyuta, kurs, chek rasmi"]
    T -- "Agentga berildi" --> AG["Agent kabinetda kiritadi<br/>holat TASDIQ KUTILMOQDA"]
    T -- "Onlayn Click yoki Payme" --> ON["To'lov tizimi callback yuboradi"]
    AG --> KT{"Pul kassaga keldimi?"}
    KT -- "Ha" --> OK["To'lov TASDIQLANDI"]
    KT -- "Yo'q" --> RJ["Rad etiladi, agentga xabar"]
    K --> OK
    ON --> V{"Imzo va summa to'g'rimi?"}
    V -- "Ha" --> OK
    V -- "Yo'q" --> LOG["Rad etiladi, logga yoziladi"]
    OK --> AUD["Audit logga yoziladi"]
    OK --> SUM["Bron bo'yicha jami to'langan qayta hisoblanadi"]
    SUM --> ST{"Qoldiq nolga tengmi?"}
    ST -- "Ha" --> FULL["To'lov holati TO'LIQ<br/>agent komissiyasi hisoblanadi"]
    ST -- "Yo'q" --> PART["To'lov holati QISMAN"]
    FULL --> MSG["Mijozga bot orqali xabar"]
    PART --> MSG
```

### 8.4 Agent orqali sotuv va komissiya

```mermaid
flowchart TD
    A(["Direktor agent qo'shadi"]) --> L["Agentga login va referal havola beriladi"]
    L --> S1["Agent mijozni o'zi kiritadi"]
    L --> S2["Mijoz referal havola orqali keladi"]
    S1 --> B["Bron agent nomiga yoziladi"]
    S2 --> B
    B --> P["To'lovlar kiritiladi"]
    P --> F{"Bron to'liq to'landimi?"}
    F -- "Yo'q" --> P
    F -- "Ha" --> C["Komissiya HISOBLANDI<br/>foiz yoki belgilangan summa"]
    C --> AD["Direktor oy oxirida tasdiqlaydi"]
    AD --> PD["Kassir komissiyani TO'LANDI deb belgilaydi"]
    B -.->|"Bron bekor bo'lsa"| CX["Komissiya BEKOR"]
```

**Komissiya formulasi:**
```
agar commission_type == "percent":
    komissiya = booking.total_price * commission_value / 100
aks holda:
    komissiya = commission_value * booking.passengers_count
```

### 8.5 Hujjatlar va viza

```mermaid
flowchart TD
    U(["Mijoz yoki agent pasport rasmini yuklaydi"]) --> SV["Fayl xavfsiz omborga saqlanadi<br/>holat TEKSHIRILMOQDA"]
    SV --> M["Menejer tekshirish navbatida ko'radi"]
    M --> Q{"Rasm sifatli, pasport 6 oydan ko'p amal qiladimi?"}
    Q -- "Yo'q" --> RE["Rad etiladi va sababi yoziladi<br/>mijozdan qayta yuklash so'raladi"]
    RE --> U
    Q -- "Ha" --> OK["Hujjat QABUL QILINDI"]
    OK --> ALL{"Barcha yo'lovchilarning hujjatlari to'liqmi?"}
    ALL -- "Yo'q" --> WAIT["Yetishmayotgan hujjat haqida eslatma"]
    ALL -- "Ha" --> V["Bron holati VIZA JARAYONIDA"]
    V --> VR["Viza tayyor: viza fayli yuklanadi"]
    VR --> MSG["Mijozga: Vizangiz tayyor, ilovadan yuklab oling"]
```

### 8.6 Mini App'ga kirish (Telegram autentifikatsiya)

```mermaid
sequenceDiagram
    participant U as Mijoz
    participant T as Telegram
    participant W as Mini App
    participant API as Backend
    participant DB as Baza

    U->>T: Botda "Ilovani ochish" tugmasini bosadi
    T->>W: Mini App ochiladi va initData beriladi
    W->>API: POST /auth/telegram (initData)
    API->>API: initData imzosini bot token bilan tekshiradi
    alt Imzo noto'g'ri yoki eskirgan
        API-->>W: 401 Ruxsat yo'q
    else Imzo to'g'ri
        API->>DB: Mijozni telegram_id bo'yicha qidiradi
        alt Topildi
            API-->>W: JWT token
        else Topilmadi (birinchi kirish)
            API-->>W: Telefon raqam kerak
            W->>U: "Raqamni ulashish" so'rovi (requestContact)
            U->>T: Raqamini ulashadi
            T->>API: Kontakt (bot orqali, Telegram tasdiqlagan)
            API->>DB: Shu telefon bilan mijoz bormi? (agent yoki ofis kiritgan bo'lishi mumkin)
            alt Bor
                API->>DB: Mavjud mijozga telegram_id yoziladi
            else Yo'q
                API->>DB: Yangi mijoz yaratiladi
            end
            API-->>W: JWT token
        end
        W->>API: GET /me/bookings (token bilan)
        API-->>W: Mijozning bronlari
    end
```

> ❗ `initData` ni **faqat backendda** tekshiring. Frontenddan kelgan `telegram_id` ga hech qachon ishonmang.
>
> ❗ **Takror mijoz bo'lmasligi uchun:** agent mijozni `telegram_id` siz kiritadi. Keyin shu mijoz botga kirsa, telefon raqami orqali mavjud kartaga bog'lanadi va agent bronlari unga ko'rinadi. Telefon raqami faqat Telegram'ning kontakt ulashish funksiyasidan olinadi: u raqam shu akkauntga tegishli ekanini tasdiqlaydi. Formada qo'lda yozilgan raqam bo'yicha bog'lash **mumkin emas**, aks holda istalgan odam boshqa mijozning raqamini yozib, uning pasport ma'lumotlarini ko'rib qoladi. Bot kontaktni qabul qilganda `contact.user_id == from_user.id` ekanini ham tekshiradi: Telegram'da boshqa odamning kontakt kartasini ham yuborish mumkin.
>
> ❗ **JWT ichida token turi bo'ladi:** `{"sub": 42, "typ": "client"}` yoki `{"sub": 5, "typ": "staff", "role": "manager"}`. Mijozlar (`clients`) va xodimlar (`users`) alohida jadvallarda va ularning `id` lari takrorlanadi. `typ` tekshirilmasa, 5-raqamli mijoz tokeni bilan 5-raqamli xodim nomidan panelga kirish mumkin bo'lib qoladi. `/me/*` faqat `client`, panel endpointlari faqat `staff` tokenini qabul qiladi.

### 8.7 Panelga kirish va rollar

```mermaid
flowchart TD
    L(["Telefon raqam va parol"]) --> C{"To'g'rimi?"}
    C -- "Yo'q" --> E["Xato. 5 ta noto'g'ri urinishdan keyin 15 daqiqa blok"]
    C -- "Ha" --> T["JWT token beriladi, kirish audit logga yoziladi"]
    T --> R{"Rol qanday?"}
    R -- "Direktor" --> D["Hamma bo'limlar, hisobotlar, sozlamalar"]
    R -- "Menejer" --> M["Mijozlar, bronlar, hujjatlar, paketlar"]
    R -- "Kassir" --> K["To'lovlar, kassa, komissiya to'lovi"]
    R -- "Agent" --> A["Faqat o'z mijozlari, bronlari va komissiyasi"]
```

### 8.8 Guruhda joyni band qilish (ikki kishi bitta joyni olmasligi uchun)

```mermaid
flowchart TD
    R(["Bron so'rovi: N ta joy"]) --> TX["Tranzaksiya boshlanadi<br/>guruh qatori bloklanadi: SELECT ... FOR UPDATE"]
    TX --> CH{"total_seats - reserved_seats >= N ?"}
    CH -- "Yo'q" --> NO["Rad etiladi: joy yetmaydi"]
    CH -- "Ha" --> DEC["reserved_seats += N<br/>bron yaratiladi, hold_until = hozir + 48 soat"]
    DEC --> CM["Tranzaksiya yakunlanadi"]
    CM --> FULLQ{"Joy qolmadimi?"}
    FULLQ -- "Ha" --> FULL["Guruh holati TO'LDI"]
    CM --> EXP{"hold_until gacha oldindan to'lov keldimi?"}
    EXP -- "Ha" --> KEEP["Joy saqlanadi"]
    EXP -- "Yo'q" --> PND{"Tasdiq kutayotgan to'lov bormi?"}
    PND -- "Ha" --> KEEP
    PND -- "Yo'q" --> FREE["Bron BEKOR: cancel_booking()<br/>reserved_seats -= N"]
    FREE --> REOPEN{"Guruh TO'LDI holatidami?"}
    REOPEN -- "Ha" --> OPEN["Guruh holati yana OCHIQ"]
```

> Joy faqat `cancel_booking()` orqali bo'shatiladi (8.2, "Bronni bekor qilish qoidasi"). Shunda joy hisoblagichi, guruh holati va komissiya doim bir-biriga mos bo'ladi.

### 8.9 Avtomatik eslatmalar

```mermaid
flowchart LR
    CR(["Har kuni ertalab, Toshkent vaqti"]) --> Q["Worker bazadan ro'yxat oladi"]
    Q --> A["payment_due_date ga 3 kun qolgan<br/>va to'liq to'lamaganlar"]
    Q --> B["Hujjati yetishmayotganlar"]
    Q --> C["Ketishga 7 kun va 1 kun qolganlar"]
    A --> BOT["Bot orqali shaxsiy xabar"]
    B --> BOT
    C --> BOT
    BOT --> LOG["notifications jadvaliga yoziladi"]
    Q --> DIR["Direktorga kunlik qisqa hisobot"]
```

> Aniq vaqtlar 8.10 dagi jadvalda. Muddati o'tgan bronlarni bekor qilish bu yerda emas: u alohida vazifa bo'lib, **har 10 daqiqada** ishlaydi (`cancel_expired_holds`). Kuniga bir marta tekshirilsa, joy 24 soatgacha behuda band turib qolardi.

**Direktorga kunlik hisobot namunasi (bot orqali):**
```
📊 Hikmat Travel — 15.12.2026
💰 Bugun tushdi: $4,200
🧾 Yangi bronlar: 6
⏳ Umumiy qarzdorlik: $18,500
🪑 Mart guruhi: 38/45 joy
📄 Hujjati yetishmaydi: 9 mijoz
```

> Boshliq aynan shu xabarni ko'rib, tizimning foydasini tushunadi.

### 8.10 Worker — fon vazifalari

Eslatmalar, avtomatik bekor qilish, rassilka va hisobotlarni alohida **worker** servisi bajaradi. U Python'da yozilgan va **APScheduler** bilan ishlaydi. Backend modellari va servislarini to'g'ridan-to'g'ri ishlatadi, shuning uchun API orqali so'rov yuborish ham, alohida kalit ham kerak emas.

**Nega backend ichida emas, alohida?** Backend bir nechta nusxada ishga tushsa (uvicorn workers), vazifalar ham bir necha marta bajarilib, mijozga bitta eslatma 4 marta borib qoladi. Alohida worker bitta nusxada ishlaydi.

| Vazifa | Qachon | Nima qiladi |
|---|---|---|
| `cancel_expired_holds` | Har 10 daqiqada | `hold_until` o'tgan, oldindan to'lovi tasdiqlanmagan **va** `pending` to'lovi ham yo'q bronlarni `cancel_booking()` orqali bekor qiladi |
| `trip_status_update` | Har kuni 00:05 | `departure_date` kelgan guruhlar → `departed`, ularning `CHIPTA_TAYYOR` bronlari → `SAFARDA`. `return_date` kelgan guruhlar → `finished`, `SAFARDA` bronlar → `YAKUNLANDI`. Ketish kuni kelib, `CHIPTA_TAYYOR` bo'lmagan bronlar menejerga ro'yxat qilib yuboriladi |
| `payment_reminders` | Har kuni 09:00 | `payment_due_date` ga 3 kun qolgan va `payment_status != paid` bronlarga xabar |
| `document_reminders` | Har kuni 10:00 | Hujjati yetishmayotganlarga xabar (3 kunda bir martadan ko'p emas) |
| `departure_reminders` | Har kuni 11:00 | Ketishga 7 va 1 kun qolganlarga xabar |
| `director_daily_report` | Har kuni 08:30 | Direktorga kunlik hisobot |
| `process_broadcasts` | Har 1 daqiqada | Navbatdagi rassilkalarni yuboradi |
| `export_to_sheets` | Har kecha 02:00 | Google Sheets'ga eksport (3-bosqich) |
| `commission_month_close` | Har oy 1-sanasi | Direktorga tasdiqlanmagan komissiyalar ro'yxati |

**Rassilka jarayoni:**

```mermaid
flowchart TD
    A(["Menejer panelda rassilka yozadi va kimga ekanini tanlaydi"]) --> Q["broadcasts jadvaliga yoziladi, holat NAVBATDA"]
    Q --> W["Worker har daqiqada navbatni tekshiradi"]
    W --> L["Qabul qiluvchilar ro'yxati tuziladi"]
    L --> S["Sekundiga taxminan 20 ta xabar yuboriladi"]
    S --> R{"Telegram javobi"}
    R -- "OK" --> OK["sent += 1"]
    R -- "Botni bloklagan" --> BL["failed += 1, mijoz belgilanadi"]
    R -- "Juda tez: 429" --> WT["Ko'rsatilgan vaqt kutiladi va qayta yuboriladi"]
    WT --> S
    OK --> D{"Hammasi yuborildimi?"}
    BL --> D
    D -- "Yo'q" --> S
    D -- "Ha" --> F["Holat TUGADI, menejerga natija: yuborildi va xato soni"]
```

**`backend/app/worker/main.py` namunasi:**

```python
import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.worker import jobs, broadcast

TZ = "Asia/Tashkent"


async def main():
    scheduler = AsyncIOScheduler(timezone=TZ)

    scheduler.add_job(jobs.cancel_expired_holds, IntervalTrigger(minutes=10), max_instances=1)
    scheduler.add_job(jobs.director_daily_report, CronTrigger(hour=8, minute=30, timezone=TZ))
    scheduler.add_job(jobs.payment_reminders, CronTrigger(hour=9, minute=0, timezone=TZ))
    scheduler.add_job(jobs.document_reminders, CronTrigger(hour=10, minute=0, timezone=TZ))
    scheduler.add_job(jobs.departure_reminders, CronTrigger(hour=11, minute=0, timezone=TZ))
    scheduler.add_job(jobs.trip_status_update, CronTrigger(hour=0, minute=5, timezone=TZ))
    scheduler.add_job(broadcast.process_broadcasts, IntervalTrigger(minutes=1), max_instances=1)

    scheduler.start()
    await asyncio.Event().wait()  # to'xtamasdan ishlab turadi


if __name__ == "__main__":
    asyncio.run(main())
```

**docker-compose.yml ichida:**

```yaml
  worker:
    build: ./backend
    command: python -m app.worker.main
    env_file: .env
    depends_on:
      - db
    restart: always
```

`requirements.txt` ga qo'shiladi: `apscheduler>=3.10,<4`

> Har bir yuborilgan xabar `notifications` jadvaliga yoziladi. Shu orqali bir xil eslatma ikki marta ketmaydi: yuborishdan oldin "bugun shu turdagi xabar shu mijozga ketganmi?" deb tekshiriladi.

---

## 9. Real hayotdagi ssenariy

1. **Agent Anvar** Instagram'da o'z referal havolasini tarqatadi.
2. **Mijoz Karim aka** havolani bosadi, botda **Ilovani ochish** tugmasini bosadi, "Standart 14 kun — Mart" paketini tanlaydi va oilasi uchun 3 kishilik joy band qiladi.
3. Tizim 3 ta joyni 48 soatga band qiladi. Agent Anvarga va menejerga xabar boradi.
4. Karim aka ertasi kuni Anvarga $1,000 oldindan to'lov beradi. Anvar buni kabinetga kiritadi.
5. Kassir pul kassaga kelganini ko'rib, to'lovni tasdiqlaydi. Bron **TASDIQLANDI**, to'lov holati **QISMAN** bo'ladi.
6. Karim aka Mini App'da 3 ta pasport rasmini yuklaydi. Menejer bittasini "rasm xira" deb rad etadi. Karim aka qayta yuklaydi va hammasi qabul qilinadi.
7. Viza tayyor bo'lgach, menejer viza faylini yuklaydi. Karim akaga "Vizangiz tayyor" xabari boradi.
8. Qolgan summa to'lanadi. To'lov holati **TO'LIQ** bo'ladi va Anvarga komissiya hisoblanadi.
9. Ketishdan 7 kun va 1 kun oldin bot eslatma yuboradi.
10. Oy oxirida direktor agentlar komissiyasini tasdiqlaydi va kassir to'laydi.
11. Direktor bularning hammasini har kuni telefonida, dashboardda ko'rib turadi.

---

## 10. API endpointlar

### Autentifikatsiya
| Metod | Yo'l | Kim | Vazifasi |
|---|---|---|---|
| POST | `/auth/telegram` | Mijoz | initData orqali kirish |
| POST | `/auth/login` | Xodim, agent | Telefon + parol |
| POST | `/auth/refresh` | Hamma | Tokenni yangilash |
| GET | `/me` | Hamma | O'z profili |

### Mijoz (Mini App)
| Metod | Yo'l | Vazifasi |
|---|---|---|
| GET | `/public/packages` | Faol paketlar |
| GET | `/public/packages/{id}` | Paket va uning guruhlari |
| POST | `/me/bookings` | Bron yaratish |
| GET | `/me/bookings` | Mening bronlarim |
| GET | `/me/bookings/{id}` | Bron tafsiloti: to'lovlar, holat |
| POST | `/me/passengers/{id}/documents` | Hujjat yuklash |
| GET | `/me/documents/{id}/download` | Viza yoki chiptani yuklab olish |
| POST | `/me/consent` | Rozilik berish |

### Panel (admin va agent)
| Metod | Yo'l | Rol | Vazifasi |
|---|---|---|---|
| GET | `/dashboard/overview` | Direktor, menejer, kassir | Dashboard: tushum, KPI, grafik, bronlar holati, guruhlar, agentlar reytingi, qarzdorlar (`period`, `start`, `end`, `granularity`) |
| GET/POST/PATCH | `/packages` | Menejer+ | Paketlar |
| GET/POST/PATCH | `/groups` | Menejer+ | Guruhlar |
| GET | `/clients` | Hamma (agent faqat o'zinikini) | Mijozlar ro'yxati |
| POST/PATCH | `/clients` | Menejer, agent | Mijoz qo'shish/tahrirlash |
| GET/POST | `/bookings` | Hamma (agent faqat o'zinikini) | Bronlar |
| PATCH | `/bookings/{id}/status` | Menejer+ | Holatni o'zgartirish |
| POST | `/bookings/{id}/payments` | Kassir, agent | To'lov kiritish |
| POST | `/payments/{id}/confirm` | Kassir, direktor | Tasdiqlash |
| POST | `/payments/{id}/reject` | Kassir, direktor | Rad etish |
| POST | `/bookings/{id}/refunds` | Kassir, direktor | Pul qaytarishni kiritish (`kind = refund`) |
| POST | `/bookings/{id}/cancel` | Menejer+ | Bronni sababi bilan bekor qilish (`cancel_booking()`) |
| GET | `/documents/queue` | Menejer | Tekshirish navbati |
| POST | `/documents/{id}/review` | Menejer | Qabul yoki rad |
| GET/POST/PATCH | `/agents` | Direktor | Agentlar |
| GET | `/commissions` | Direktor, kassir, agent | Komissiyalar |
| POST | `/commissions/approve` | Direktor | Tasdiqlash (`ids` ro'yxati — bir yoki bir nechta) |
| POST | `/commissions/pay` | Kassir, direktor | To'landi deb belgilash (`ids` ro'yxati) |
| POST | `/broadcasts` | Menejer+ | Rassilka |
| GET | `/reports/{type}.xlsx` | Direktor; guruh, viza, rooming — menejer ham; to'lovlar — kassir ham | Excel hisobot |
| GET | `/audit-log` | Direktor | Audit log |

### Integratsiyalar
| Metod | Yo'l | Vazifasi |
|---|---|---|
| POST | `/webhooks/click` | Click callback |
| POST | `/webhooks/payme` | Payme callback |

---

## 11. Ekranlar ro'yxati

### Mini App
1. Bosh sahifa: paketlar kartochkalari
2. Paket tafsiloti: rasmlar, nimalar kiradi, sanalar va bo'sh joylar
3. Bron formasi: yo'lovchilar soni, ism, telefon, rozilik
4. Muvaffaqiyat sahifasi: bron kodi va keyingi qadamlar
5. Mening safarim: holat chizig'i, to'lov kartasi
6. Hujjatlar: har yo'lovchi uchun yuklash
7. Savol-javob / AI yordamchi
8. Bog'lanish

### Admin / agent panel
1. Kirish sahifasi
2. Dashboard
3. Paketlar ro'yxati va formasi
4. Guruhlar: ro'yxat va guruh sahifasi (yo'lovchilar ro'yxati, to'lovlar)
5. Mijozlar ro'yxati va mijoz kartasi
6. Bronlar ro'yxati va bron sahifasi
7. To'lovlar / kassa: tasdiq kutayotganlar
8. Hujjatlar tekshirish navbati
9. Agentlar va komissiyalar
10. Rassilka
11. Hisobotlar
12. Foydalanuvchilar va rollar
13. Audit log
14. Sozlamalar: oldindan to'lov foizi yoki summasi, bron muddati (soat), to'liq to'lov muddati (ketishdan necha kun oldin), valyuta kursi

---

## 12. Loyiha papka tuzilmasi

```
hikmat-travel/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI ilova
│   │   ├── config.py               # .env sozlamalari
│   │   ├── db.py                   # Baza ulanishi
│   │   ├── models/                 # SQLAlchemy modellari
│   │   │   ├── user.py
│   │   │   ├── agent.py
│   │   │   ├── client.py
│   │   │   ├── package.py
│   │   │   ├── group.py
│   │   │   ├── booking.py
│   │   │   ├── passenger.py
│   │   │   ├── payment.py
│   │   │   ├── document.py
│   │   │   ├── commission.py
│   │   │   ├── notification.py
│   │   │   └── audit.py
│   │   ├── schemas/                # Pydantic sxemalar
│   │   ├── api/                    # Routerlar
│   │   │   ├── auth.py
│   │   │   ├── public.py
│   │   │   ├── me.py
│   │   │   ├── dashboard.py
│   │   │   ├── packages.py
│   │   │   ├── bookings.py
│   │   │   ├── payments.py
│   │   │   ├── documents.py
│   │   │   ├── agents.py
│   │   │   ├── reports.py
│   │   │   └── webhooks.py
│   │   ├── services/               # Biznes mantiq
│   │   │   ├── booking_service.py
│   │   │   ├── payment_service.py
│   │   │   ├── commission_service.py
│   │   │   ├── notify_service.py
│   │   │   └── storage_service.py
│   │   ├── worker/                 # Fon vazifalari (APScheduler)
│   │   │   ├── main.py             # Worker ishga tushadi
│   │   │   ├── jobs.py             # Eslatmalar, bekor qilish, hisobot
│   │   │   └── broadcast.py        # Rassilka navbati
│   │   └── core/
│   │       ├── security.py         # JWT, parol hash
│   │       ├── permissions.py      # Rollar tekshiruvi
│   │       ├── telegram_auth.py    # initData tekshiruvi
│   │       └── audit.py
│   ├── alembic/                    # Migratsiyalar
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
├── bot/
│   ├── main.py
│   ├── handlers/
│   │   ├── start.py                # /start va referal kod
│   │   └── faq.py                  # AI yordamchi
│   └── Dockerfile
├── miniapp/                        # React + Vite (mijozlar)
│   ├── src/
│   │   ├── pages/
│   │   ├── components/
│   │   ├── api/
│   │   └── telegram.ts             # WebApp SDK
│   └── package.json
├── panel/                          # React + Vite (admin + agent, rolga qarab)
│   ├── src/
│   │   ├── pages/
│   │   ├── components/
│   │   ├── api/
│   │   └── auth/
│   └── package.json
├── nginx/
│   └── default.conf
├── docs/
│   └── Hikmat_Travel_Tizim_Rejasi.md   # Shu fayl
├── docker-compose.yml
├── .env.example
└── .gitignore                      # .env shu yerda bo'lishi shart
```

**.env.example**
```
DATABASE_URL=postgresql+asyncpg://hikmat:parol@db:5432/hikmat
JWT_SECRET=uzun-tasodifiy-satr
BOT_TOKEN=
MINIAPP_URL=https://app.hikmattravel.uz
PANEL_URL=https://panel.hikmattravel.uz
S3_ENDPOINT=
S3_ACCESS_KEY=
S3_SECRET_KEY=
S3_BUCKET=hikmat-docs
OPENAI_API_KEY=
CLICK_SERVICE_ID=
CLICK_SECRET_KEY=
PAYME_MERCHANT_ID=
PAYME_KEY=
SENTRY_DSN=
```

---

## 13. Bosqichlar va vazifalar

```mermaid
gantt
    title Hikmat Travel tizimi - taxminiy reja
    dateFormat YYYY-MM-DD
    section 0-bosqich
    Tushunish va prototip           :a0, 2026-12-21, 7d
    section 1-bosqich MVP
    Backend va baza                 :a1, after a0, 10d
    Admin panel                     :a2, after a1, 10d
    Mini App katalog va bron        :a3, after a1, 8d
    Boshliqqa demo                  :milestone, m1, after a2, 0d
    section 2-bosqich
    Agent kabineti va komissiya     :b1, after m1, 8d
    Hujjatlar va holatlar           :b2, after m1, 7d
    Bildirishnomalar                :b3, after b2, 5d
    section 3-bosqich
    Onlayn to'lov integratsiyasi    :c1, after b3, 8d
    AI yordamchi va hisobotlar      :c2, after b3, 8d
```

> Muddatlar bir kishi ishlashiga mo'ljallangan va taxminiy.

### 0-bosqich — Tushunish (1 hafta)
- [ ] Boshliq bilan uchrashib, 18-bo'limdagi savollarni berish
- [ ] Hozirgi jarayonni yozib olish: mijoz qanday keladi, to'lov qanday olinadi, agentga qanday hisoblanadi
- [ ] Haqiqiy paketlar, narxlar va guruhlar ro'yxatini olish
- [ ] Dashboard va Mini App bosh sahifasining prototipini chizish (Figma yoki qog'ozda)
- [ ] Boshliqdan "ha" olish

### 1-bosqich — MVP (3–4 hafta)
**Backend**
- [x] Loyiha tuzilmasi, Docker Compose, PostgreSQL
- [x] Modellar va birinchi Alembic migratsiyasi
- [x] Panel uchun login, JWT, rollar
- [x] Telegram initData autentifikatsiyasi
- [x] Paketlar va guruhlar CRUD
- [x] Mijozlar CRUD
- [x] Bron yaratish (joyni tranzaksiya bilan band qilish)
- [x] Yagona `cancel_booking()`: joyni bo'shatish, guruhni qayta ochish, komissiyani bekor qilish
- [x] To'lovni qo'lda kiritish, pul qaytarish (`refund`) va to'lov holatini hisoblash
- [x] Dashboard summary endpoint
- [x] Audit log
- [x] Worker servisi (APScheduler) va muddati o'tgan bronlarni bekor qilish

**Admin panel**
- [x] Kirish sahifasi
- [x] Dashboard (raqamlar + guruhlar progress bar)
- [x] Paketlar va guruhlar sahifalari (paket narxlari xona turi bo'yicha, guruhga alohida narx, guruhni yopish/ochish)
- [x] Mijozlar va bronlar sahifalari (mijoz kartasi, tahrirlash, ism/telefon bo'yicha qidiruv, mijoz kartasidan bron)
- [x] To'lov kiritish formasi

**Mini App va bot**
- [x] Bot /start va **Ilovani ochish** tugmasi (tugma Mini App manzili berilganda chiqadi)
- [x] Paketlar katalogi va paket sahifasi (oy va Ramazon bo'yicha saralash, xona turi bo'yicha narxlar)
- [x] Bron formasi va rozilik (xona turi tanlash, Telegram orqali kirish va raqam ulashish, muvaffaqiyat sahifasi)
- [x] Mening safarim (asosiy holat): safar bosqichlari, to'lov kartasi va tarixi, rad etilgan hujjatlar ogohlantirishi, bir nechta bron
- [x] Yordam sahifasi: ofis telefoni, manzili, "Botga yozish" va ko'p beriladigan savollar (AI yordamchi keyin)

**Demo**
- [ ] Haqiqiy ma'lumotlar bilan serverga chiqarish
- [ ] Boshliqqa telefonida ko'rsatish

### 2-bosqich (2–3 hafta)
- [x] Agent roli va kabineti (o'z bronlari, mijozlari, komissiyasi)
- [x] Referal havola orqali biriktirish (agent bosh sahifasida havola, nusxa olish va ulashish)
- [x] Agent to'lovlarini tasdiqlash oqimi
- [x] Komissiya hisoblash, tasdiqlash, to'lash
- [x] Yo'lovchilar va hujjat yuklash (panelda va Mini App'da: mijoz yo'lovchi qo'shadi, pasport va rasm yuklaydi, viza va chiptani ochadi)
- [x] Hujjat tekshirish navbati
- [x] Safar holatlari va mijozga xabarlar: bron, to'lov, qaytarish, bosqich o'zgarishi, rad etilgan hujjat, bekor qilish
- [x] Xodim va agentlarni Telegram'ga ulash va ularga ish xabarlari (yangi bron, tasdiq kutayotgan to'lov, to'lov tasdiqlandi/rad etildi, viza rad etildi, to'langan komissiyali bron bekor qilindi)
- [x] Ketish va qaytish kunida holatlarni avtomatik o'zgartirish (`trip_status_update`)
- [x] Kunlik eslatmalar va direktorga kunlik hisobot

### 3-bosqich (2–3 hafta)
- [ ] Click integratsiyasi
- [ ] Payme integratsiyasi
- [ ] AI yordamchi (mavjud botni ulash)
- [x] Excel hisobotlar (guruh ro'yxati, viza ro'yxati, rooming list, to'lovlar, agentlar komissiyasi)
- [ ] Rassilka
- [ ] Google Sheets'ga kunlik eksport
- [ ] Sentry va monitoring

---

## 14. Xavfsizlik

- [ ] Hamma joyda HTTPS (Mini App HTTPS'siz ishlamaydi)
- [x] Parollar bcrypt bilan hash qilinadi
- [x] JWT qisqa muddatli (masalan 1 soat) + refresh token
- [x] Ruxsatlar **backendda** tekshiriladi, faqat frontendda emas
- [x] Agent so'rovlari backendda `agent_id` bo'yicha filtrlanadi
- [x] Pasport fayllari ochiq havolasiz saqlanadi va faqat 5 daqiqalik imzolangan URL orqali ochiladi
- [x] Pasport raqamlari bazada shifrlangan holda saqlanadi
- [x] Login urinishlariga cheklov (rate limit)
- [x] JWT ichida token turi (`client` / `staff`) bor va har bir endpoint faqat o'z turini qabul qiladi
- [x] Mijoz kartasi faqat Telegram tasdiqlagan telefon raqami orqali bog'lanadi (qo'lda yozilgan raqam bo'yicha emas)
- [x] To'lovlar o'chirilmaydi va summasi o'zgartirilmaydi: xato bo'lsa `rejected`, pul qaytarilsa alohida `refund` yozuvi
- [ ] Audit log faqat qo'shiladi, o'zgartirilmaydi
- [ ] `.env` va kalitlar hech qachon Git'ga tushmaydi
- [ ] Click/Payme callback imzosi har safar tekshiriladi
- [ ] Worker tashqi dunyoga port ochmaydi, faqat baza va Telegram bilan ishlaydi

---

## 15. Shaxsiy ma'lumotlar (huquqiy)

Tizim pasport ma'lumotlari, pasport skanlari va fotosuratlarni yig'adi. Quyidagi ma'lumotlar 15.12.2026 holatiga yangiliklar va yuridik firma sharhlaridan olingan. Rasmiy matn lex.uz da, men uni to'g'ridan-to'g'ri o'qimadim.

### 15.1 Qonun nima deydi

| | |
|---|---|
| **Asosiy qonun** | "Shaxsga doir ma'lumotlar to'g'risida"gi qonun, O'RQ-547 (02.07.2019) |
| **O'zgartirish** | O'RQ-1125, Prezident 26.03.2026 da imzolagan, rasmiy e'lon qilingan kundan (27.03.2026) kuchga kirgan |
| **O'zbekistonda saqlash shart** | faqat **biometrik** va **genetik** ma'lumotlar hamda O'zbekistondagi telekom operatorlari abonentlari ma'lumotlari |
| **Qolganlarini xorijda saqlash** | quyidagi shartlardan biri bajarilsa mumkin: (1) davlat ma'lumotlarni yetarli himoya qiladi deb tan olingan; (2) operator vakolatli organ talablariga mos korporativ qoidalarga amal qiladi; (3) operator vakolatli organ tasdiqlagan xalqaro standartlarga amal qiladi |
| **Xavfsiz davlatlar ro'yxati** | Vazirlar Mahkamasining 29.07.2026 dagi 415-son qarori, 03.08.2026 dan kuchga kirgan. 49 ta davlat va hudud: barcha EI davlatlari (Germaniya, Niderlandiya, Finlandiya ham), Buyuk Britaniya, Shveytsariya, Norvegiya, Rossiya, Yaponiya, Janubiy Koreya, Singapur, Kanada va boshqalar. AQSh ham bor, lekin bir manbaga ko'ra faqat EU-US Data Privacy Framework ishtirokchisi bo'lgan kompaniyalar uchun |
| **Ro'yxatda yo'q** | Qozog'iston, Turkiya, BAA, Xitoy (Bond Stone ma'lumoti) |
| **Ma'lumot chiqib ketsa** | xorijga uzatish paytida sizib chiqsa: 24 soat ichida vakolatli organga xabar, 72 soat ichida sababi va ko'rilgan choralar haqida hisobot |
| **Vakolatli organ** | IIV huzuridagi Migratsiya va shaxsga doir ma'lumotlar departamenti |

### 15.2 Bizning tizim uchun asosiy savol: pasport skani va fotosurat biometrikmi?

Qonunda biometrik ma'lumotlarning batafsil ro'yxati yo'q. Yuridik sharhlarda biometrik ma'lumot "shaxsning anatomik va fiziologik xususiyatlari" deb ta'riflanadi va **yuz tasviri** misol sifatida keltiriladi. Pasport skanida ham, viza uchun fotosuratda ham yuz tasviri bor.

**Shuning uchun xavfsiz yo'l — ma'lumotlarni ikkiga ajratish:**

| Ma'lumot | Qayerda saqlanadi |
|---|---|
| Pasport skanlari, fotosuratlar (`documents` fayllari, ya'ni S3 ombori) | **O'zbekistondagi server** (masalan, mahalliy data-markaz yoki bulut) |
| Baza (ism, telefon, bronlar, to'lovlar, shifrlangan pasport raqami) | O'zbekistonda yoki ro'yxatdagi davlatda (masalan Germaniya, Finlandiya). Eng soddasi — hammasini bitta O'zbekistondagi VPS da saqlash |

> Eng oddiy va xavfsiz variant: **butun tizimni O'zbekistondagi bitta VPS ga** joylashtirish. Shunda yuqoridagi savol umuman tug'ilmaydi. Xorijiy server faqat narx yoki sifat jihatidan ancha yaxshi bo'lsa ko'rib chiqiladi.

### 15.3 Saudiyaga ma'lumot yuborish (Umra vizasi)

Umra vizasi uchun har bir yo'lovchining pasport ma'lumotlari va fotosurati **Saudiya Arabistoniga** yuboriladi: viza tizimiga (Nusuk yoki hamkor Saudiya Umra kompaniyasi orqali), mehmonxonalar va aviakompaniyaga. Bu ishning o'zi shuni talab qiladi, lekin qonun nuqtai nazaridan bu xorijga ma'lumot uzatish hisoblanadi.

- **Saudiya xavfsiz davlatlar ro'yxatidami?** Topilgan manbalarda Saudiya tilga olinmagan. Ro'yxatda BAA yo'qligi aytilgan, Saudiya ham yo'q bo'lishi mumkin. Bu VMQ-415 matnidan aniqlanadi.
- **Ro'yxatda bo'lmasa:** IIV tayyorlagan qoidalar loyihasi (27.11.2026 da muhokamaga qo'yilgan, hali qabul qilinmagan) ga ko'ra, faqat mijoz roziligi **yetarli bo'lmaydi**. Qabul qiluvchi bilan maxsus shartnoma yoki xalqaro sertifikat ham talab qilinadi. Loyihada biometrik va genetik ma'lumotlarni O'zbekistondan tashqariga umuman chiqarmaslik ham yozilgan.
- **Ziddiyat:** fotosurat biometrik deb topilsa, loyiha so'zma-so'z qo'llanganda Umra vizasini rasmiylashtirib bo'lmay qoladi. Demak, viza uchun alohida asos bo'lishi kerak (masalan, xalqaro shartnoma yoki shartnomani bajarish uchun zarurat). Buni **yurist** aniqlaydi. Hozir boshqa O'zbekiston Umra agentliklari qanday ishlayotganini so'rash ham foydali.

**Tizim uchun nima o'zgaradi:**
- Rozilik matnida aniq yoziladi: ma'lumotlar viza olish uchun Saudiya Arabistoni davlat organlariga, mehmonxonalar va aviakompaniyaga uzatiladi. Rozilik matni versiyalanadi: `clients.consent_at` yonida `consent_version` saqlanadi.
- Tizim Saudiya tizimlariga o'zi avtomatik ulanmaydi. Menejer viza ro'yxatini (4.3, Hisobotlar) yuklab olib, uni o'zi topshiradi. Har bir eksport audit logga yoziladi: kim, qachon, qaysi guruh.
- Hamkor Saudiya kompaniyasi bilan shartnomaga shaxsiy ma'lumotlarni himoya qilish bandi kiritiladi (yurist bilan).

### 15.4 Nima qilish kerak

- [ ] **Yurist bilan bir marta uchrashish**, ikkita aniq savol bilan:
  1. "Pasport skani va viza fotosurati O'RQ-547 bo'yicha biometrik ma'lumot hisoblanadimi?" Javobga qarab server tanlanadi (16-bo'lim).
  2. "Umra vizasi uchun pasport ma'lumotlari va fotosuratni Saudiyaga qaysi huquqiy asosda yuboramiz? Buning uchun bizdan nima talab qilinadi (rozilik, shartnoma, ro'yxatdan o'tish)?"
- [ ] lex.uz dan O'RQ-1125 va VMQ-415 ning rasmiy matnini olib, shu yerga havolasini qo'yish. Kun.uz qaror uchun shu havolani keltirgan: https://lex.uz/ru/docs/8369688 (tekshirilmagan).
- [ ] Biometrik ma'lumot saqlanadigan baza Davlat reyestrida ro'yxatdan o'tkaziladimi, yurist bilan aniqlash.
- Mijozdan aniq rozilik oling: Mini App'da galochka va qisqa matn, vaqti `consent_at` ga yoziladi. Matnda ma'lumot qayerda saqlanishi ham yoziladi.
- Mijoz so'rasa, ma'lumotlarini o'chirish imkoniyatini qoldiring.
- Hujjatlarga faqat kerakli xodimlar kira olsin.

---

## 16. Deploy va zaxira nusxa

```mermaid
flowchart LR
    DEV["VS Code<br/>lokal ishlab chiqish"] -->|"git push"| GH["GitHub<br/>yopiq repo"]
    GH -->|"git pull + docker compose up"| VPS["VPS server"]
    subgraph VPS_IN["VPS ichida"]
        NG["Nginx + SSL"] --> BE["backend"]
        NG --> MA["miniapp static"]
        NG --> PN["panel static"]
        BE --> PG[("postgres")]
        BOTC["bot"] --> BE
        WK["worker"] --> PG
    end
    PG -->|"har kecha pg_dump"| BK[("Alohida zaxira ombori")]
```

- Server joylashuvi: 15.2 ga qarang. Yurist boshqacha demaguncha VPS (yoki hech bo'lmasa fayl ombori) **O'zbekistonda** bo'ladi.
- Domen: masalan `app.hikmattravel.uz` (Mini App) va `panel.hikmattravel.uz`
- SSL: Let's Encrypt (certbot)
- Zaxira: har kecha `pg_dump` + fayllar alohida joyga, kamida 14 kunlik nusxa saqlanadi
- Zaxiradan tiklashni oyiga bir marta sinab ko'ring
- Monitoring: Uptime Kuma (sayt ishlayaptimi) + Sentry (xatolar)

---

## 17. Boshliqqa taqdimot

1. **50 ta funksiyani ko'rsatmang.** Uning telefonida dashboardni oching: "Mana bu oydagi tushum, mana qarzdorlar."
2. **Muammodan boshlang:** "Hozir qarzdorni topish uchun 20 daqiqa ketadi, tizimda esa 2 soniya."
3. **Kunlik hisobotni ko'rsating:** har kuni ertalab telefoniga keladigan qisqa xabar.
4. **Kichikdan boshlashni taklif qiling:** "Avval MVP qilamiz, yoqsa davom etamiz." Bunday taklifga "ha" deyish oson.
5. **Xavfsizlik va nazoratni ayting:** zaxira nusxa, rollar, kim nimani o'zgartirgani yozib boriladi.
6. **Haqiqiy ma'lumot bilan demo qiling:** ularning o'z paketlari va guruhlari bilan.

---

## 18. Boshliqqa beriladigan savollar

1. Hozir mijozlar va to'lovlar qayerda yozib boriladi?
2. Nechta agent bor va komissiya qanday hisoblanadi (foiz yoki belgilangan summa)?
3. To'lov qanday qabul qilinadi: naqd, karta, bo'lib-bo'lib? Narxlar dollardami yoki so'mda?
4. Bir yilda nechta guruh ketadi, har birida nechta joy bo'ladi?
5. Eng ko'p vaqt va asab nimaga ketyapti?
6. Oldindan to'lov qancha bo'lishi kerak va joy necha kun band turadi?
7. Ofisda kim nima bilan shug'ullanadi (menejer, kassir)?
8. Qaysi hisobotlarni har kuni yoki har oy ko'rishni xohlaydi?
9. To'liq to'lov ketishdan necha kun oldin bo'lishi kerak?
10. Mijoz voz kechsa, pul qaytariladimi? Qancha ushlab qolinadi (masalan viza va chipta xarajati)? Agentga komissiya to'lab bo'lingan bo'lsa, nima qilinadi?
11. Narx xona turiga qarab o'zgaradimi (4, 3, 2 kishilik)? Qaysi xona turlari bor?
12. Vizani kim rasmiylashtiradi: o'zimiz Nusuk orqalimi yoki Saudiyadagi hamkor kompaniya? Ularga ma'lumot qanday formatda yuboriladi (Excel, ularning sayti)?
13. Mijozdan qanday hujjatlar olinadi: pasport, fotosurat, emlash sertifikati (meningit)? Yana nimalar?
14. Bitta yo'lovchining vizasi rad etilsa, odatda nima qilinadi?

---

## O'zgarishlar tarixi

**15.12.2026** — kod yozishdan oldingi tuzatishlar:
- `bookings`: `payment_due_date` (to'liq to'lov muddati) va `cancel_reason` qo'shildi.
- `payments`: `kind` (`payment` / `refund`) va `refund_of` qo'shildi, `refunded` holati olib tashlandi. Qisman qaytarish endi mumkin.
- `clients.phone`: mijozni topish kaliti. Mijoz kartasi faqat Telegram tasdiqlagan raqam orqali bog'lanadi (8.6).
- Tasdiq kutayotgan (`pending`) to'lovi bor bron avtomatik bekor qilinmaydi (8.1, 8.8, 8.10).
- Bekor qilishning yagona qoidasi `cancel_booking()`: joyni bo'shatadi, guruhni qayta ochadi, komissiyani bekor qiladi (8.2).
- Yangi worker vazifasi `trip_status_update`: SAFARDA/YAKUNLANDI va `departed/finished` holatlari avtomatik qo'yiladi.
- JWT ichida token turi (`client` / `staff`) bo'ladi (8.6, 14).
- 8.9 va 8.10 orasidagi ziddiyat tuzatildi: muddati o'tgan bronlar har 10 daqiqada tekshiriladi.
- 15-bo'lim qayta yozildi: O'RQ-1125 (26.03.2026) va VMQ-415 (29.07.2026, 49 ta davlat) ma'lumotlari qo'shildi. Pasport skanlari va fotosuratlarni (yuz tasviri biometrik bo'lishi mumkin) O'zbekistonda saqlash tavsiya qilindi.
- 18-bo'limga 9 va 10-savollar qo'shildi.

**15.12.2026** — Umra (Saudiya Arabistoni) xususiyatlari:
- Narx xona turiga bog'landi: `groups.room_prices`, `bookings.room_type` (4, 3, 2 kishilik).
- Viza har bir yo'lovchiga alohida: `passengers.visa_status`, `visa_number`, `room_no`. Bron `VIZA_TAYYOR` ga barcha yo'lovchilar vizasi tayyor bo'lgandagina o'tadi (8.2).
- Pasport muddati **ketish sanasidan** 6 oy hisoblanadi. Yangi hujjat turi `vaccine` (meningit emlash sertifikati).
- Hisobotlarga viza ro'yxati va rooming list qo'shildi.
- 15.3: Saudiyaga ma'lumot uzatish masalasi, rozilik matni versiyasi (`consent_version`), yuristga 2-savol.
- 18-bo'limga 11–14-savollar qo'shildi.

**15.12.2026** — 1-bosqich backend boshlandi. Kodda rejadagi jadvallarga qo'shimcha maydonlar:
- `packages.base_price` → `room_prices` (xona turi bo'yicha narx). Narxni kim va qanday kiritishi hali kelishilmagan.
- `users.failed_logins`, `locked_until` — 5 ta xato urinishdan keyin 15 daqiqa blok.
- `clients.bot_blocked` — botni bloklaganlarga rassilka yuborilmaydi.
- `bookings.paid_amount` — tasdiqlangan to'lovlar yig'indisi, har to'lovda qayta hisoblanadi.
- `payments.confirmed_at`, `reject_reason`; `commissions.approved_by`; `notifications.booking_id`, `error`; `audit_log.client_id`.
- Yangi jadval `app_settings` — bron muddati, oldindan to'lov, to'liq to'lov muddati (11-bo'lim, 14-ekran).
- Baza drayveri `asyncpg` emas, `psycopg` 3 (sababi README'da).
- To'lovda kurs `usd_rate` (1 USD = N so'm) ko'rinishida saqlanadi, bron valyutasidagi summa esa `booking_amount` ga bir marta yoziladi. Avvalgi "1 so'm = 0.000078 $" usuli yaxlitlashda $0.01 farq berardi.
- Panel: shadcn/ui o'rniga oddiy CSS (kamroq bog'liqlik). Dashboard ranglari dataviz palitrasidan, telefon va qorong'i rejim qo'llab-quvvatlanadi.
- Demo ma'lumot: `python -m app.seed_demo` (faqat bo'sh bazaga).

**15.12.2026** — Yo'lovchilar va hujjatlar (panel):
- Fayllar hozircha S3 emas, serverning o'z diskida (`STORAGE_DIR`, Docker'da `uploads` volume). Fayl nomi tasodifiy, turi fayl ichidan aniqlanadi (JPG, PNG, WEBP, PDF; 10 MB gacha). Ochish faqat 5 daqiqalik imzolangan havola orqali (`GET /documents/{id}/link`), har bir ochish audit logga yoziladi.
- `documents` ga qo'shildi: `content_type`, `size_bytes`, `uploaded_by`, `reviewed_at`.
- Majburiy hujjatlar hozircha: pasport va rasm. Emlash sertifikati yuklanadi, lekin majburiy emas — 18-bo'lim, 13-savolga javobdan keyin belgilanadi.
- Pasportni qabul qilishda muddat avtomatik tekshiriladi: ketishdan 6 oy keyingacha yetmasa, qabul qilib bo'lmaydi.
- Bosqichlar qo'lda, lekin shartli: `VIZA_JARAYONIDA` — barcha yo'lovchi ma'lumoti va majburiy hujjatlari qabul qilingan bo'lsa; `VIZA_TAYYOR` — hammada viza berilgan bo'lsa; `CHIPTA_TAYYOR` — bron to'liq to'langan bo'lsa. Orqaga bir qadam qaytarish mumkin.
- Viza va chipta faylini faqat direktor/menejer yuklaydi (darhol "qabul qilingan"). Kassir yo'lovchilar va pasport ma'lumotlarini ko'rmaydi.

**15.12.2026** — Agentlar va komissiyalar (panel):
- Direktor agent qo'shadi (login, parol, komissiya turi, referal kod), tahrirlaydi va o'chiradi. O'chirilgan agent panelga kira olmaydi, mijozlari va bronlari saqlanadi.
- Komissiya oqimi: to'liq to'lovda **hisoblanadi** → direktor **tasdiqlaydi** → kassir **to'laydi**. Bir nechtasini birdan tasdiqlash va to'lash mumkin (`POST /commissions/approve`, `/commissions/pay` — `ids` ro'yxati bilan).
- Tasdiqlash faqat bron hali to'liq to'langan va bekor qilinmagan bo'lsa (qisman qaytarishdan keyin tasdiqlanmaydi).
- `commissions` ga qo'shildi: `approved_at`, `paid_by`.
- Belgilangan summa komissiyasi bron valyutasida hisoblanadi (so'mdagi bronda — so'mda). Boshliq bilan aniqlashtiriladi (18-bo'lim, 2-savol).
- Referal havola uchun `BOT_USERNAME` sozlamasi; bo'sh bo'lsa panelda faqat kod ko'rinadi.
- Panelda pul summalari endi sentlari bilan ko'rsatiladi ($262,50). Avval butun songacha yaxlitlanardi — komissiyada xato summa ko'rinishi mumkin edi.

**15.12.2026** — Sozlamalar va hisobotlar (panel):
- Sozlamalar (direktor): bron muddati (soat), oldindan to'lov (foiz yoki har yo'lovchiga summa), to'liq to'lov muddati, dollar kursi. Kurs so'mdagi to'lov formasiga oldindan qo'yiladi, kassir o'zgartira oladi. Yangi kalit `app_settings.finance`.
- Xodimlar boshqaruvi (direktor): menejer, kassir, direktor qo'shish, rolini o'zgartirish, o'chirish, parolni almashtirish (blokni ham ochadi). O'zini o'chirib yoki oxirgi faol direktorni olib tashlab bo'lmaydi. Avval xodim faqat buyruq qatoridan qo'shilardi.
- Excel hisobotlar: guruh ro'yxati, viza ro'yxati, rooming list (direktor, menejer); to'lovlar (direktor, kassir); agentlar komissiyasi (direktor). Har bir yuklab olish audit logga yoziladi (15.3).
- Demo ma'lumotda eng yaqin guruh yo'lovchilari kiritilgan (soxta "DEMO…" pasport raqamlari bilan), viza ro'yxatini ko'rsatish uchun.

**15.12.2026** — Telegram bot (`bot/`, aiogram 3):
- `/start`: yangi foydalanuvchidan telefon so'raladi (faqat Telegram kontakt tugmasi orqali, `contact.user_id == from_user.id` tekshiriladi), bog'langan foydalanuvchi ismi bilan kutib olinadi. `/start ag_<kod>` — referal kod kontakt kelguncha eslab turiladi.
- "Umra paketlari" va "Aloqa" bo'limlari; boshqa matnlarga hozircha umumiy javob (AI yordamchi keyin ulanadi).
- Bot bazaga ulanmaydi: `GET /internal/telegram-status/{id}` (yangi) va `POST /internal/telegram-contact` orqali, `X-Internal-Key` bilan.
- Ochiq katalog (`GET /public/packages`) endi guruhlarni ham qaytaradi: kartada eng yaqin sana va bo'sh joy ko'rinadi.
- Paket papkasi rejadagi `bot/main.py` o'rniga `bot/hikmat_bot/` (`python -m hikmat_bot`).

### Mini App: katalog va bron
- Katalog filtrlari guruh sanalaridan yig'iladi, "Ramazon" hijriy taqvim (Umm al-Qura) bo'yicha avtomatik chiqadi.
- Paket sahifasida xona turlari bo'yicha narx ko'rsatiladi; xona turi bron formasida tanlanadi (dizayndagi `Bron.png` da yo'q edi, rejadagi 4.1 bo'yicha qo'shildi).
- `bookings.notes` qo'shildi: bron formasidagi "Izoh (ixtiyoriy)" (dizayn bo'yicha). Panelda bron sahifasida ko'rinadi.
- Bron formasidagi telefon faqat ko'rsatiladi (Telegram tasdiqlagan raqam), o'zgartirib bo'lmaydi (8.6). "Ism va familiya" berilsa mijoz kartasidagi ism yangilanadi, audit logga yoziladi.
- Rozilik matni backendda (`CONSENT_TEXT`, versiya `2026-12-v1`) saqlanadi va `GET /me` orqali beriladi: matn va versiya doim birga o'zgaradi. Matn yurist ko'rib chiqguncha vaqtinchalik (15.4).
- `GET /public/booking-rules` (yangi): bron muddati va oldindan to'lov qoidasi — formadagi xulosa uchun.
- Lokal sinov: Mini App dev serveri Cloudflare tunnel orqali ochiladi; Vite proksisi faqat Mini App yo'llarini o'tkazadi.
- Mini App hujjatlari: `POST /me/bookings/{id}/passengers` (ism lotincha + jinsi; pasport ma'lumotlarini menejer rasmdan kiritadi), `POST /me/passengers/{id}/documents` (pasport, rasm, emlash), `GET /me/documents/{id}/link` (rejadagi `/download` o'rniga: viza va chipta uchun 5 daqiqalik havola, har ochish audit logda). Tekshirilayotgan yoki qabul qilingan hujjatni mijoz qayta yuklay olmaydi — menejer navbati dublikat bilan to'lmaydi.
- Mijozga xabarlar "outbox" usulida: voqea (bron, to'lov, hujjat, bosqich, bekor qilish) bilan bitta tranzaksiyada `notifications` ga `queued` yoziladi, worker har 30 soniyada yuboradi (`send_notifications`). Xabar avval `sending` qilinadi, keyin yuboriladi: worker o'rtada to'xtasa xabar qayta ketmaydi (ikki marta borgandan ko'ra bitta yo'qolgani yaxshi). Xabar ostida "Ilovada ochish" tugmasi (Mini App kerakli sahifada ochiladi). Telegram'ga bog'lanmagan mijozga xabar yozilmaydi.
- Worker logida `httpx` so'rov manzillari o'chirilgan: Telegram manzilida bot tokeni bor.
- Panel, hujjat tekshirish navbati: pasport kartasida pasport ma'lumotlari formasi (raqami, amal qilish muddati, tug'ilgan sana, jinsi) — menejer rasmga qarab shu yerning o'zida kiritadi va "Saqlash va qabul qilish" bosadi. Muddat ketish + 6 oydan kam yoki kiritilmagan bo'lsa qabul tugmasi o'chiq. Avval muddatni bron sahifasiga o'tib kiritish kerak edi.
- Hujjat tekshirish navbatida bekor qilingan va yakunlangan bronlarning hujjatlari endi ko'rinmaydi.
- `GET /me/bookings` va `GET /me/bookings/{id}` endi paket nomi va sanalarni, bron tafsiloti esa yo'lovchilarning viza va hujjat holatini ham qaytaradi (`trip_service`). Mijozga pasport raqami, fayl manzili va xodimlar izohlari berilmaydi, to'lovlardan faqat tasdiqlanganlari.
- Mini App "Yordam" sahifasi: `GET /public/contacts` (yangi) — ofis telefoni va manzili (`OFFICE_PHONE`, `OFFICE_ADDRESS`, bot bilan bir xil kalitlar) va bot nomi. Bo'sh bo'lsa sahifada "tez orada qo'shiladi" yoziladi. Savol-javoblardagi raqamlar (joy band turish soati, oldindan to'lov, to'liq to'lov muddati) `GET /public/booking-rules` dan olinadi, unga `full_payment_days` qo'shildi.
- Agent bosh sahifasi (panel, `/`): referal havola (nusxa olish, telefonda "Ulashish"), shu oydagi sotuvlar, sotuv summasi va komissiya. Ma'lumot `GET /agents/me` (yangi, faqat agent, o'z `agent_id` si bo'yicha) dan olinadi. Avval agent o'z havolasini ko'ra olmasdi, faqat direktor "Agentlar" sahifasida ko'rardi.
- Kartadagi son "bu oy sizga yozilgan yangi mijozlar": havola orqali kelgan va agent o'zi kiritgan mijozlar bazada bir xil (`source = agent`) belgilanadi, ularni ajratish uchun sxemani o'zgartirish kerak bo'ladi.
- Referal kod katta-kichik harfga qaramaydi (`ag_Anvar` = `ag_anvar`).

### Tekshiruv va tuzatishlar (16.12.2026)
- To'lov bron qoldig'idan (narxning 1% ruxsati bilan, kurs yaxlitlanishi uchun) ko'p bo'lsa qabul qilinmaydi: "Valyuta to'g'ri tanlanganini tekshiring". Sabab: so'mdagi summalar "USD" bilan kiritilib, $2 600 lik bronga $20 000 000 yozilgan. Agent to'lovini tasdiqlashda ham qayta tekshiriladi. Panel formasida ham darhol ogohlantirish chiqadi va "Saqlash" o'chadi.
- Oldindan to'lov bekor qilinsa yoki qaytarilsa va to'langan summa oldindan to'lovdan kam qolsa, TASDIQLANDI bron yana YANGI bo'ladi va joy qaytadan `hold_hours` ga band turadi. Avval joy pulsiz va muddatsiz band qolib ketardi.
- Kassir komissiyani "to'landi" qilishdan oldin bron hali to'liq to'langani tekshiriladi (tasdiqlangandan keyin to'lov bekor qilingan bo'lishi mumkin).
- "Bugun" (ketish sanasi o'tganmi, katalogdagi guruhlar, tug'ilgan sana) Toshkent vaqti bilan hisoblanadi, server vaqti bilan emas.
- Panel, YANGI bron sahifasi: "Bron hali tasdiqlanmagan" kartasi — bron oldindan to'lov bilan tasdiqlanishi, kerakli summa va "Oldindan to'lovni kiritish" tugmasi (forma shu summa bilan ochiladi). `GET /bookings/{id}` ga `prepayment_required` qo'shildi. Qo'lda "tasdiqlash" tugmasi rejaga ko'ra (8.1) yo'q.
- Paket rasmlari (panel, "Yangi paket" va "Tahrirlash" oynasi): rasm qo'shish, o'chirish, "Asosiy qilish" (birinchi rasm Mini App katalogi va paket sahifasida chiqadi). Ko'pi bilan 8 ta, JPG/PNG/WEBP, 10 MB gacha. Endpointlar: `POST /packages/{id}/photos`, `DELETE /packages/{id}/photos/{nom}`, `POST /packages/{id}/photos/{nom}/cover` (direktor, menejer). Rasm ochiq: `GET /public/photos/{nom}` (paket rasmi maxfiy emas; pasport fayllari avvalgidek faqat imzolangan havola orqali). Yuklanganda eng uzun tomoni 1600 px gacha kichraytiriladi, JPEG ga o'tkaziladi, EXIF (GPS) olib tashlanadi — `Pillow` qo'shildi. `packages.photos` da fayl nomlari turadi; paket formasi orqali ixtiyoriy havola yozib bo'lmaydi.
- Paket rasmini kesish (panel): tavsiya etilgan o'lcham 1600×800 px (2:1, gorizontal) formada yozilgan. Rasm tanlanganda kesish oynasi ochiladi: rasmni sudrab joylash, kattalashtirish (1–4×), "Asl holi", Mini App'dagi ikki ko'rinishning jonli namunasi (katalog kartasi ~7:3, paket sahifasi ~17:10), kesilgan qism 1000 px dan tor bo'lsa ogohlantirish. "Kesmasdan yuklash" ham bor. Yuklangan rasmni "Kesish" tugmasi bilan qayta kesish mumkin — o'rni va "Asosiy" belgisi saqlanadi: `PUT /packages/{id}/photos/{nom}` (direktor, menejer; eski fayl o'chiriladi, audit logga yoziladi).
- Mini App kirish ekrani: ochilganda logotip animatsiyasi — halqa va harflar markazdan aylanib ochiladi, pastdagi doira tepadan tushib sakraydi (atrofiga to'lqin), "Hikmat Travel — Umra safarlari" yozuvi paydo bo'ladi, logotip ustidan yorug'lik o'tadi; yuklash cho'zilsa ingichka chiziq. Logotip 96 px, vektorda (inline SVG, `miniapp/public/logo-mark.svg` bilan bir xil) — har qanday ekranda tiniq. `index.html` ning o'zida, JS yuklanishini kutmaydi. `Telegram.WebApp.ready()` endi shu yerda darhol chaqiriladi, shuning uchun Telegram'ning kulrang yuklash belgisi tezroq yo'qoladi. Ekran kamida 1,7 soniya turadi, sahifa shu sessiyada qayta yuklansa kutmaydi; "harakatni kamaytirish" yoqilgan qurilmalarda animatsiyasiz.

- Xodimni Telegram'ga ulash: panel yon menyusida «Telegram'ni ulash» → 10 daqiqalik havola `t.me/<bot>?start=st_<kod>` → botda Start → akkaunt ulanadi (`users.telegram_id`). Kod bazada saqlanmaydi (JWT siri bilan HMAC imzo), akkaunt allaqachon ulangan bo'lsa ishlamaydi — avval panelda «Uzish». Endpointlar: `POST/DELETE /auth/telegram-link`, `/auth/me` da `telegram_linked`; bot uchun `POST /internal/staff-telegram`. Ulash va uzish audit logga yoziladi.
- Xodimlarga ish xabarlari (`notifications.user_id`, migratsiya `351f1b4fbdbf`; har xabarda aniq bitta qabul qiluvchi — mijoz yoki xodim): menejerga — yangi bron (o'zi kiritgan bo'lmasa), viza rad etildi, ketish kuni «Chipta tayyor» bo'lmagan bronlar; agentga — mijozi bron qildi, kiritgan to'lovi tasdiqlandi yoki rad etildi (sababi bilan); kassir va direktorga — agent kiritgan, tasdiq kutayotgan to'lov; direktorga — komissiyasi to'langan bron bekor qilindi. Telegram'ga ulangan menejer bo'lmasa, menejer xabari direktorga boradi. `PANEL_URL` https bo'lsa xabar ostida «Panelda ochish» tugmasi.
- Kunlik vazifalar (`daily_service`, worker, Toshkent vaqti): 00:05 `trip_status_update` (ketish kuni guruh «ketdi», «Chipta tayyor» bronlar «Safarda»; qaytish kuni «Yakunlandi»; mijozga xabar; audit logda `auto: true`); 08:30 direktorga hisobot (kecha tushgan va qaytarilgan pul, kechagi bronlar, tasdiq kutayotgan to'lovlar, umumiy qarzdorlik, muddati o'tganlar, yaqin guruhlar, hujjati yetishmaydiganlar); 09:00 to'lov eslatmasi (muddatga 3 kun qolganda va muddat kuni); 10:00 hujjat eslatmasi (yo'lovchi kiritilmagan yoki pasport/rasm yuklanmagan — 3 kunda bir martadan ko'p emas); 11:00 ketishga 7 va 1 kun qolganda eslatma (1 kunlikda reys ma'lumoti). Har xabardan oldin `notifications` tekshiriladi — vazifa takror chaqirilsa ham ikki marta ketmaydi. Worker kun o'rtasida qayta ishga tushsa, o'tib ketgan vazifalar darhol bajariladi (21:00 dan keyin faqat holatlar).
- Mijoz botni bloklasa (Telegram 403) `clients.bot_blocked` belgilanadi va unga xabar navbatga yozilmaydi; botda qayta /start bosganda tiklanadi.
- Panel dizayni: ko'k-oq, ko'zni charchatmaydigan palitra, yorug' va qorong'i rejim (almashtirgich yon menyuda va kirish sahifasida, tanlov saqlanadi, sahifa ochilganda oq chaqnash yo'q). Yon menyu yorug' rejimda to'q ko'k. Logotip (`panel/public/logo-mark.svg`, Mini App'dagi vektor bilan bir xil) yon menyu, telefon sarlavhasi va kirish sahifasida qum rang doira ichida, brend yashil rangida; brauzer belgisi (favicon) ham logotip. Ranglar jadvali: `docs/design/DESIGN.md`, «Web panel».
- Dashboard qayta qurildi (`dashboard_service.overview`, `GET /dashboard/overview`; eski `/dashboard/summary` olib tashlandi). Filtr: bugun / shu hafta / shu oy / o'tgan oy / shu yil / oraliq (3 yilgacha); tanlov URL'da saqlanadi. Tushum kartasi: davr tushumi, o'tgan shunday davr bilan solishtirish (%), bugungi tushum, xarajat, sof foyda. 6 ta KPI: umumiy qarzdorlik (muddati o'tganlar), tasdiq kutayotgan to'lovlar (soni va summasi), hujjat bosqichidagi bronlar, bugungi yangi bronlar, jami mijozlar, faol bronlar (yo'lovchilar). Grafik: tushum, xarajat va sof foyda chiziqlari, qadam kun/hafta/oy/yil, «Jadval» ko'rinishi. Bronlar holati (davrda yaratilganlar) va to'lov holati, guruhlar to'lishi, agentlar reytingi (savdo bo'yicha), qarzdorlar ro'yxati. Har 45 soniyada va sahifaga qaytganda yangilanadi, «Yangilash» tugmasi, xato va yuklanish holati. Hisoblash qoidalari: tushum — faqat tasdiqlangan to'lovlar (tasdiqlangan sanasi bo'yicha, Toshkent vaqti); xarajat — mijozga qaytarilgan pul va agentlarga to'langan komissiya (mehmonxona, aviachipta xarajatlari hozircha tizimda yuritilmaydi); qarz = bron narxi − tasdiqlangan to'lovlar, hali tasdiqlanmagan («Yangi») va bekor qilingan bronlar hisobga olinmaydi; faol bronlarga bekor qilingan va yakunlanganlar kirmaydi; kutilayotgan to'lovlar tushumga qo'shilmaydi; hammasi USD da (so'mdagi to'lov o'z kursi bilan, kurs bo'lmasa joriy kurs bilan; kurs topilmasa ogohlantirish). Raqamlar real bazada mustaqil SQL bilan solishtirib tekshirildi.

---

*Keyingi qadam: boshliqning javoblarini olgach, bazaning yakuniy sxemasi va 1-bosqich kodini boshlash.*
