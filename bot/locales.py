"""Two-language (uz/ru) text catalog for the bot."""
from __future__ import annotations

DEFAULT_LANG = "uz"

TEXTS = {
    # --- language selection ---
    "choose_language": {
        "uz": "Tilni tanlang / Выберите язык:",
        "ru": "Tilni tanlang / Выберите язык:",
    },
    "language_set": {
        "uz": "✅ Til tanlandi: O'zbekcha",
        "ru": "✅ Язык выбран: Русский",
    },
    # --- phone sharing ---
    "ask_phone": {
        "uz": (
            "📱 Iltimos, telefon raqamingizni ulashing.\n"
            "Pastdagi tugmani bosing 👇"
        ),
        "ru": (
            "📱 Пожалуйста, поделитесь своим номером телефона.\n"
            "Нажмите кнопку ниже 👇"
        ),
    },
    "share_phone_button": {
        "uz": "📱 Raqamni ulashish",
        "ru": "📱 Поделиться номером",
    },
    "invalid_phone": {
        "uz": (
            "❌ Raqam noto'g'ri. Iltimos, tugma orqali raqamingizni ulashing "
            "(998XXXXXXXXX)."
        ),
        "ru": (
            "❌ Неверный номер. Пожалуйста, поделитесь номером через кнопку "
            "(998XXXXXXXXX)."
        ),
    },
    "use_button_for_phone": {
        "uz": "Iltimos, raqamni qo'lda yozmasdan, pastdagi tugma orqali ulashing 👇",
        "ru": "Пожалуйста, поделитесь номером через кнопку ниже, а не вручную 👇",
    },
    # --- registration questions ---
    "ask_full_name": {
        "uz": "👤 Ism-familiyangizni yozing:",
        "ru": "👤 Напишите ваше имя и фамилию:",
    },
    "ask_region": {
        "uz": "🏙 Qaysi viloyatdansiz? (masalan: Toshkent, Samarqand)",
        "ru": "🏙 Из какой вы области? (например: Ташкент, Самарканд)",
    },
    "ask_address": {
        "uz": "🏠 To'liq manzilingizni yozing:",
        "ru": "🏠 Напишите ваш полный адрес:",
    },
    "ask_instagram": {
        "uz": (
            "📷 Instagram profilingizni yozing (ixtiyoriy).\n"
            "Bo'lmasa «O'tkazib yuborish» tugmasini bosing."
        ),
        "ru": (
            "📷 Напишите ваш Instagram (необязательно).\n"
            "Если нет — нажмите «Пропустить»."
        ),
    },
    "skip_button": {
        "uz": "⏭ O'tkazib yuborish",
        "ru": "⏭ Пропустить",
    },
    # --- finish ---
    "registration_done": {
        "uz": (
            "✅ Ro'yxatdan o'tdingiz, {name}!\n"
            "Endi siz yangiliklar va takliflarni qabul qilasiz. Rahmat! 💄"
        ),
        "ru": (
            "✅ Вы зарегистрированы, {name}!\n"
            "Теперь вы будете получать новости и предложения. Спасибо! 💄"
        ),
    },
    "already_registered": {
        "uz": (
            "👋 Qaytganingizdan xursandmiz, {name}!\n"
            "Siz allaqachon ro'yxatdan o'tgansiz."
        ),
        "ru": (
            "👋 Рады видеть вас снова, {name}!\n"
            "Вы уже зарегистрированы."
        ),
    },
    "welcome": {
        "uz": "Assalomu alaykum! Sarvi Care'ga xush kelibsiz 💄",
        "ru": "Здравствуйте! Добро пожаловать в Sarvi Care 💄",
    },
    # --- broadcast buy button ---
    "buy_default_label": {
        "uz": "🛍 Buyurtma qilmoqchiman",
        "ru": "🛍 Хочу заказать",
    },
    "buy_prefill": {
        "uz": "Assalomu alaykum! Men buyurtma qilmoqchiman.",
        "ru": "Здравствуйте! Я хочу сделать заказ.",
    },
}


def t(key: str, lang: str = DEFAULT_LANG, **kwargs) -> str:
    entry = TEXTS.get(key, {})
    text = entry.get(lang) or entry.get(DEFAULT_LANG) or key
    if kwargs:
        try:
            text = text.format(**kwargs)
        except (KeyError, IndexError):
            pass
    return text
