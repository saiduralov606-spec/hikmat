# Hikmat Travel — Dizayn tizimi va ekranlar

> **AI yordamchi uchun:** frontend kodini yozishdan oldin shu faylni va `screens/` ichidagi rasmlarni ko'r. Ranglar, shrift, o'lchamlar va komponentlar shu yerdagidek bo'lishi kerak. Biznes mantiq va API: `docs/Hikmat_Travel_Tizim_Rejasi.md`.

## Papkada nima bor

```
docs/design/
├── DESIGN.md        # shu fayl: ranglar, shrift, komponentlar, ekranlar
├── screens/         # har bir ekranning rasmi (PNG) — asosiy namuna
├── source/          # dizayn manbasi (.dc.html) — aniq o'lcham va ranglarni ko'rish uchun
└── assets/          # logotip
```

**Muhim:** `source/*.dc.html` fayllari dizayn dasturining formatida yozilgan. Ular **to'g'ridan-to'g'ri ishga tushmaydi** (`<x-dc>`, `<sc-for>`, `{{...}}` maxsus teglar). Ulardan aniq piksel, rang va joylashuvni olish uchun foydalaning. Ilovaning o'zi **React + Vite + TypeScript + Tailwind** da qayta yoziladi.

Ekranlardagi narx, sana, ism va raqamlar **namuna**. Kodda ular API'dan keladi.

---

## 1. Ranglar

| Token | HEX | Qayerda |
|---|---|---|
| `primary` | `#3E5A1F` | Asosiy tugmalar, aktiv menyu, narx, progress, asosiy KPI karta foni |
| `primary-dark` | `#2A3E12` | Yon menyu foni, to'q yashil matn (tint fonda) |
| `primary-tint` | `#E9EEDF` | Ikkinchi darajali tugma foni, "tasdiqlandi" chip, yashil kartalar |
| `primary-on-dark` | `#DCE5CB` | Yashil fon ustidagi ikkinchi darajali matn |
| `sand` | `#C9965A` | Urg'u: maxsus tugmalar (Nusxa olish, To'lov qabul qilish), badge, ≥85% to'lgan guruh |
| `sand-on` | `#2A1A06` | `sand` fon ustidagi matn |
| `bg` | `#F6F0E6` | Sahifa foni (iliq qum) |
| `surface` | `#FFFFFF` | Kartalar, inputlar, pastki menyu |
| `surface-muted` | `#FBF8F2` | Jadval sarlavhasi, yuklash maydoni |
| `line` | `#E4DCCD` | Chegaralar, input chegarasi |
| `line-soft` | `#EFE8DB` | Ichki ajratgichlar, progress orqa foni |
| `text` | `#1E2416` | Asosiy matn |
| `text-2` | `#3A4030` | Label, ikkinchi darajali qalin matn |
| `muted` | `#5C6352` | Izohlar, ikkinchi qator matn |
| `warn-bg` / `warn-border` / `warn` | `#FFF6EA` / `#EBCB9F` / `#7A4A12` | Qarz, tasdiq kutmoqda, ogohlantirish |
| `warn-strong` | `#5A3509` | Ogohlantirish sarlavhasi |
| `danger-bg` / `danger` | `#FBE4DF` / `#8A2A17` | Rad etildi, muddat juda yaqin |
| `info-bg` / `info` | `#E3EDF7` / `#1F4E79` | Viza tayyor, komissiya tasdiqlandi |
| `neutral-bg` | `#F1ECE2` | Neytral chip, to'lgan (disabled) variant |

Qoidalar:
- `sand` rangidagi matnni oq fon ustida **ishlatmang** (kontrast yetmaydi). `sand` faqat fon sifatida, ustida `sand-on` matn.
- Pul qiymatlari: oddiy holatda `text`, qarz/qoldiq `warn`, to'liq to'langan `primary-dark`.

### Tailwind sozlamasi

