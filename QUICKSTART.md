# Быстрый старт Istiqama Bot

## Шаг 1: Получить токен бота

1. Открыть [@BotFather](https://t.me/BotFather) в Telegram
2. Отправить `/newbot`
3. Следовать инструкциям
4. Скопировать токен

## Шаг 2: Настроить переменные окружения

```bash
cp .env.example .env
nano .env
```

Вставить:
```env
BOT_TOKEN=ваш_токен_от_BotFather
ADMINS=ваш_telegram_id
```

Как узнать свой Telegram ID:
- Написать [@userinfobot](https://t.me/userinfobot)

## Шаг 3: Запустить бота

```bash
docker-compose up -d
```

## Шаг 4: Проверить работу

```bash
# Посмотреть логи
docker-compose logs -f bot

# Должно появиться:
# ✅ Database connected
# ✅ Loaded translations: ['ru', 'en', 'ar']
# ✅ Scheduler started
# ✅ Aggregation worker started
# ✅ Bot started successfully
```

## Шаг 5: Открыть бота в Telegram

1. Найти своего бота по username
2. Нажать `/start`
3. Увидеть приветствие и меню

## Тестирование

### Для пользователя

1. Нажать "🕌 Челленджи"
2. Выбрать челлендж
3. Нажать "Войти"
4. Дождаться времени отправки вопроса (см. `send_time` в БД)

### Для админа

1. Нажать "🛠 Панель админа"
2. Попробовать функции:
   - Рассылка
   - Просмотр статистики
   - Удаление челленджа

## Изменение времени отправки челленджа

```bash
# Подключиться к БД
docker exec -it istiqama-db psql -U istiqama -d istiqama

# Изменить время
UPDATE challenges SET send_time = '10:00:00' WHERE slug = 'fajr_jamaah';
```

## Добавление нового челленджа

### Способ 1: Через бота (рекомендуется)

1. Открыть бота
2. Нажать "🛠 Панель админа"
3. Нажать "🧩 Челленджи"
4. Нажать "➕ Создать челлендж"
5. Следовать инструкциям бота:
   - Шаг 1: Ввести slug (например: `evening_dhikr`)
   - Шаг 2: Ввести title_key (например: `challenge.evening_dhikr.title`)
   - Шаг 3: Ввести question_key (например: `challenge.evening_dhikr.question`)
   - Шаг 4: Выбрать тип (Да/Нет, Ввод числа, Шкала 1-5)
   - Шаг 5: Ввести время отправки (например: `20:00`)

6. После создания добавить переводы в файлы `app/i18n/*.json`:

```json
{
  "challenge.evening_dhikr.title": "Вечерний зикр",
  "challenge.evening_dhikr.question": "Прочитал ли ты вечерний зикр?"
}
```

7. Перезапустить бота:

```bash
docker-compose restart bot
```

### Способ 2: Через SQL

```bash
# Подключиться к БД
docker exec -it istiqama-db psql -U istiqama -d istiqama

# Добавить челлендж
INSERT INTO challenges (slug, title_key, question_key, kind, send_time)
VALUES ('new_habit', 'challenge.new.title', 'challenge.new.question', 'yes_no', '12:00:00');
```

Затем добавить переводы в `app/i18n/ru.json`:

```json
{
  "challenge.new.title": "Новая привычка",
  "challenge.new.question": "Выполнил ли ты новую привычку сегодня?"
}
```

Перезапустить бота:

```bash
docker-compose restart bot
```

## Остановка бота

```bash
docker-compose down
```

## Полное удаление (с данными)

```bash
docker-compose down -v
```

## Резервное копирование БД

```bash
# Создать дамп
docker exec istiqama-db pg_dump -U istiqama istiqama > backup.sql

# Восстановить
docker exec -i istiqama-db psql -U istiqama istiqama < backup.sql
```

## Troubleshooting

### Бот не отправляет вопросы

1. Проверить timezone пользователя в БД (по умолчанию UTC)
2. Проверить `send_time` челленджа
3. Проверить, что пользователь присоединился к челленджу
4. Проверить логи: `docker-compose logs -f bot`

### Ошибка подключения к БД

```bash
# Проверить статус PostgreSQL
docker-compose ps

# Пересоздать контейнер БД
docker-compose down
docker-compose up -d postgres
# Подождать 10 секунд
docker-compose up -d bot
```

### Бот не реагирует на команды

1. Проверить, что бот запущен: `docker-compose ps`
2. Проверить логи: `docker-compose logs bot`
3. Перезапустить: `docker-compose restart bot`

## Полезные команды

```bash
# Посмотреть всех пользователей
docker exec -it istiqama-db psql -U istiqama -d istiqama -c "SELECT * FROM users;"

# Посмотреть все челленджи
docker exec -it istiqama-db psql -U istiqama -d istiqama -c "SELECT * FROM challenges;"

# Посмотреть активные участия
docker exec -it istiqama-db psql -U istiqama -d istiqama -c "SELECT * FROM user_challenges;"

# Посмотреть события за сегодня
docker exec -it istiqama-db psql -U istiqama -d istiqama -c "SELECT * FROM events WHERE local_day = CURRENT_DATE;"
```

## Следующие шаги

- Настроить свои челленджи
- Добавить переводы на другие языки
- Пригласить пользователей
- Мониторить статистику

Удачи! 🕌