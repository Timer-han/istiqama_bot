"""
Главный файл бота
"""
import asyncio
import os
import sys
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

# Добавляем родительскую директорию в путь
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from services.db import db
from services.scheduler import create_scheduler
from services.aggregation import create_aggregation
from bot.middlewares import UserMiddleware
from bot import handlers_user, handlers_admin


# Инициализация бота
BOT_TOKEN = os.getenv('BOT_TOKEN')
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN environment variable is not set")

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)

dp = Dispatcher()


async def main():
    """Главная функция"""
    print("🚀 Starting Istiqama Bot...")
    
    # Подключаемся к БД
    await db.connect()
    
    # Регистрируем middleware
    dp.message.middleware(UserMiddleware())
    dp.callback_query.middleware(UserMiddleware())
    
    # Регистрируем роутеры
    dp.include_router(handlers_user.router)
    dp.include_router(handlers_admin.router)
    
    # Создаём планировщик и агрегацию
    scheduler = create_scheduler(bot)
    aggregation = create_aggregation()
    
    # Запускаем фоновые задачи
    asyncio.create_task(scheduler.start())
    asyncio.create_task(aggregation.start())
    
    # Запускаем бота
    try:
        print("✅ Bot started successfully")
        await dp.start_polling(bot)
    finally:
        await db.disconnect()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("Bot stopped")
