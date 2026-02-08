"""
Обработчики админских команд
"""
import os
from datetime import datetime
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import pytz

from services.db import db
from services.i18n import i18n
from services.outbox import create_outbox
from bot.keyboards import (
    get_admin_panel_menu,
    get_main_menu,
    get_broadcast_confirm_keyboard,
    get_admin_challenges_keyboard,
    get_admin_challenge_actions_keyboard
)

router = Router()


# FSM для рассылки
class BroadcastStates(StatesGroup):
    waiting_for_message = State()
    confirming = State()


# FSM для создания челленджа
class CreateChallengeStates(StatesGroup):
    waiting_for_slug = State()
    waiting_for_title = State()
    waiting_for_description = State()
    waiting_for_questions = State()
    waiting_for_kind = State()
    waiting_for_send_time = State()


def get_admin_ids():
    """Получить список ID админов"""
    admins_str = os.getenv('ADMINS', '')
    if not admins_str:
        return []
    return [int(x.strip()) for x in admins_str.split(',') if x.strip()]


def is_admin(user: dict) -> bool:
    """Проверка на админа"""
    return user['telegram_id'] in get_admin_ids()


@router.message(F.text.in_([
    i18n.t('ru', 'menu.admin_panel'),
    i18n.t('en', 'menu.admin_panel'),
    i18n.t('ar', 'menu.admin_panel')
]))
async def menu_admin_panel(message: Message, user: dict, lang: str):
    """Меню админ-панели"""
    if not is_admin(user):
        return
    
    await message.answer(
        i18n.t(lang, 'admin.panel'),
        reply_markup=get_admin_panel_menu(lang)
    )


@router.message(F.text.in_([
    i18n.t('ru', 'admin.menu.broadcast'),
    i18n.t('en', 'admin.menu.broadcast'),
    i18n.t('ar', 'admin.menu.broadcast')
]))
async def admin_broadcast_start(message: Message, user: dict, lang: str, state: FSMContext):
    """Начало рассылки"""
    if not is_admin(user):
        return
    
    await state.set_state(BroadcastStates.waiting_for_message)
    await message.answer(i18n.t(lang, 'admin.broadcast.prompt'))


@router.message(BroadcastStates.waiting_for_message)
async def admin_broadcast_confirm(message: Message, user: dict, lang: str, state: FSMContext):
    """Подтверждение рассылки"""
    if not is_admin(user):
        return
    
    # Сохраняем текст
    await state.update_data(broadcast_text=message.text)
    
    # Получаем количество пользователей
    users = await db.get_all_users()
    count = len(users)
    
    await state.set_state(BroadcastStates.confirming)
    
    keyboard = get_broadcast_confirm_keyboard(lang)
    await message.answer(
        i18n.t(lang, 'admin.broadcast.confirm', count=count),
        reply_markup=keyboard
    )


@router.callback_query(F.data == "broadcast:confirm", BroadcastStates.confirming)
async def admin_broadcast_send(callback: CallbackQuery, user: dict, lang: str, state: FSMContext):
    """Отправка рассылки"""
    if not is_admin(user):
        return
    
    data = await state.get_data()
    broadcast_text = data['broadcast_text']
    
    # Получаем всех пользователей
    users = await db.get_all_users()
    
    # Создаём outbox и отправляем
    from bot.main import bot
    outbox = create_outbox(bot)
    result = await outbox.broadcast_message(broadcast_text, users)
    
    await callback.message.edit_text(
        i18n.t(lang, 'admin.broadcast.sent', success=result['success'], total=len(users))
    )
    await state.clear()
    await callback.answer()


@router.callback_query(F.data == "broadcast:cancel", BroadcastStates.confirming)
async def admin_broadcast_cancel(callback: CallbackQuery, user: dict, lang: str, state: FSMContext):
    """Отмена рассылки"""
    if not is_admin(user):
        return
    
    await callback.message.edit_text(i18n.t(lang, 'admin.broadcast.cancelled'))
    await state.clear()
    await callback.answer()


