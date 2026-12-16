import re


class InvalidPhone(ValueError):
    pass


def normalize_phone(raw: str) -> str:
    """Telefon raqamini +998XXXXXXXXX ko'rinishiga keltiradi.

    Telegram kontaktni ba'zan "998901234567", ba'zan "+998 90 123 45 67" ko'rinishida beradi.
    Boshqa davlat raqamlari ham qabul qilinadi (faqat + va raqamlar qoldiriladi).
    """
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 9:  # 901234567
        digits = "998" + digits
    if len(digits) < 10 or len(digits) > 15:
        raise InvalidPhone("Telefon raqami noto'g'ri")
    return "+" + digits
