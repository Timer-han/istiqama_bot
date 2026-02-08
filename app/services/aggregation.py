"""
Модуль инкрементальной агрегации статистики
"""
import asyncio
from typing import Dict, Any, List

from services.db import db


class Aggregation:
    def __init__(self):
        self.running = False
        self.batch_size = 1000
    
    async def start(self):
        """Запустить worker агрегации"""
        self.running = True
        print("✅ Aggregation worker started")
        
        while self.running:
            try:
                await self.process_new_events()
            except Exception as e:
                print(f"Error in aggregation: {e}")
            
            # Проверяем каждые 10 секунд
            await asyncio.sleep(10)
    
    async def stop(self):
        """Остановить worker"""
        self.running = False
        print("Aggregation worker stopped")
    
    async def process_new_events(self):
        """Обработать новые события"""
        # Получаем курсор последней обработки
        last_id = await db.get_aggregation_cursor()
        
        # Получаем пачку новых событий
        events = await db.get_new_events(last_id, self.batch_size)
        
        if not events:
            return
        
        # Группируем по (challenge_id, day)
        groups = self.group_events(events)
        
        # Обновляем статистику
        for (challenge_id, day), group_events in groups.items():
            await self.update_stats(challenge_id, day, group_events)
        
        # Обновляем курсор
        new_last_id = max(e['id'] for e in events)
        await db.update_aggregation_cursor(new_last_id)
        
        print(f"Processed {len(events)} events, last_id: {new_last_id}")
    
    def group_events(self, events: List[Dict[str, Any]]) -> Dict[tuple, List[Dict[str, Any]]]:
        """Группировка событий по (challenge_id, day)"""
        groups = {}
        
        for event in events:
            key = (event['challenge_id'], event['local_day'])
            if key not in groups:
                groups[key] = []
            groups[key].append(event)
        
        return groups
    
    async def update_stats(self, challenge_id: int, day, events: List[Dict[str, Any]]):
        """Обновить статистику для группы событий"""
        total_responses = len(events)
        sum_counts = 0
        max_count = 0
        
        # Подсчитываем метрики
        for event in events:
            payload = event.get('payload') or {}
            
            # Для count-типов
            if 'value' in payload:
                value = int(payload['value'])
                sum_counts += value
                max_count = max(max_count, value)
        
        # UPSERT в таблицу статистики
        await db.upsert_daily_stats(
            challenge_id, 
            day,
            {
                'total_responses': total_responses,
                'sum_counts': sum_counts,
                'max_count': max_count
            }
        )


# Хелпер для создания экземпляра
def create_aggregation() -> Aggregation:
    return Aggregation()
