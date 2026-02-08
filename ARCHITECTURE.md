# Архитектура Istiqama Bot

## Обзор

Istiqama Bot — это трекер исламских привычек, работающий через автоматические ежедневные вопросы.

### Ключевые принципы

1. **Простота** — минимум абстракций, читаемый код
2. **Модульность** — чёткое разделение слоёв
3. **Расширяемость** — легко добавить новые челленджи и функции
4. **Производительность** — партиционирование, инкрементальная агрегация

## Слои приложения

### 1. Bot Layer (`app/bot/`)

Слой взаимодействия с Telegram API.

```
bot/
├─ main.py           # Точка входа, инициализация
├─ handlers_user.py  # Обработчики команд пользователя
├─ handlers_admin.py # Обработчики команд админа
├─ keyboards.py      # Клавиатуры (Reply и Inline)
└─ middlewares.py    # Middleware (автосоздание пользователя)
```

**Обязанности:**
- Обработка команд и callback-ов
- Формирование клавиатур
- Валидация ввода
- Отображение данных

**Не делает:**
- Бизнес-логику
- Прямую работу с БД (только через services)

### 2. Services Layer (`app/services/`)

Бизнес-логика и работа с данными.

```
services/
├─ db.py           # Слой доступа к данным (DAL)
├─ scheduler.py    # Планировщик ежедневных рассылок
├─ aggregation.py  # Инкрементальная агрегация статистики
├─ outbox.py       # Рассылки сообщений
└─ i18n.py         # Интернационализация
```

#### db.py — Data Access Layer

**Функции:**
- CRUD операции для всех таблиц
- Транзакции
- Сложные запросы
- Работа с пулом подключений

**Паттерны:**
- Все методы асинхронные
- Методы возвращают dict/list для удобства
- Используется connection pool (asyncpg)

**Пример:**
```python
async def get_user_challenges(user_id: int) -> List[Dict]:
    """Получить челленджи пользователя"""
    async with self.pool.acquire() as conn:
        rows = await conn.fetch(...)
        return [dict(row) for row in rows]
```

#### scheduler.py — Планировщик

**Обязанности:**
1. Отправка ежедневных вопросов
2. Автоматическое исключение неактивных пользователей

**Логика отправки вопросов:**
```
Каждую минуту:
  Для каждого челленджа:
    Для каждого пользователя:
      1. Вычислить локальное время пользователя
      2. Проверить совпадение с send_time
      3. Проверить, не ответил ли уже сегодня
      4. Отправить вопрос
```

**Логика авто-кика:**
```
Каждый час:
  SELECT пользователей WHERE last_answer_day >= 3 дня назад
  Для каждого:
    1. Удалить из user_challenges
    2. Отправить уведомление
```

#### aggregation.py — Агрегация

**Обязанности:**
- Подсчёт статистики инкрементально (НЕ через GROUP BY)

**Алгоритм:**
```
Каждые 10 секунд:
  1. Получить курсор последней обработки (last_processed_id)
  2. Выбрать пачку новых events (LIMIT 1000)
  3. Сгруппировать по (challenge_id, day)
  4. Для каждой группы:
     - Подсчитать метрики
     - UPSERT в daily_challenge_stats
  5. Обновить курсор
```

**Почему инкрементально:**
- Таблица events может содержать миллионы записей
- GROUP BY по всей таблице будет медленным
- Обрабатываем только новые записи

#### outbox.py — Рассылки

**Обязанности:**
- Массовая рассылка сообщений
- Обработка ошибок (блокировка бота и т.д.)

#### i18n.py — Интернационализация

**Обязанности:**
- Загрузка переводов из JSON
- Функция `t(lang, key, **params)` для получения переводов

**Пример:**
```python
i18n.t('ru', 'challenges.joined')
# → "✅ Ты присоединился к челленджу!"

i18n.t('ru', 'challenges.kicked', title="Фаджр джамаатом")
# → "⚠️ Ты был автоматически исключён из челленджа «Фаджр джамаатом»..."
```

### 3. I18n Layer (`app/i18n/`)

JSON-файлы с переводами.

**Структура:**
```json
{
  "key": "value",
  "key.with.params": "Text with {param}"
}
```

**Принципы:**
- Все тексты только через ключи
- Параметризация через `{param}`
- Консистентность ключей между языками

## База данных

### Схема

#### users
Хранит пользователей.

**Ключевые поля:**
- `timezone` — для вычисления локального времени
- `language` — для i18n
- `notifications_enabled` — можно отключить рассылки

#### challenges
Определения челленджей.

**Ключевые поля:**
- `title_key`, `question_key` — i18n ключи
- `kind` — тип вопроса (yes_no, count, scale_1_5)
- `send_time` — когда отправлять вопрос

#### user_challenges
Участие пользователей в челленджах.

**Ключевые поля:**
- `last_answer_day` — для авто-кика

#### events (партиционированная)
Append-only таблица событий.

**Партиционирование:**
- По месяцам (RANGE partition по event_ts)
- Автоматическое создание при запуске
- Скрипт `create_partitions.py` для добавления новых

**Зачем:**
- Быстрая вставка
- Быстрое удаление старых данных (DROP PARTITION)
- Эффективные индексы

**local_day:**
- Вычисляется при INSERT на основе timezone пользователя
- Используется для проверки "ответил ли сегодня"

#### daily_challenge_stats
Агрегированная статистика.