@router.message(F.text.in_([
    i18n.t('ru', 'admin.menu.challenges'),
    i18n.t('en', 'admin.menu.challenges'),
    i18n.t('ar', 'admin.menu.challenges')
]))
async def admin_challenges(message: Message, user: dict, lang: str):
    """Управление челленджами"""
    if not is_admin(user):
        return
    
    challenges = await db.get_all_challenges()
    keyboard = get_admin_challenges_keyboard(challenges, lang)
    
    await message.answer(
        i18n.t(lang, 'admin.challenges.list'),
        reply_markup=keyboard
    )


@router.callback_query(F.data.startswith("admin_challenge:"))
async def admin_challenge_detail(callback: CallbackQuery, user: dict, lang: str):
    """Детали челленджа (админ)"""
    if not is_admin(user):
        return
    
    challenge_id = int(callback.data.split(':')[1])
    challenge = await db.get_challenge_by_id(challenge_id)
    
    if not challenge:
        await callback.answer("Challenge not found")
        return
    
    # Получаем статистику
    participants = await db.get_challenge_participants_count(challenge_id)
    
    user_tz = pytz.timezone('UTC')
    today = datetime.now(user_tz).date()
    
    today_responses = await db.get_challenge_stats_today(challenge_id, today)
    week_responses = await db.get_challenge_stats_week(challenge_id)
    
    title = i18n.t(lang, challenge['title_key'])
    
    text = f"<b>{title}</b>\n\n"
    text += f"{i18n.t(lang, 'admin.stats.participants', count=participants)}\n"
    text += f"{i18n.t(lang, 'admin.stats.today_responses', count=today_responses)}\n"
    text += f"{i18n.t(lang, 'admin.stats.week_responses', count=week_responses)}"
    
    keyboard = get_admin_challenge_actions_keyboard(challenge_id, lang)
    
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode='HTML')
    await callback.answer()


@router.callback_query(F.data.startswith("admin_delete_challenge:"))
async def admin_delete_challenge(callback: CallbackQuery, user: dict, lang: str):
    """Удалить челлендж"""
    if not is_admin(user):
        return
    
    challenge_id = int(callback.data.split(':')[1])
    
    await db.delete_challenge(challenge_id)
    await callback.message.edit_text(i18n.t(lang, 'admin.challenge.deleted'))
    await callback.answer()


@router.callback_query(F.data == "admin_create_challenge")
async def admin_create_challenge_start(callback: CallbackQuery, user: dict, lang: str, state: FSMContext):
    """Начать создание челленджа"""
    if not is_admin(user):
        return
    
    await state.set_state(CreateChallengeStates.waiting_for_slug)
    await callback.message.edit_text(
        "📝 Создание нового челленджа\n\n"
        "Шаг 1/6: Введите slug челленджа (латиница, snake_case):\n"
        "Например: morning_prayer\n\n"
        "Slug используется как идентификатор челленджа."
    )
    await callback.answer()


@router.message(CreateChallengeStates.waiting_for_slug)
async def admin_create_challenge_slug(message: Message, user: dict, lang: str, state: FSMContext):
    """Получение slug"""
    if not is_admin(user):
        return
    
    slug = message.text.strip()
    
    # Простая валидация
    if not slug.replace('_', '').isalnum():
        await message.answer("❌ Slug должен содержать только буквы, цифры и _\nПопробуйте ещё раз:")
        return
    
    await state.update_data(slug=slug)
    await state.set_state(CreateChallengeStates.waiting_for_title)
    
    await message.answer(
        f"✅ Slug: <code>{slug}</code>\n\n"
        "Шаг 2/6: Введите название челленджа:\n"
        "Например: Утренний намаз джамаатом\n\n"
        "Это название увидят пользователи.",
        parse_mode='HTML'
    )


