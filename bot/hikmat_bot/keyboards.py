from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

from hikmat_bot import texts


def ask_contact() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=texts.BTN_CONTACT, request_contact=True)],
            [KeyboardButton(text=texts.BTN_PACKAGES)],
        ],
        resize_keyboard=True,
    )


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=texts.BTN_PACKAGES), KeyboardButton(text=texts.BTN_CONTACTS)]],
        resize_keyboard=True,
    )


def open_app(url: str, path: str = "") -> InlineKeyboardMarkup:
    # Mini App oddiy yo'llar bilan ishlaydi (/packages/3), MINIAPP_URL oxiridagi "/" ikki marta tushmasin
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=texts.BTN_APP, web_app=WebAppInfo(url=url.rstrip("/") + path if path else url))]]
    )
