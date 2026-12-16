"""Telegram Mini App initData tekshiruvi.

https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
Frontenddan kelgan telegram_id ga hech qachon ishonilmaydi: faqat imzosi
to'g'ri initData ichidagi user.id ishlatiladi.
"""

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl


class InitDataError(Exception):
    pass


@dataclass(frozen=True)
class TelegramUser:
    id: int
    first_name: str
    last_name: str | None
    username: str | None
    start_param: str | None  # referal kod shu yerda keladi (ag_XXXX)


def validate_init_data(init_data: str, bot_token: str, max_age_seconds: int) -> TelegramUser:
    if not bot_token:
        raise InitDataError("BOT_TOKEN sozlanmagan")

    pairs = dict(parse_qsl(init_data, keep_blank_values=True, strict_parsing=False))
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        raise InitDataError("hash yo'q")

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received_hash):
        raise InitDataError("imzo noto'g'ri")

    try:
        auth_date = int(pairs.get("auth_date", "0"))
    except ValueError as e:
        raise InitDataError("auth_date noto'g'ri") from e
    if time.time() - auth_date > max_age_seconds:
        raise InitDataError("initData eskirgan")

    try:
        user = json.loads(pairs["user"])
        return TelegramUser(
            id=int(user["id"]),
            first_name=user.get("first_name", ""),
            last_name=user.get("last_name"),
            username=user.get("username"),
            start_param=pairs.get("start_param"),
        )
    except (KeyError, ValueError, TypeError) as e:
        raise InitDataError("user ma'lumoti noto'g'ri") from e