**Обновление:**
- Инкрементально через aggregation worker
- UPSERT при обработке новых events

### Индексы

Основные индексы для производительности:
```sql
-- Быстрый поиск пользователя
CREATE INDEX idx_users_telegram_id ON users(telegram_id);

-- Проверка ответов пользователя за день
CREATE INDEX idx_events_user_challenge ON events(user_id, challenge_id, local_day);

-- Поиск неактивных пользователей
CREATE INDEX idx_user_challenges_last_answer ON user_challenges(last_answer_day);
```

## Фоновые процессы

### Scheduler
```python
asyncio.create_task(scheduler.start())
```

Два бесконечных цикла:
1. `daily_questions_loop()` — каждые 60 сек
2. `auto_kick_loop()` — каждые 3600 сек

### Aggregation
```python
asyncio.create_task(aggregation.start())
```

Бесконечный цикл:
- `process_new_events()` — каждые 10 сек

## Потоки данных

### Регистрация пользователя

```
User sends /start
  → UserMiddleware
    → db.get_or_create_user()
      → INSERT if not exists
  → handlers_user.cmd_start()
    → Show welcome message
```

### Присоединение к челленджу

```
User clicks "Войти"
  → handlers_user.callback_join_challenge()
    → db.join_challenge()
      → INSERT INTO user_challenges
```

### Ежедневный вопрос

```
Scheduler (every minute)
  → For each challenge:
    → db.get_users_for_daily_question()
    → For each user:
      → Check local time matches send_time
      → Check not answered today
      → Send question with keyboard
```

### Ответ на вопрос

```
User clicks answer button
  → handlers_user.callback_answer_challenge()
    → Check not answered today
    → db.record_event()
      → INSERT INTO events
      → UPDATE user_challenges.last_answer_day
```

### Агрегация статистики

```
Aggregation worker (every 10 sec)
  → db.get_new_events()
    → SELECT ... WHERE id > last_processed_id LIMIT 1000
  → Group by (challenge_id, day)
  → For each group:
    → Calculate metrics
    → db.upsert_daily_stats()
      → INSERT ... ON CONFLICT UPDATE
  → db.update_aggregation_cursor()
```

## Расширяемость

### Добавление нового челленджа

1. INSERT в таблицу `challenges`
2. Добавить i18n ключи в `ru.json`, `en.json`, `ar.json`
3. Перезапустить бота

### Добавление нового языка

1. Создать `app/i18n/xx.json`
2. Скопировать структуру из `ru.json`
3. Перевести все значения
4. Перезапустить бота

### Добавление нового типа вопроса

1. Добавить новый `kind` в enum таблицы `challenges`
2. Добавить обработку в `keyboards.get_challenge_answer_keyboard()`
3. Добавить обработку в `handlers_user.callback_answer_challenge()`

### Добавление новой статистики

1. Добавить поля в `daily_challenge_stats`
2. Обновить логику в `aggregation.update_stats()`

## Производительность

### Оптимизации

1. **Connection pooling** — asyncpg pool (5-20 соединений)
2. **Партиционирование events** — быстрая вставка и удаление
3. **Инкрементальная агрегация** — обработка только новых данных
4. **Индексы** — на часто используемых запросах
5. **Батчинг** — обработка событий пачками (1000 записей)

### Узкие места

**Потенциальные:**
- Рассылка при большом количестве пользователей (>100k)
  - Решение: разбить на батчи с задержкой

- Партиции events растут
  - Решение: регулярно удалять старые (DROP PARTITION)

**Текущие ограничения:**
- Telegram API rate limits (30 msg/sec)
- PostgreSQL на одной машине

## Безопасность

### Текущая защита

1. **Проверка админов** — через переменную окружения `ADMINS`
2. **Валидация ввода** — проверка типов данных
3. **SQL injection** — параметризованные запросы (asyncpg)

### Что можно улучшить

1. Rate limiting на действия пользователей
2. Логирование подозрительной активности
3. Backup базы данных
4. Мониторинг ошибок

## Мониторинг и логирование

### Текущее логирование

```python
print("✅ Database connected")
print(f"Error in scheduler: {e}")
```

### Что можно добавить

1. Структурированные логи (JSON)
2. Уровни логирования (DEBUG, INFO, ERROR)
3. Запись в файл
4. Интеграция с Sentry/Grafana

## Тестирование

### Текущее состояние
Нет автоматических тестов (MVP).

### Рекомендации для будущего

1. **Unit тесты**
   - Тестирование `services/db.py` методов
   - Мокирование БД через pytest-asyncio

2. **Интеграционные тесты**
   - Тестирование полного потока (регистрация → челлендж → ответ)
   - Тестирование планировщика

3. **E2E тесты**
   - Использование aiogram_tests для симуляции Telegram

## Развёртывание

### Production рекомендации

1. **База данных**
   - Managed PostgreSQL (AWS RDS, DigitalOcean)
   - Регулярные бэкапы
   - Replica для read queries

2. **Бот**
   - Docker на VPS
   - Supervisor для автозапуска
   - Health checks

3. **Мониторинг**
   - Uptime monitoring
   - Error tracking (Sentry)
   - Metrics (Prometheus + Grafana)

4. **Безопасность**
   - Secrets в переменных окружения
   - HTTPS для webhook (опционально)
   - Firewall rules

## Troubleshooting

См. QUICKSTART.md раздел "Troubleshooting"

---

Удачи в разработке! 🕌