```js
// tailwind.config.js
export default {
  theme: {
    extend: {
      colors: {
        primary: { DEFAULT: '#3E5A1F', dark: '#2A3E12', tint: '#E9EEDF', onDark: '#DCE5CB' },
        sand: { DEFAULT: '#C9965A', on: '#2A1A06' },
        bg: '#F6F0E6',
        surface: { DEFAULT: '#FFFFFF', muted: '#FBF8F2' },
        line: { DEFAULT: '#E4DCCD', soft: '#EFE8DB' },
        ink: { DEFAULT: '#1E2416', 2: '#3A4030', muted: '#5C6352' },
        warn: { bg: '#FFF6EA', border: '#EBCB9F', DEFAULT: '#7A4A12', strong: '#5A3509' },
        danger: { bg: '#FBE4DF', DEFAULT: '#8A2A17' },
        info: { bg: '#E3EDF7', DEFAULT: '#1F4E79' },
        neutral: { bg: '#F1ECE2' },
      },
      fontFamily: { sans: ['Manrope', 'system-ui', 'sans-serif'] },
      borderRadius: { chip: '8px', input: '12px', btn: '14px', card: '16px', 'card-lg': '20px' },
      boxShadow: { card: '0 1px 2px rgba(30,36,22,0.06), 0 6px 20px rgba(30,36,22,0.06)' },
    },
  },
};
```

---

## 2. Shrift

**Manrope** (Google Fonts), og'irliklar: 400, 500, 600, 700, 800. O'zbek lotin harflarini (o', g') to'g'ri ko'rsatadi.

| Rol | O'lcham / og'irlik |
|---|---|
| Ekran sarlavhasi (telefon) | 22–24px / 800, `letter-spacing: -0.4px` |
| Sahifa sarlavhasi (web) | 28px / 800 |
| Katta raqam (KPI, tushum) | 30–34px / 800, `letter-spacing: -0.5px` |
| Karta sarlavhasi | 16–18px / 800 |
| Asosiy matn | 14–15px / 500–700 |
| Ikkinchi qator / izoh | 12–13px / 500–600, rang `muted` |
| Tugma matni | 13–16px / 700–800 |
| Pastki menyu yozuvi | 12px / 600 (aktiv: 700, rang `primary`) |

---

## 3. O'lchamlar

