"""
Модуль middleware
"""
from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery

from services.db import db


class UserMiddleware(BaseMiddleware):
    """
    Middleware для автоматического создания/получения пользователя
    """
    
    async def __call__(
        self,
        handler: Callable[[Message | CallbackQuery, Dict[str, Any]], Awaitable[Any]],
        event: Message | CallbackQuery,
        data: Dict[str, Any]
    ) -> Any:
        # Получаем telegram_id
        if isinstance(event, Message):
            telegram_id = event.from_user.id
            username = event.from_user.username
        elif isinstance(event, CallbackQuery):
            telegram_id = event.from_user.id
            username = event.from_user.username
        else:
            return await handler(event, data)
        
        # Получаем или создаём пользователя
        user = await db.get_or_create_user(telegram_id, username)
        
        # Добавляем в data
        data['user'] = user
        data['lang'] = user.get('language', 'ru')
        
        return await handler(event, data)
