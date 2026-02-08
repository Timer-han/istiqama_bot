"""
Обработчики пользовательских команд
"""
from datetime import datetime
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import pytz

from services.db import db
from services.i18n import i18n
from bot.keyboards import (
    get_main_menu,
    get_challenges_list_keyboard,
    get_challenge_actions_keyboard,
    get_challenge_answer_keyboard,
    get_settings_keyboard,
    get_language_keyboard
)

router = Router()


# FSM для ввода числа
class AnswerStates(StatesGroup):
    waiting_for_count = State()


def format_challenge_details(challenge: dict, lang: str) -> str:
    """Форматировать детали челленджа для отображения"""
    title = challenge.get('title', 'Без названия')
    description = challenge.get('description', '')
    
    # Показываем первый вопрос как пример
    questions = challenge.get('questions', [])
    sample_question = ""
    if questions:
        first_q = questions[0] if isinstance(questions, list) else questions
        sample_question = first_q
    
    text = f"<b>{title}</b>\n\n"
    if description:
        text += f"{description}\n\n"
    if sample_question:
        text += f"📋 Пример вопроса:\n{sample_question}"
    
    return text


@router.message(Command("start"))
async def cmd_start(message: Message, user: dict, lang: str):
    """Команда /start"""
    is_admin = user['telegram_id'] in get_admin_ids()
    
    await message.answer(
        i18n.t(lang, 'welcome'),
        reply_markup=get_main_menu(lang, is_admin)
    )


@router.message(F.text.in_([
    i18n.t('ru', 'menu.challenges'),
    i18n.t('en', 'menu.challenges'),
    i18n.t('ar', 'menu.challenges')
]))
async def menu_challenges(message: Message, user: dict, lang: str):
    """Меню челленджей"""
    challenges = await db.get_all_challenges(lang)
    user_challenges = await db.get_user_challenges(user['id'])
    
    if not challenges:
        await message.answer(i18n.t(lang, 'challenges.none'))
        return
    
    keyboard = get_challenges_list_keyboard(challenges, user_challenges, lang)
    await message.answer(
        i18n.t(lang, 'challenges.list'),
        reply_markup=keyboard
    )


@router.callback_query(F.data.startswith("challenge:"))
async def callback_challenge_detail(callback: CallbackQuery, user: dict, lang: str):
    """Детали челленджа"""
    challenge_id = int(callback.data.split(':')[1])
    
    challenge = await db.get_challenge_by_id(challenge_id, lang)
    if not challenge:
        await callback.answer("Challenge not found")
        return
    
    is_joined = await db.is_user_in_challenge(user['id'], challenge_id)
    
    text = format_challenge_details(challenge, lang)
    keyboard = get_challenge_actions_keyboard(challenge_id, is_joined, lang)
    
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode='HTML')
    await callback.answer()


@router.callback_query(F.data.startswith("join:"))
async def callback_join_challenge(callback: CallbackQuery, user: dict, lang: str):
    """Присоединиться к челленджу"""
    challenge_id = int(callback.data.split(':')[1])
    text = format_challenge_details(challenge, lang)
    
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode='HTML')


@router.callback_query(F.data.startswith("leave:"))
async def callback_leave_challenge(callback: CallbackQuery, user: dict, lang: str):
    """Покинуть челлендж"""
    challenge_id = int(callback.data.split(':')[1])
    
    await db.leave_challenge(user['id'], challenge_id)
    await callback.answer(i18n.t(lang, 'challenges.left'))
    
    text = format_challenge_details(challenge, lang)
@router.callback_query(F.data == "challenges_list")
async def callback_challenges_list(callback: CallbackQuery, user: dict, lang: str):
    """Вернуться к списку челленджей"""
    challenges = await db.get_all_challenges()
    user_challenges = await db.get_user_challenges(user['id'])
    
    keyboard = get_challenges_list_keyboard(challenges, user_challenges, lang)
    await callback.message.edit_text(
        i18n.t(lang, 'challenges.list'),
        reply_markup=keyboard
    )
    await callback.answer()


@router.callback_query(F.data.startswith("answer:"))
async def callback_answer_challenge(callback: CallbackQuery, user: dict, lang: str, state: FSMContext):
    """Ответ на вопрос челленджа"""
    parts = callback.data.split(':')
    challenge_id = int(parts[1])
    
    # Получаем локальный день
    user_tz = pytz.timezone(user['timezone'])
    local_day = datetime.now(user_tz).date()
    
    # Проверяем, не ответил ли уже
    has_answered = await db.has_answered_today(user['id'], challenge_id, local_day)
    if has_answered:
        await callback.answer(i18n.t(lang, 'challenges.already_answered'))
        return
    
    challenge = await db.get_challenge_by_id(challenge_id, lang)
    
    # Для count - запрашиваем ввод числа
    if challenge['kind'] == 'count':
        await state.set_state(AnswerStates.waiting_for_count)
        await state.update_data(challenge_id=challenge_id, local_day=local_day)
        
        # Берём первый вопрос из списка
        questions = challenge.get('questions', [])
        question = questions[0] if questions else "Введите число:"
        await callback.message.answer(question)
        await callback.answer()
        return
    
    # Для yes_no и scale_1_5 - сохраняем ответ
    answer_value = parts[2]
    
    payload = {'answer': answer_value}
    await db.record_event(user['id'], challenge_id, local_day, payload)
    
    await callback.answer(i18n.t(lang, 'answer.recorded'))
    await callback.message.delete()


