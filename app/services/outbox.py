"""
Модуль для рассылок сообщений
"""
from typing import List, Dict, Any
from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest

from services.db import db


class Outbox:
    def __init__(self, bot: Bot):
        self.bot = bot
    
    async def broadcast_message(self, text: str, users: List[Dict[str, Any]] = None) -> Dict[str, int]:
        """
        Рассылка сообщения всем пользователям
        
        Args:
            text: Текст сообщения
            users: Список пользователей (если None, то всем)
        
        Returns:
            Словарь с результатами: {'success': X, 'failed': Y}
        """
        if users is None:
            users = await db.get_all_users()
        
        success = 0
        failed = 0
        
        for user in users:
            try:
                await self.bot.send_message(user['telegram_id'], text)
                success += 1
            except (TelegramForbiddenError, TelegramBadRequest) as e:
                # Пользователь заблокировал бота или удалил аккаунт
                failed += 1
                print(f"Failed to send to {user['telegram_id']}: {e}")
            except Exception as e:
                failed += 1
                print(f"Error sending to {user['telegram_id']}: {e}")
        
        return {'success': success, 'failed': failed}


# Хелпер для создания экземпляра
def create_outbox(bot: Bot) -> Outbox:
    return Outbox(bot)