@router.message(CreateChallengeStates.waiting_for_title)
async def admin_create_challenge_title(message: Message, user: dict, lang: str, state: FSMContext):
    """Получение названия"""
    if not is_admin(user):
        return
    
    title = message.text.strip()
    await state.update_data(title=title)
    await state.set_state(CreateChallengeStates.waiting_for_description)
    
    await message.answer(
        f"✅ Название: {title}\n\n"
        "Шаг 3/6: Введите описание челленджа (1-2 предложения):\n"
        "Например: Ежедневная молитва Фаджр в мечети\n\n"
        "Или отправьте '-' чтобы пропустить."
    )


@router.message(CreateChallengeStates.waiting_for_description)
async def admin_create_challenge_description(message: Message, user: dict, lang: str, state: FSMContext):
    """Получение описания"""
    if not is_admin(user):
        return
    
    description = message.text.strip()
    if description == '-':
        description = None
    
    await state.update_data(description=description)
    await state.set_state(CreateChallengeStates.waiting_for_questions)
    
    await message.answer(
        f"✅ Описание: {description or 'Не указано'}\n\n"
        "Шаг 4/6: Введите вопросы для челленджа:\n\n"
        "• Можете ввести один вопрос или несколько через новую строку\n"
        "• Каждый день будет выбираться случайный вопрос из списка\n\n"
        "Пример:\n"
        "Читал ли ты сегодня утренний намаз джамаатом?\n"
        "Совершил ли ты фаджр в мечети сегодня?"
    )


@router.message(CreateChallengeStates.waiting_for_questions)
async def admin_create_challenge_questions(message: Message, user: dict, lang: str, state: FSMContext):
    """Получение вопросов"""
    if not is_admin(user):
        return
    
    questions_text = message.text.strip()
    questions_list = [q.strip() for q in questions_text.split('\n') if q.strip()]
    
    if not questions_list:
        await message.answer("❌ Введите хотя бы один вопрос!")
        return
    
    await state.update_data(questions=questions_list)
    await state.set_state(CreateChallengeStates.waiting_for_kind)
    
    from bot.keyboards import get_challenge_kind_keyboard
    
    questions_preview = "\n".join([f"{i+1}. {q[:50]}..." if len(q) > 50 else f"{i+1}. {q}" 
                                   for i, q in enumerate(questions_list)])
    
    await message.answer(
        f"✅ Вопросов: {len(questions_list)}\n\n"
        f"{questions_preview}\n\n"
        "Шаг 5/6: Выберите тип вопроса:",
        reply_markup=get_challenge_kind_keyboard()
    )


@router.callback_query(F.data.startswith("kind:"), CreateChallengeStates.waiting_for_kind)
async def admin_create_challenge_kind(callback: CallbackQuery, user: dict, lang: str, state: FSMContext):
    """Получение kind"""
    if not is_admin(user):
        return
    
    kind = callback.data.split(':')[1]
    await state.update_data(kind=kind)
    await state.set_state(CreateChallengeStates.waiting_for_send_time)
    
    kind_names = {
        'yes_no': 'Да/Нет',
        'count': 'Ввод числа',
        'scale_1_5': 'Шкала 1-5'
    }
    
    await callback.message.edit_text(
        f"✅ Тип: {kind_names[kind]}\n\n"
        "Шаг 6/6: Введите время отправки (формат HH:MM):\n"
        "Например: 08:00 или 20:30\n\n"
        "Это время по местному часовому поясу каждого пользователя."
    )
    await callback.answer()