@router.message(AnswerStates.waiting_for_count)
async def process_count_answer(message: Message, user: dict, lang: str, state: FSMContext):
    """Обработка ввода числа"""
    try:
        value = int(message.text)
        
        data = await state.get_data()
        challenge_id = data['challenge_id']
        local_day = data['local_day']
        
        payload = {'value': value}
        await db.record_event(user['id'], challenge_id, local_day, payload)
        
        await message.answer(i18n.t(lang, 'answer.recorded'))
        await state.clear()
        
    except ValueError:
        await message.answer(i18n.t(lang, 'answer.invalid_number'))


@router.message(F.text.in_([
    i18n.t('ru', 'menu.stats'),
    i18n.t('en', 'menu.stats'),
    i18n.t('ar', 'menu.stats')
]))
async def menu_stats(message: Message, user: dict, lang: str):
    """Меню статистики"""
    user_tz = pytz.timezone(user['timezone'])
    local_day = datetime.now(user_tz).date()
    
    # Статистика за сегодня
    stats_today = await db.get_user_stats_today(user['id'], local_day)
    
    # Статистика за неделю
    stats_week = await db.get_user_stats_week(user['id'])
    
    text = f"<b>{i18n.t(lang, 'stats.title')}</b>\n\n"
    text += f"{i18n.t(lang, 'stats.today')}\n"
    text += f"{i18n.t(lang, 'stats.answered', count=stats_today['answered'], total=stats_today['total'])}\n\n"
    
    text += f"{i18n.t(lang, 'stats.week')}\n"
    avg_value = stats_week['total_responses'] / (stats_week['days_active'] or 1)
    text += i18n.t(lang, 'stats.avg', avg=f"{avg_value:.1f}")
    
    await message.answer(text, parse_mode='HTML')


@router.message(F.text.in_([
    i18n.t('ru', 'menu.settings'),
    i18n.t('en', 'menu.settings'),
    i18n.t('ar', 'menu.settings')
]))
async def menu_settings(message: Message, user: dict, lang: str):
    """Меню настроек"""
    notifications_status = i18n.t(lang, 'settings.notifications_on' if user['notifications_enabled'] else 'settings.notifications_off')
    
    text = f"<b>{i18n.t(lang, 'settings.title')}</b>\n\n"
    text += f"{i18n.t(lang, 'settings.language', lang=lang.upper())}\n"
    text += f"{i18n.t(lang, 'settings.notifications', status=notifications_status)}\n"
    text += f"{i18n.t(lang, 'settings.timezone', tz=user['timezone'])}"
    
    keyboard = get_settings_keyboard(lang)
    await message.answer(text, reply_markup=keyboard, parse_mode='HTML')


@router.callback_query(F.data == "settings:toggle_notifications")
async def callback_toggle_notifications(callback: CallbackQuery, user: dict, lang: str):
    """Переключить уведомления"""
    new_status = await db.toggle_notifications(user['id'])
    
    status_text = i18n.t(lang, 'settings.notifications_enabled' if new_status else 'settings.notifications_disabled')
    await callback.answer(status_text)
    
    # Обновляем сообщение
    user['notifications_enabled'] = new_status
    notifications_status = i18n.t(lang, 'settings.notifications_on' if new_status else 'settings.notifications_off')
    
    text = f"<b>{i18n.t(lang, 'settings.title')}</b>\n\n"
    text += f"{i18n.t(lang, 'settings.language', lang=lang.upper())}\n"
    text += f"{i18n.t(lang, 'settings.notifications', status=notifications_status)}\n"
    text += f"{i18n.t(lang, 'settings.timezone', tz=user['timezone'])}"
    
    keyboard = get_settings_keyboard(lang)
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode='HTML')


@router.callback_query(F.data == "settings:change_language")
async def callback_change_language(callback: CallbackQuery, lang: str):
    """Изменить язык"""
    keyboard = get_language_keyboard()
    await callback.message.edit_text(
        "Choose language / Выберите язык / اختر اللغة",
        reply_markup=keyboard
    )
    await callback.answer()


@router.callback_query(F.data.startswith("lang:"))
async def callback_set_language(callback: CallbackQuery, user: dict):
    """Установить язык"""
    new_lang = callback.data.split(':')[1]
    
    await db.update_user_language(user['id'], new_lang)
    
    is_admin = user['telegram_id'] in get_admin_ids()
    
    await callback.message.delete()
    await callback.message.answer(
        i18n.t(new_lang, 'welcome'),
        reply_markup=get_main_menu(new_lang, is_admin)
    )
    await callback.answer()


def get_admin_ids():
    """Получить список ID админов"""
    import os
    admins_str = os.getenv('ADMINS', '')
    if not admins_str:
        return []
    return [int(x.strip()) for x in admins_str.split(',') if x.strip()]
