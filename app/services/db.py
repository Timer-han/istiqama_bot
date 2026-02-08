"""
Модуль для работы с базой данных
"""
import asyncpg
import os
from datetime import datetime, date
from typing import Optional, List, Dict, Any
import pytz


class Database:
    def __init__(self):
        self.pool: Optional[asyncpg.Pool] = None
    
    async def connect(self):
        """Создание пула подключений"""
        database_url = os.getenv('DATABASE_URL')
        self.pool = await asyncpg.create_pool(database_url, min_size=5, max_size=20)
        print("✅ Database connected")
    
    async def disconnect(self):
        """Закрытие пула подключений"""
        if self.pool:
            await self.pool.close()
            print("Database disconnected")
    
    # === USERS ===
    
    async def get_or_create_user(self, telegram_id: int, username: str = None) -> Dict[str, Any]:
        """Получить или создать пользователя"""
        async with self.pool.acquire() as conn:
            user = await conn.fetchrow(
                "SELECT * FROM users WHERE telegram_id = $1",
                telegram_id
            )
            
            if user:
                return dict(user)
            
            user = await conn.fetchrow(
                """
                INSERT INTO users (telegram_id, username)
                VALUES ($1, $2)
                RETURNING *
                """,
                telegram_id, username
            )
            return dict(user)
    
    async def update_user_language(self, user_id: int, language: str):
        """Обновить язык пользователя"""
        async with self.pool.acquire() as conn:
            await conn.execute(
                "UPDATE users SET language = $1 WHERE id = $2",
                language, user_id
            )
    
    async def toggle_notifications(self, user_id: int) -> bool:
        """Переключить уведомления"""
        async with self.pool.acquire() as conn:
            new_status = await conn.fetchval(
                """
                UPDATE users 
                SET notifications_enabled = NOT notifications_enabled
                WHERE id = $1
                RETURNING notifications_enabled
                """,
                user_id
            )
            return new_status
    
    async def get_all_users(self) -> List[Dict[str, Any]]:
        """Получить всех пользователей"""
        async with self.pool.acquire() as conn:
            rows = await conn.fetch("SELECT * FROM users")
            return [dict(row) for row in rows]
    
    # === CHALLENGES ===
    
    async def get_all_challenges(self, language: str = 'ru') -> List[Dict[str, Any]]:
        """Получить все челленджи с переводами"""
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT c.*, ct.title, ct.description, ct.questions
                FROM challenges c
                LEFT JOIN challenge_translations ct ON c.id = ct.challenge_id AND ct.language = $1
                ORDER BY c.created_at
                """,
                language
            )
            return [dict(row) for row in rows]
    
    async def get_challenge_by_id(self, challenge_id: int, language: str = 'ru') -> Optional[Dict[str, Any]]:
        """Получить челлендж по ID с переводами"""
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT c.*, ct.title, ct.description, ct.questions
                FROM challenges c
                LEFT JOIN challenge_translations ct ON c.id = ct.challenge_id AND ct.language = $1
                WHERE c.id = $2
                """,
                language, challenge_id
            )
            return dict(row) if row else None
    
    async def delete_challenge(self, challenge_id: int):
        """Удалить челлендж"""
        async with self.pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM challenges WHERE id = $1",
                challenge_id
            )
    
    async def create_challenge(self, slug: str, kind: str, send_time: str, 
                              title: str, description: str, questions: list,
                              language: str = 'ru', image_url: str = None) -> Dict[str, Any]:
        """Создать новый челлендж с переводами"""
        import json
        async with self.pool.acquire() as conn:
            # Создаём челлендж
            challenge = await conn.fetchrow(
                """
                INSERT INTO challenges (slug, kind, send_time, image_url)
                VALUES ($1, $2, $3::time, $4)
                RETURNING *
                """,
                slug, kind, send_time, image_url
            )
            
            # Добавляем перевод
            await conn.execute(
                """
                INSERT INTO challenge_translations (challenge_id, language, title, description, questions)
                VALUES ($1, $2, $3, $4, $5::jsonb)
                """,
                challenge['id'], language, title, description, json.dumps(questions)
            )
            
            return dict(challenge)
    
    async def add_challenge_translation(self, challenge_id: int, language: str,
                                       title: str, description: str, questions: list):
        """Добавить перевод для челленджа"""
        import json
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO challenge_translations (challenge_id, language, title, description, questions)
                VALUES ($1, $2, $3, $4, $5::jsonb)
                ON CONFLICT (challenge_id, language) 
                DO UPDATE SET title = $3, description = $4, questions = $5::jsonb
                """,
                challenge_id, language, title, description, json.dumps(questions)
            )
    
    async def get_challenge_languages(self, challenge_id: int) -> List[str]:
        """Получить список языков для челленджа"""
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT language FROM challenge_translations WHERE challenge_id = $1",
                challenge_id
            )
            return [row['language'] for row in rows]
    
    # === USER CHALLENGES ===
    
    async def get_user_challenges(self, user_id: int) -> List[Dict[str, Any]]:
        """Получить челленджи пользователя"""
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT c.*, uc.last_answer_day
                FROM challenges c
                JOIN user_challenges uc ON c.id = uc.challenge_id
                WHERE uc.user_id = $1
                ORDER BY c.created_at
                """,
                user_id
            )
            return [dict(row) for row in rows]
    
    async def join_challenge(self, user_id: int, challenge_id: int):
        """Присоединиться к челленджу"""
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO user_challenges (user_id, challenge_id)
                VALUES ($1, $2)
                ON CONFLICT (user_id, challenge_id) DO NOTHING
                """,
                user_id, challenge_id
            )
    
    async def leave_challenge(self, user_id: int, challenge_id: int):
        """Покинуть челлендж"""
        async with self.pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM user_challenges WHERE user_id = $1 AND challenge_id = $2",
                user_id, challenge_id
            )
    
    async def is_user_in_challenge(self, user_id: int, challenge_id: int) -> bool:
        """Проверить участие в челлендже"""
        async with self.pool.acquire() as conn:
            exists = await conn.fetchval(
                "SELECT EXISTS(SELECT 1 FROM user_challenges WHERE user_id = $1 AND challenge_id = $2)",
                user_id, challenge_id
            )
            return exists
    
    async def get_challenge_participants_count(self, challenge_id: int) -> int:
        """Количество участников челленджа"""
        async with self.pool.acquire() as conn:
            count = await conn.fetchval(
                "SELECT COUNT(*) FROM user_challenges WHERE challenge_id = $1",
                challenge_id
            )
            return count or 0
    
    # === EVENTS ===
    
    async def has_answered_today(self, user_id: int, challenge_id: int, local_day: date) -> bool:
        """Проверить, ответил ли пользователь сегодня"""
        async with self.pool.acquire() as conn:
            exists = await conn.fetchval(
                """
                SELECT EXISTS(
                    SELECT 1 FROM events 
                    WHERE user_id = $1 AND challenge_id = $2 AND local_day = $3
                )
                """,
                user_id, challenge_id, local_day
            )
            return exists
    
    async def record_event(self, user_id: int, challenge_id: int, local_day: date, payload: Dict[str, Any]):
        """Записать событие"""
        async with self.pool.acquire() as conn:
            # Записываем событие
            await conn.execute(
                """
                INSERT INTO events (user_id, challenge_id, local_day, payload)
                VALUES ($1, $2, $3, $4)
                """,
                user_id, challenge_id, local_day, payload
            )
            
            # Обновляем last_answer_day
            await conn.execute(
                """
                UPDATE user_challenges
                SET last_answer_day = $3
                WHERE user_id = $1 AND challenge_id = $2
                """,
                user_id, challenge_id, local_day
            )
    
    async def get_users_for_daily_question(self, challenge_id: int, send_time: str) -> List[Dict[str, Any]]:
        """Получить пользователей для ежедневного вопроса"""
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT u.*, uc.last_answer_day
                FROM users u
                JOIN user_challenges uc ON u.id = uc.user_id
                WHERE uc.challenge_id = $1 
                  AND u.notifications_enabled = TRUE
                """,
                challenge_id
            )
            return [dict(row) for row in rows]
    
    async def get_inactive_users(self) -> List[Dict[str, Any]]:
        """Получить неактивных пользователей (не отвечали 3 дня)"""
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT uc.user_id, uc.challenge_id, u.telegram_id, c.title_key
                FROM user_challenges uc
                JOIN users u ON u.id = uc.user_id
                JOIN challenges c ON c.id = uc.challenge_id
                WHERE uc.last_answer_day IS NOT NULL
                  AND CURRENT_DATE - uc.last_answer_day >= 3
                """
            )
            return [dict(row) for row in rows]
    
    # === STATS ===
    
    async def get_user_stats_today(self, user_id: int, local_day: date) -> Dict[str, int]:
        """Статистика пользователя за сегодня"""
        async with self.pool.acquire() as conn:
            # Количество челленджей пользователя
            total = await conn.fetchval(
                "SELECT COUNT(*) FROM user_challenges WHERE user_id = $1",
                user_id
            )
            
            # Количество ответов сегодня
            answered = await conn.fetchval(
                """
                SELECT COUNT(*) FROM events 
                WHERE user_id = $1 AND local_day = $2
                """,
                user_id, local_day
            )
            
            return {'total': total or 0, 'answered': answered or 0}
    
    async def get_user_stats_week(self, user_id: int) -> Dict[str, Any]:
        """Статистика пользователя за неделю"""
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT 
                    COUNT(*) as total_responses,
                    COUNT(DISTINCT local_day) as days_active,
                    COUNT(DISTINCT challenge_id) as challenges_active
                FROM events 
                WHERE user_id = $1 
                  AND local_day >= CURRENT_DATE - INTERVAL '7 days'
                """,
                user_id
            )
            return dict(row) if row else {'total_responses': 0, 'days_active': 0, 'challenges_active': 0}
    
    async def get_challenge_stats_today(self, challenge_id: int, day: date) -> int:
        """Статистика челленджа за сегодня"""
        async with self.pool.acquire() as conn:
            count = await conn.fetchval(
                "SELECT COUNT(*) FROM events WHERE challenge_id = $1 AND local_day = $2",
                challenge_id, day
            )
            return count or 0
    
    async def get_challenge_stats_week(self, challenge_id: int) -> int:
        """Статистика челленджа за неделю"""
        async with self.pool.acquire() as conn:
            count = await conn.fetchval(
                """
                SELECT COUNT(*) FROM events 
                WHERE challenge_id = $1 
                  AND local_day >= CURRENT_DATE - INTERVAL '7 days'
                """,
                challenge_id
            )
            return count or 0
    
    # === AGGREGATION ===
    
    async def get_new_events(self, last_processed_id: int, batch_size: int = 1000) -> List[Dict[str, Any]]:
        """Получить новые события для агрегации"""
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT * FROM events 
                WHERE id > $1 
                ORDER BY id 
                LIMIT $2
                """,
                last_processed_id, batch_size
            )
            return [dict(row) for row in rows]
    
    async def upsert_daily_stats(self, challenge_id: int, day: date, payload: Dict[str, Any]):
        """UPSERT статистики за день"""
        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO daily_challenge_stats (challenge_id, day, total_responses, sum_counts, max_count)
                VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT (challenge_id, day) 
                DO UPDATE SET
                    total_responses = daily_challenge_stats.total_responses + EXCLUDED.total_responses,
                    sum_counts = daily_challenge_stats.sum_counts + EXCLUDED.sum_counts,
                    max_count = GREATEST(daily_challenge_stats.max_count, EXCLUDED.max_count)
                """,
                challenge_id, day, 
                payload.get('total_responses', 1),
                payload.get('sum_counts', 0),
                payload.get('max_count', 0)
            )
    
    async def update_aggregation_cursor(self, last_id: int):
        """Обновить курсор агрегации"""
        async with self.pool.acquire() as conn:
            await conn.execute(
                "UPDATE aggregation_cursor SET last_processed_id = $1, last_processed_ts = NOW() WHERE id = 1",
                last_id
            )
    
    async def get_aggregation_cursor(self) -> int:
        """Получить курсор агрегации"""
        async with self.pool.acquire() as conn:
            last_id = await conn.fetchval(
                "SELECT last_processed_id FROM aggregation_cursor WHERE id = 1"
            )
            return last_id or 0


# Глобальный экземпляр
db = Database()