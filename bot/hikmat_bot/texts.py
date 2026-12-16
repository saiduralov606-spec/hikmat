"""Bot matnlari. Hammasi bir joyda — keyin tahrirlash oson bo'lsin."""

from datetime import date
from decimal import Decimal

MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr",
          "oktabr", "noyabr", "dekabr"]

BTN_CONTACT = "📱 Raqamni ulashish"
BTN_PACKAGES = "🕋 Umra paketlari"
BTN_CONTACTS = "📞 Aloqa"
BTN_APP = "Ilovani ochish"

WELCOME_NEW = (
    "Assalomu alaykum! <b>Hikmat Travel</b> botiga xush kelibsiz.\n\n"
    "Bu yerda Umra paketlarini ko'rishingiz, bron qilishingiz, to'lov va hujjatlaringiz holatini "
    "kuzatishingiz mumkin.\n\n"
    "Davom etish uchun pastdagi <b>«{btn}»</b> tugmasini bosing — bronlaringiz shu raqamga bog'lanadi."
).format(btn=BTN_CONTACT)

WELCOME_BACK = "Assalomu alaykum, {name}! Nima qilamiz?"

CONTACT_NOT_OWN = (
    "Iltimos, o'zingizning raqamingizni pastdagi <b>«{btn}»</b> tugmasi orqali yuboring."
).format(btn=BTN_CONTACT)

LINK_RESULT = {
    "created": "Rahmat! Ro'yxatdan o'tdingiz.",
    "linked": "Rahmat! Raqamingiz bo'yicha kartangiz topildi — avvalgi bronlaringiz endi shu yerda ko'rinadi.",
    "existing": "Raqamingiz allaqachon ulangan.",
}

ROLE_NAME = {"director": "direktor", "manager": "menejer", "cashier": "kassir", "agent": "agent"}
STAFF_LINK_RESULT = {
    "linked": ("✅ Telegram ulandi: <b>{name}</b> ({role}).\n"
               "Endi shu yerga ish xabarlari keladi: yangi bronlar, to'lovlar, kunlik hisobot."),
    "already": "Bu Telegram allaqachon <b>{name}</b> ({role}) akkauntiga ulangan.",
    "expired": "Havola eskirgan. Panelda «Telegram'ni ulash» tugmasini qayta bosing.",
    "invalid": "Havola noto'g'ri. Panelda «Telegram'ni ulash» tugmasini qayta bosing.",
    "busy": "Bu akkauntga boshqa Telegram ulangan. Avval panelda uni uzing, keyin qayta ulang.",
    "taken": "Bu Telegram boshqa xodim akkauntiga ulangan. Avval o'sha akkauntda uzing.",
}

APP_HINT = "Paket tanlash, bron qilish, to'lov va hujjatlarni kuzatish — ilovada:"
APP_SOON = "Ilova tez orada ishga tushadi. Hozircha paketlarni shu yerda ko'rishingiz mumkin."

TECH_ERROR = "Texnik nosozlik. Birozdan keyin qayta urinib ko'ring."
NO_PACKAGES = "Hozircha sotuvda paket yo'q. Tez orada yangi guruhlar e'lon qilinadi."

FALLBACK = "Savolingiz uchun rahmat! Menyudan tanlang yoki ofisimizga qo'ng'iroq qiling."


SHARED_PACKAGE_INTRO = "🤝 Sizga shu Umra paketini ulashishdi:"
SHARED_PACKAGE_GONE = "Ulashilgan paket hozir mavjud emas. Boshqa paketlarni ilovada ko'ring."


def day(d: date | str) -> str:
    if isinstance(d, str):
        d = date.fromisoformat(d)
    s = f"{d.day}-{MONTHS[d.month - 1]}"
    return s if d.year == date.today().year else f"{s}, {d.year}"


def money(amount: str | Decimal | None, currency: str) -> str:
    v = Decimal(str(amount or 0))
    whole = v == v.to_integral_value()
    s = f"{v:,.0f}" if whole else f"{v:,.2f}"
    s = s.replace(",", " ").replace(".", ",")
    return f"${s}" if currency == "USD" else f"{s} so'm"


def package_card(p: dict) -> str:
    nights = p["nights_makkah"] + p["nights_madinah"]
    lines = [f"🕋 <b>{p['name']}</b>"]
    stay = f"Makka {p['nights_makkah']} kecha, Madina {p['nights_madinah']} kecha"
    lines.append(f"{nights} kecha: {stay}")
    if p.get("min_price") is not None:
        lines.append(f"Narxi: <b>{money(p['min_price'], p['currency'])} dan</b> (1 kishi)")
    if p.get("includes"):
        lines.append("Kiradi: " + ", ".join(p["includes"]))
    groups = [g for g in p.get("groups", []) if g["status"] == "open" and g["free_seats"] > 0]
    if groups:
        lines.append("Yaqin guruhlar:")
        for g in groups[:3]:
            lines.append(f"  • {day(g['departure_date'])} – {day(g['return_date'])}, {g['free_seats']} ta bo'sh joy")
    else:
        lines.append("Yaqin guruhlarda bo'sh joy yo'q.")
    return "\n".join(lines)


def contacts(phone: str, address: str) -> str:
    if not phone and not address:
        return "Aloqa ma'lumotlari tez orada qo'shiladi. Savolingizni shu yerga yozib qoldiring."
    parts = ["<b>Hikmat Travel</b>"]
    if phone:
        parts.append(f"Telefon: {phone}")
    if address:
        parts.append(f"Manzil: {address}")
    return "\n".join(parts)