@router.message(CreateChallengeStates.waiting_for_send_time)
async def admin_create_challenge_send_time(message: Message, user: dict, lang: str, state: FSMContext):
    """Получение send_time и создание челленджа"""
    if not is_admin(user):
        return
    
    send_time = message.text.strip()
    
    # Валидация времени
    try:
        hours, minutes = send_time.split(':')
        hours = int(hours)
        minutes = int(minutes)
        
        if not (0 <= hours <= 23 and 0 <= minutes <= 59):
            raise ValueError()
    except:
        await message.answer("❌ Неверный формат времени. Используйте HH:MM (например, 08:00)\nПопробуйте ещё раз:")
        return
    
    # Получаем все данные
    data = await state.get_data()
    slug = data['slug']
    title = data['title']
    description = data.get('description')
    questions = data['questions']
    kind = data['kind']
    
    # Генерируем ключи для i18n
    title_key = f"challenge.{slug}.title"
    description_key = f"challenge.{slug}.description" if description else None
    question_keys = [f"challenge.{slug}.question{i+1}" for i in range(len(questions))]
    
    # Создаём челлендж
    await db.create_challenge(
        slug=slug,
        title_key=title_key,
        description_key=description_key,
        questions=question_keys,
        kind=kind,
        send_time=send_time
    )
    
    await state.clear()
    
    # Формируем инструкцию для добавления переводов
    i18n_example = f'"challenge.{slug}.title": "{title}",\n'
    if description:
        i18n_example += f'"challenge.{slug}.description": "{description}",\n'
    for i, q in enumerate(questions):
        i18n_example += f'"challenge.{slug}.question{i+1}": "{q}",\n'
    
    await message.answer(
        f"✅ Челлендж '<b>{title}</b>' создан!\n\n"
        f"Slug: <code>{slug}</code>\n"
        f"Тип: {kind}\n"
        f"Вопросов: {len(questions)}\n"
        f"Время: {send_time}\n\n"
        f"⚠️ <b>ВАЖНО!</b> Добавьте переводы в файлы:\n"
        f"<code>app/i18n/ru.json</code>\n"
        f"<code>app/i18n/en.json</code>\n"
        f"<code>app/i18n/ar.json</code>\n\n"
        f"Пример для русского:\n"
        f"<code>{i18n_example}</code>\n\n"
        f"После добавления переводов перезапустите бота:\n"
        f"<code>docker-compose restart bot</code>",
        parse_mode='HTML'
    )


@router.callback_query(F.data == "admin_challenges")
async def admin_challenges_back(callback: CallbackQuery, user: dict, lang: str):
    """Вернуться к списку челленджей (админ)"""
    if not is_admin(user):
        return
    
    challenges = await db.get_all_challenges()
    keyboard = get_admin_challenges_keyboard(challenges, lang)
    
    await callback.message.edit_text(
        i18n.t(lang, 'admin.challenges.list'),
        reply_markup=keyboard
    )
    await callback.answer()


@router.callback_query(F.data == "admin_panel")
async def admin_panel_back(callback: CallbackQuery, user: dict, lang: str):
    """Вернуться в админ-панель"""
    if not is_admin(user):
        return
    
    await callback.message.delete()
    await callback.message.answer(
        i18n.t(lang, 'admin.panel'),
        reply_markup=get_admin_panel_menu(lang)
    )
    await callback.answer()


@router.message(F.text.in_([
    i18n.t('ru', 'admin.menu.stats'),
    i18n.t('en', 'admin.menu.stats'),
    i18n.t('ar', 'admin.menu.stats')
]))
async def admin_stats(message: Message, user: dict, lang: str):
    """Общая статистика (админ)"""
    if not is_admin(user):
        return
    
    # Можно добавить общую статистику по боту
    users = await db.get_all_users()
    challenges = await db.get_all_challenges()
    
    text = f"<b>{i18n.t(lang, 'admin.stats.title')}</b>\n\n"
    text += f"Всего пользователей: {len(users)}\n"
    text += f"Всего челленджей: {len(challenges)}"
    
    await message.answer(text, parse_mode='HTML')


@router.message(F.text == i18n.t('ru', 'button.back'))
async def admin_back_to_main(message: Message, user: dict, lang: str):
    """Вернуться в главное меню"""
    is_admin_user = is_admin(user)
    
    await message.answer(
        i18n.t(lang, 'welcome'),
        reply_markup=get_main_menu(lang, is_admin_user)
    )