- Telefon ekrani: **390 × 844** (dizayn shu o'lchamda chizilgan)
- Ekran chetidan bo'shliq: **20px**
- Kartalar orasidagi bo'shliq: **12–16px**
- Karta ichki bo'shlig'i: **14–20px**
- Bosiladigan elementlar: **kamida 44px** balandlik
- Asosiy pastki tugma: **52px**, radius 14px
- Pastki menyu: **68px**, oq fon, tepada `line` chegara
- Web panel: yon menyu **232px**, kontent `padding: 28px clamp(16px, 3vw, 36px)`, KPI grid `repeat(auto-fit, minmax(220px, 1fr))`

Ikonkalar: chiziqli (stroke) SVG, 20–22px, `stroke-width: 2`. **lucide-react** kutubxonasi aynan shu uslubda. Emoji ishlatilmaydi.

---

## 4. Komponentlar

| Komponent | Ko'rinishi |
|---|---|
| **Button / primary** | fon `primary`, matn oq, 44–52px, radius 12–14px |
| **Button / accent** | fon `sand`, matn `sand-on` (Nusxa olish, To'lov qabul qilish) |
| **Button / tonal** | fon `primary-tint`, matn `primary-dark` (Batafsil, + To'lov kiritish) |
| **Button / outline** | oq fon, 1px `primary` chegara, matn `primary` |
| **Button / danger-outline** | oq fon, `line` chegara, matn `danger` (Rad etish) |
| **Card** | oq fon, radius 16–20px; katalog kartasida `shadow-card` |
| **Hero card** | fon `primary`, oq matn, ichida `rgba(255,255,255,0.12)` mini-kartalar |
| **KPI card** | oq fon, kichik label (`muted`), katta raqam (800), izoh |
| **Chip / status** | radius 8px, `padding: 4px 8px`, 12px / 700 — ranglari 5-bo'limda |
| **Filter chip** | 36px balandlik, radius 18px; aktiv: `primary` fon + oq matn, oddiy: oq + `line` chegara |
| **Segmented control** | oq fon, `line` chegara, radius 12px, ichida 36px tugmalar; aktiv `primary` |
| **Progress bar** | balandlik 6–10px, orqa `line-soft`, to'ldirish `primary` (≥85% bo'lsa `sand`) |
| **Input** | 48px, radius 12px, `line` chegara, fokusda `primary`; label tepada 13px / 700 `text-2` |
| **Stepper** | − tugma (`bg` fon, chegarali) · son · + tugma (`primary`), har biri 44×44 |
| **Radio-karta** | tanlanganda 2px `primary` chegara, o'ngda 20px doira (tanlangan: 6px `primary` chegara) |
| **Timeline** | 22px doiralar: bajarilgan `primary` + oq ✓, joriy `sand` halqa, keyingilar kulrang halqa; orasida 2px chiziq |
| **Alert row** | fon `warn-bg` + `warn-border`, ikonka, sarlavha + izoh, o'ngda tugma |
| **Bottom nav** | 3–4 ta element, ikonka + yozuv, aktiv `primary` |
| **Side menu (web)** | fon `primary-dark`, aktiv element `rgba(255,255,255,0.12)`, badge `sand` |
| **Table (web)** | sarlavha `surface-muted`, 12px / 700 `muted`; qatorlar orasida `line-soft`; keng bo'lsa `overflow-x: auto` |
| **Picture slot** | paket rasmi: `object-fit: cover`, katalogda 350×150, paket sahifasida 230px balandlik |

---

## 5. Holat ranglari (rejadagi enumlarga mos)

**Bron holati (`bookings.status`)**
| Qiymat | Matn | Chip |
|---|---|---|
| `YANGI` | Yangi | `neutral-bg` / `text-2` |
| `TASDIQLANDI` | Tasdiqlandi | `neutral-bg` / `text-2` |
| `HUJJATLAR` | Hujjatlar | `warn-bg` / `warn` |
| `VIZA_JARAYONIDA` | Viza jarayonida | `primary-tint` / `primary-dark` |
| `VIZA_TAYYOR` | Viza tayyor | `info-bg` / `info` |
| `CHIPTA_TAYYOR` | Chipta tayyor | `info-bg` / `info` |
| `SAFARDA` | Safarda | `primary` / oq |
| `YAKUNLANDI` | Yakunlandi | `neutral-bg` / `muted` |
| `BEKOR` | Bekor qilindi | `danger-bg` / `danger` |

**To'lov (`payments.status`)**: `pending` → "Kassir tasdiqlashi kutilmoqda" (`warn`), `confirmed` → "Tasdiqlandi" (`primary-tint`), `rejected` → "Rad etildi" (`danger`).

**Komissiya (`commissions.status`)**: `calculated` → "Hisoblandi" (`warn`), `approved` → "Tasdiqlandi" (`info`), `paid` → "To'landi" (`primary-tint`), `cancelled` → "Bekor" (`danger`).

**Hujjat (`documents.status`)**: `pending` → "Tekshirilmoqda" (`warn`), `accepted` → yashil, `rejected` → qizil + sababi.

**To'lov muddati chipi**: 3 kundan kam → `danger`, 14 kundan kam → `warn`, boshqa → `neutral`.

---

## 6. Ekranlar

Hamma telefon ekranlari **bitta Telegram Mini App** ichida. Kirgandan keyin `GET /me` foydalanuvchining rolini qaytaradi va rolga mos ekranlar ochiladi. Web panel (`panel/`) kompyuter uchun alohida.

### Mijoz (`role = client`)
| Rasm | Manba | Yo'l (route) | Ma'lumot (API) |
|---|---|---|---|
| `screens/Main.png` | `source/Main.dc.html` | `/` — Paketlar katalogi | `GET /public/packages` |
| `screens/Paket.png` | `source/Paket.dc.html` | `/packages/:id` | `GET /public/packages/{id}` (guruhlar, bo'sh joylar) |
| `screens/Bron.png` | `source/Bron.dc.html` | `/packages/:id/book?group=` | `POST /me/bookings`, `POST /me/consent` |
| `screens/Safar.png` | `source/Safar.dc.html` | `/trip` — Mening safarim | `GET /me/bookings/{id}` |

### Agent (`role = agent`)
| Rasm | Manba | Yo'l | Ma'lumot |
|---|---|---|---|
| `screens/AgentApp.png` | `source/AgentApp.dc.html` | `/agent` | `GET /me`, `GET /commissions`, kutilayotgan to'lovlar |
| `screens/AgentMijoz.png` | `source/AgentMijoz.dc.html` | `/agent/clients` | `GET /clients` (backend agent_id bo'yicha filtrlaydi) |

### Kassir (`role = cashier`)
| Rasm | Manba | Yo'l | Ma'lumot |
|---|---|---|---|
| `screens/Kassa.png` | `source/Kassa.dc.html` | `/cashier` | bugungi to'lovlar summasi, `POST /payments/{id}/confirm`, `POST /commissions/{id}/pay` |
| `screens/KassaTolov.png` | `source/KassaTolov.dc.html` | `/cashier/payment/new` | `POST /bookings/{id}/payments` (summa, valyuta, kurs, usul, chek rasmi) |

### Direktor (`role = director`)
| Rasm | Manba | Yo'l | Ma'lumot |
|---|---|---|---|
| `screens/DirektorApp.png` | `source/DirektorApp.dc.html` | `/director` | `GET /dashboard/summary?period=today|month|year` |
| `screens/DirektorTolov.png` | `source/DirektorTolov.dc.html` | `/director/approvals` | `POST /payments/{id}/confirm|reject`, `POST /commissions/{id}/approve` |

### Web panel (kompyuter)

> **Web panel ranglari (16.12.2026, egasi so'rovi bilan):** panel ko'k-oq, ikki rejimli — **yorug'** va **qorong'i**, almashtirgich yon menyuda va kirish sahifasida. Yuqoridagi yashil-qum palitra **Mini App** uchun amal qiladi. Panel ranglari `panel/src/styles.css` boshida (CSS o'zgaruvchilari, `html[data-theme]`):
>
> | Rol | Yorug' | Qorong'i |
> |---|---|---|
> | Sahifa foni | `#EEF3F9` | `#0E1622` |
> | Karta | `#FDFEFF` | `#152030` |
> | Ikkinchi fon / hover | `#E8F0FA` | `#1C2A3D` |
> | Matn | `#1A2B42` | `#DCE6F2` |
> | Izoh matni | `#5A6B82` | `#8FA1B8` |
> | Asosiy (tugma, progress) | `#2B6CD9` | `#4A8AE6` |
> | Havola / ko'k matn | `#1F57B3` | `#8DB8F5` |
> | Yon menyu | to'q ko'k `#1F4F9E → #193F82`, oq yozuv | `#111C2B` |
>
> Ko'z charchamasligi uchun sof oq fon va sof qora ishlatilmaydi. Tanlov brauzerda saqlanadi (`ht_theme`); tanlanmagan bo'lsa kompyuter sozlamasiga qaraladi.
| Rasm | Manba | Kim uchun |
|---|---|---|
| `screens/Dashboard.png` | `source/Dashboard.dc.html` | Direktor, menejer |
| `screens/Agent.png` | `source/Agent.dc.html` | Agent |

---

## 7. Telegram Mini App bo'yicha

- Dizayndagi pastki katta tugma ("Bron qilish", "Tasdiqlash", "Saqlash") Telegram ichida **`Telegram.WebApp.MainButton`** bilan qilinadi. Rangi: `MainButton.setParams({ color: '#3E5A1F', text_color: '#FFFFFF' })`. Brauzerda sinash uchun oddiy tugma ko'rsatiladi.
- Orqaga tugmasi: **`Telegram.WebApp.BackButton`**.
- Ochilganda: `WebApp.ready()`, `WebApp.expand()`, `WebApp.setHeaderColor('#F6F0E6')`, `WebApp.setBackgroundColor('#F6F0E6')`.
- Tugma bosilganda yengil tebranish: `WebApp.HapticFeedback.impactOccurred('light')`.
- Telefonning o'z status bari chizilmaydi. Uni Telegram ko'rsatadi.
- Pastki menyu `env(safe-area-inset-bottom)` ni hisobga olsin.

---

## 8. Qoidalar

1. Ranglarni koddagi joyga to'g'ridan-to'g'ri yozmang, faqat Tailwind tokenlari orqali ishlating.
2. Har bir sahifada bitta asosiy (primary) tugma bo'lsin.
3. Bosiladigan elementlar kamida 44px bo'lsin.
4. Matn kontrasti kamida 4.5:1 bo'lsin (yuqoridagi juftliklar shunga tekshirilgan).
5. Ikonkali, lekin yozuvsiz tugmalarda `aria-label` bo'lsin.
6. Mijoz telefoni agent ekranida yarim yashiriladi: `+998 90 *** ** 45`.
7. Pul formati: `$1 450` (minglik orasida bo'sh joy), so'mda `12 650 000 so'm`.
8. Sanalar: `15-yanvar`, qisqa ko'rinishi `15-yan`. Oylar o'zbekcha: yanvar, fevral, mart, aprel, may, iyun, iyul, avgust, sentabr, oktabr, noyabr, dekabr.
