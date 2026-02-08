"""
Модуль клавиатур
"""
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder

from services.i18n import i18n


def get_main_menu(lang: str = 'ru', is_admin: bool = False) -> ReplyKeyboardMarkup:
    """Главное меню"""
    builder = ReplyKeyboardBuilder()
    
    builder.row(KeyboardButton(text=i18n.t(lang, 'menu.challenges')))
    builder.row(KeyboardButton(text=i18n.t(lang, 'menu.stats')))
    builder.row(KeyboardButton(text=i18n.t(lang, 'menu.settings')))
    
    # Для админов добавляем кнопку админ-панели
    if is_admin:
        builder.row(KeyboardButton(text=i18n.t(lang, 'menu.admin_panel')))
    
    return builder.as_markup(resize_keyboard=True)


def get_admin_panel_menu(lang: str = 'ru') -> ReplyKeyboardMarkup:
    """Меню админ-панели"""
    builder = ReplyKeyboardBuilder()
    
    builder.row(KeyboardButton(text=i18n.t(lang, 'admin.menu.broadcast')))
    builder.row(KeyboardButton(text=i18n.t(lang, 'admin.menu.challenges')))
    builder.row(KeyboardButton(text=i18n.t(lang, 'admin.menu.stats')))
    builder.row(KeyboardButton(text=i18n.t(lang, 'button.back')))
    
    return builder.as_markup(resize_keyboard=True)


def get_challenges_list_keyboard(challenges: list, user_challenges: list, lang: str = 'ru') -> InlineKeyboardMarkup:
    """Клавиатура списка челленджей"""
    builder = InlineKeyboardBuilder()
    
    user_challenge_ids = [c['id'] for c in user_challenges]
    
    for challenge in challenges:
        title = i18n.t(lang, challenge['title_key'])
        is_joined = challenge['id'] in user_challenge_ids
        
        button_text = f"{'✅' if is_joined else '➕'} {title}"
        callback_data = f"challenge:{challenge['id']}"
        
        builder.row(InlineKeyboardButton(text=button_text, callback_data=callback_data))
    
    return builder.as_markup()


def get_challenge_actions_keyboard(challenge_id: int, is_joined: bool, lang: str = 'ru') -> InlineKeyboardMarkup:
    """Клавиатура действий с челленджем"""
    builder = InlineKeyboardBuilder()
    
    if is_joined:
        builder.row(InlineKeyboardButton(
            text=i18n.t(lang, 'button.leave'),
            callback_data=f"leave:{challenge_id}"
        ))
    else:
        builder.row(InlineKeyboardButton(
            text=i18n.t(lang, 'button.join'),
            callback_data=f"join:{challenge_id}"
        ))
    
    builder.row(InlineKeyboardButton(
        text=i18n.t(lang, 'button.back'),
        callback_data="challenges_list"
    ))
    
    return builder.as_markup()


def get_challenge_answer_keyboard(kind: str, challenge_id: int, lang: str = 'ru') -> InlineKeyboardMarkup:
    """Клавиатура для ответа на вопрос челленджа"""
    builder = InlineKeyboardBuilder()
    
    if kind == 'yes_no':
        builder.row(
            InlineKeyboardButton(
                text=i18n.t(lang, 'button.yes'),
                callback_data=f"answer:{challenge_id}:yes"
            ),
            InlineKeyboardButton(
                text=i18n.t(lang, 'button.no'),
                callback_data=f"answer:{challenge_id}:no"
            )
        )
    
    elif kind == 'scale_1_5':
        for i in range(1, 6):
            builder.add(InlineKeyboardButton(
                text=str(i),
                callback_data=f"answer:{challenge_id}:{i}"
            ))
    
    # Для count - клавиатура не нужна, пользователь вводит число
    
    return builder.as_markup()


def get_settings_keyboard(lang: str = 'ru') -> InlineKeyboardMarkup:
    """Клавиатура настроек"""
    builder = InlineKeyboardBuilder()
    
    builder.row(InlineKeyboardButton(
        text=i18n.t(lang, 'button.toggle_notifications'),
        callback_data="settings:toggle_notifications"
    ))
    
    builder.row(InlineKeyboardButton(
        text=i18n.t(lang, 'button.change_language'),
        callback_data="settings:change_language"
    ))
    
    return builder.as_markup()


def get_language_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура выбора языка"""
    builder = InlineKeyboardBuilder()
    
    builder.row(
        InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang:ru"),
        InlineKeyboardButton(text="🇬🇧 English", callback_data="lang:en")
    )
    builder.row(
        InlineKeyboardButton(text="🇸🇦 العربية", callback_data="lang:ar")
    )
    
    return builder.as_markup()


def get_broadcast_confirm_keyboard(lang: str = 'ru') -> InlineKeyboardMarkup:
    """Клавиатура подтверждения рассылки"""
    builder = InlineKeyboardBuilder()
    
    builder.row(
        InlineKeyboardButton(
            text=i18n.t(lang, 'button.confirm'),
            callback_data="broadcast:confirm"
        ),
        InlineKeyboardButton(
            text=i18n.t(lang, 'button.cancel'),
            callback_data="broadcast:cancel"
        )
    )
    
    return builder.as_markup()


def get_admin_challenges_keyboard(challenges: list, lang: str = 'ru') -> InlineKeyboardMarkup:
    """Клавиатура управления челленджами (админ)"""
    builder = InlineKeyboardBuilder()
    
    # Кнопка создания нового челленджа
    builder.row(InlineKeyboardButton(
        text=i18n.t(lang, 'admin.challenge.create'),
        callback_data="admin_create_challenge"
    ))
    
    for challenge in challenges:
        title = i18n.t(lang, challenge['title_key'])
        builder.row(InlineKeyboardButton(
            text=f"📊 {title}",
            callback_data=f"admin_challenge:{challenge['id']}"
        ))
    
    builder.row(InlineKeyboardButton(
        text=i18n.t(lang, 'button.back'),
        callback_data="admin_panel"
    ))
    
    return builder.as_markup()


def get_admin_challenge_actions_keyboard(challenge_id: int, lang: str = 'ru') -> InlineKeyboardMarkup:
    """Клавиатура действий с челленджем (админ)"""
    builder = InlineKeyboardBuilder()
    
    builder.row(InlineKeyboardButton(
        text=i18n.t(lang, 'admin.challenge.delete'),
        callback_data=f"admin_delete_challenge:{challenge_id}"
    ))
    
    builder.row(InlineKeyboardButton(
        text=i18n.t(lang, 'button.back'),
        callback_data="admin_challenges"
    ))
    
    return builder.as_markup()


def get_challenge_kind_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура выбора типа челленджа"""
    builder = InlineKeyboardBuilder()
    
    builder.row(InlineKeyboardButton(
        text="Да/Нет",
        callback_data="kind:yes_no"
    ))
    builder.row(InlineKeyboardButton(
        text="Ввод числа",
        callback_data="kind:count"
    ))
    builder.row(InlineKeyboardButton(
        text="Шкала 1-5",
        callback_data="kind:scale_1_5"
    ))
    
    return builder.as_markup()