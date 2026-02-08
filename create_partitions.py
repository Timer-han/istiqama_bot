#!/usr/bin/env python3
"""
Скрипт для создания новых партиций для таблицы events
Запускать 1 раз в год для создания партиций на следующий год
"""

import asyncio
import asyncpg
import os
from datetime import datetime, timedelta


async def create_partitions():
    """Создать партиции на следующий год"""
    database_url = os.getenv('DATABASE_URL', 'postgresql://istiqama:istiqama_pass@localhost:5432/istiqama')
    
    conn = await asyncpg.connect(database_url)
    
    # Начинаем с текущего месяца + 1
    current_date = datetime.now()
    start_date = datetime(current_date.year, current_date.month, 1) + timedelta(days=32)
    start_date = start_date.replace(day=1)
    
    # Создаём партиции на 12 месяцев вперёд
    for i in range(12):
        partition_date = start_date + timedelta(days=32 * i)
        partition_date = partition_date.replace(day=1)
        
        year = partition_date.year
        month = partition_date.month
        
        # Следующий месяц
        next_month = partition_date + timedelta(days=32)
        next_month = next_month.replace(day=1)
        
        partition_name = f"events_{year}_{month:02d}"
        
        # Проверяем, существует ли партиция
        exists = await conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM pg_tables WHERE tablename = $1)",
            partition_name
        )
        
        if exists:
            print(f"Partition {partition_name} already exists, skipping")
            continue
        
        # Создаём партицию
        create_sql = f"""
        CREATE TABLE {partition_name} PARTITION OF events
        FOR VALUES FROM ('{partition_date.strftime('%Y-%m-%d')}') TO ('{next_month.strftime('%Y-%m-%d')}')
        """
        
        await conn.execute(create_sql)
        print(f"✅ Created partition: {partition_name}")
    
    await conn.close()
    print("✅ All partitions created successfully")


if __name__ == '__main__':
    asyncio.run(create_partitions())
