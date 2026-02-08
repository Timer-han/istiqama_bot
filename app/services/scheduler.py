"""
Модуль планировщика ежедневных рассылок
"""
import asyncio
from datetime import datetime, time, date
from typing import Dict, Any
import pytz
from aiogram import Bot

from services.db import db
from services.i18n import i18n


class Scheduler:
    def __init__(self, bot: Bot):
        self.bot = bot
        self.running = False
    
    async def start(self):
        """Запустить планировщик"""
        self.running = True
        print("✅ Scheduler started")
        
        # Запускаем оба таска
        await asyncio.gather(
            self.daily_questions_loop(),
            self.auto_kick_loop()
        )
    
    async def stop(self):
        """Остановить планировщик"""
        self.running = False
        print("Scheduler stopped")
    
    async def daily_questions_loop(self):
        """Основной цикл отправки ежедневных вопросов"""
        while self.running:
            try:
                await self.send_daily_questions()
            except Exception as e:
                print(f"Error in daily_questions_loop: {e}")
            
            # Проверяем каждую минуту
            await asyncio.sleep(60)
    
    async def auto_kick_loop(self):
        """Цикл автоматического исключения неактивных пользователей"""
        while self.running:
            try:
                await self.auto_kick_inactive_users()
            except Exception as e:
                print(f"Error in auto_kick_loop: {e}")
            
            # Проверяем раз в час
            await asyncio.sleep(3600)
    
    async def send_daily_questions(self):
        """Отправка ежедневных вопросов"""
        challenges = await db.get_all_challenges()
        
        for challenge in challenges:
            await self.process_challenge(challenge)
    
    async def process_challenge(self, challenge: Dict[str, Any]):
        """Обработка одного челленджа"""
        challenge_id = challenge['id']
        send_time = challenge['send_time']
        
        # Получаем всех пользователей этого челленджа
        users = await db.get_users_for_daily_question(challenge_id, str(send_time))
        
        for user in users:
            await self.send_question_to_user(user, challenge)
    
    async def send_question_to_user(self, user: Dict[str, Any], challenge: Dict[str, Any]):
        """Отправить вопрос конкретному пользователю"""
        try:
            # Получаем локальное время пользователя
            user_tz = pytz.timezone(user['timezone'])
            now_user = datetime.now(user_tz)
            current_time = now_user.time()
            local_day = now_user.date()
            
            # Время отправки челленджа
            send_time = challenge['send_time']
            
            # Проверяем, совпадает ли текущее время с временем отправки (с точностью до минуты)
            if not self.is_time_match(current_time, send_time):
                return
            
            # Проверяем, не ответил ли уже сегодня
            has_answered = await db.has_answered_today(user['id'], challenge['id'], local_day)
            if has_answered:
                return
            
            # Отправляем вопрос
            await self.send_challenge_question(user, challenge)
            
        except Exception as e:
            print(f"Error sending question to user {user['telegram_id']}: {e}")
    
    def is_time_match(self, current_time: time, send_time: time) -> bool:
        """Проверить совпадение времени (с точностью до минуты)"""
        return (
            current_time.hour == send_time.hour and
            current_time.minute == send_time.minute
        )
    
    async def send_challenge_question(self, user: Dict[str, Any], challenge: Dict[str, Any]):
        """Отправить вопрос челленджа"""
        from bot.keyboards import get_challenge_answer_keyboard
        import random
        
        lang = user['language']
        
        # Выбираем рандомный вопрос из массива
        questions = challenge['questions']
        if isinstance(questions, list) and questions:
            question_key = random.choice(questions)
        else:
            # Fallback на первый вопрос
            question_key = questions[0] if isinstance(questions, list) else questions
        
        question_text = i18n.t(lang, question_key)
        keyboard = get_challenge_answer_keyboard(challenge['kind'], challenge['id'], lang)
        
        await self.bot.send_message(
            user['telegram_id'],
            question_text,
            reply_markup=keyboard
        )
    
    async def auto_kick_inactive_users(self):
        """Автоматическое исключение неактивных пользователей"""
        inactive_users = await db.get_inactive_users()
        
        for item in inactive_users:
            try:
                # Удаляем из челленджа
                await db.leave_challenge(item['user_id'], item['challenge_id'])
                
                # Отправляем уведомление
                lang = 'ru'  # Можно получить из БД
                title = i18n.t(lang, item['title_key'])
                message = i18n.t(lang, 'challenges.kicked', title=title)
                
                await self.bot.send_message(item['telegram_id'], message)
                
                print(f"Kicked user {item['telegram_id']} from challenge {item['challenge_id']}")
                
            except Exception as e:
                print(f"Error kicking user {item['telegram_id']}: {e}")


# Хелпер для создания экземпляра
def create_scheduler(bot: Bot) -> Scheduler:
    return Scheduler(bot)