-- Создание таблицы пользователей
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    telegram_id BIGINT UNIQUE NOT NULL,
    username VARCHAR(255),
    city VARCHAR(255),
    country VARCHAR(255),
    lat DECIMAL(10, 8),
    lon DECIMAL(11, 8),
    timezone VARCHAR(50) DEFAULT 'UTC',
    language VARCHAR(10) DEFAULT 'ru',
    notifications_enabled BOOLEAN DEFAULT TRUE,
    registered_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_users_telegram_id ON users(telegram_id);

-- Создание таблицы челленджей
CREATE TABLE challenges (
    id SERIAL PRIMARY KEY,
    slug VARCHAR(100) UNIQUE NOT NULL,
    kind VARCHAR(20) NOT NULL CHECK (kind IN ('yes_no', 'count', 'scale_1_5')),
    send_time TIME NOT NULL,
    image_url TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_challenges_slug ON challenges(slug);

-- Создание таблицы переводов челленджей
CREATE TABLE challenge_translations (
    id SERIAL PRIMARY KEY,
    challenge_id INTEGER REFERENCES challenges(id) ON DELETE CASCADE,
    language VARCHAR(10) NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    questions JSONB NOT NULL, -- массив вопросов для этого языка
    UNIQUE (challenge_id, language)
);

CREATE INDEX idx_challenge_translations_lang ON challenge_translations(challenge_id, language);

-- Создание таблицы участия в челленджах
CREATE TABLE user_challenges (
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    challenge_id INTEGER REFERENCES challenges(id) ON DELETE CASCADE,
    joined_at TIMESTAMP DEFAULT NOW(),
    last_answer_day DATE,
    PRIMARY KEY (user_id, challenge_id)
);

CREATE INDEX idx_user_challenges_last_answer ON user_challenges(last_answer_day);

-- Создание партиционированной таблицы событий
CREATE TABLE events (
    id BIGSERIAL,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    challenge_id INTEGER NOT NULL REFERENCES challenges(id) ON DELETE CASCADE,
    event_ts TIMESTAMP NOT NULL DEFAULT NOW(),
    local_day DATE NOT NULL,
    payload JSONB,
    PRIMARY KEY (id, event_ts)
) PARTITION BY RANGE (event_ts);

-- Создание партиций на год вперёд (по месяцам)
CREATE TABLE events_2025_02 PARTITION OF events
    FOR VALUES FROM ('2025-02-01') TO ('2025-03-01');

CREATE TABLE events_2025_03 PARTITION OF events
    FOR VALUES FROM ('2025-03-01') TO ('2025-04-01');

CREATE TABLE events_2025_04 PARTITION OF events
    FOR VALUES FROM ('2025-04-01') TO ('2025-05-01');

CREATE TABLE events_2025_05 PARTITION OF events
    FOR VALUES FROM ('2025-05-01') TO ('2025-06-01');

CREATE TABLE events_2025_06 PARTITION OF events
    FOR VALUES FROM ('2025-06-01') TO ('2025-07-01');

CREATE TABLE events_2025_07 PARTITION OF events
    FOR VALUES FROM ('2025-07-01') TO ('2025-08-01');

CREATE TABLE events_2025_08 PARTITION OF events
    FOR VALUES FROM ('2025-08-01') TO ('2025-09-01');

CREATE TABLE events_2025_09 PARTITION OF events
    FOR VALUES FROM ('2025-09-01') TO ('2025-10-01');

CREATE TABLE events_2025_10 PARTITION OF events
    FOR VALUES FROM ('2025-10-01') TO ('2025-11-01');

CREATE TABLE events_2025_11 PARTITION OF events
    FOR VALUES FROM ('2025-11-01') TO ('2025-12-01');

CREATE TABLE events_2025_12 PARTITION OF events
    FOR VALUES FROM ('2025-12-01') TO ('2026-01-01');

CREATE TABLE events_2026_01 PARTITION OF events
    FOR VALUES FROM ('2026-01-01') TO ('2026-02-01');

CREATE TABLE events_2026_02 PARTITION OF events
    FOR VALUES FROM ('2026-02-01') TO ('2026-03-01');

CREATE INDEX idx_events_user_challenge ON events(user_id, challenge_id, local_day);
CREATE INDEX idx_events_local_day ON events(local_day);

-- Создание таблицы ежедневной статистики
CREATE TABLE daily_challenge_stats (
    challenge_id INTEGER REFERENCES challenges(id) ON DELETE CASCADE,
    day DATE NOT NULL,
    total_responses INTEGER DEFAULT 0,
    sum_counts BIGINT DEFAULT 0,
    max_count INTEGER DEFAULT 0,
    PRIMARY KEY (challenge_id, day)
);

CREATE INDEX idx_daily_stats_day ON daily_challenge_stats(day);

-- Создание таблицы для отслеживания обработанных событий (для aggregation)
CREATE TABLE aggregation_cursor (
    id INTEGER PRIMARY KEY DEFAULT 1,
    last_processed_id BIGINT DEFAULT 0,
    last_processed_ts TIMESTAMP DEFAULT NOW()
);

INSERT INTO aggregation_cursor (id, last_processed_id) VALUES (1, 0);

-- Вставка примеров челленджей
INSERT INTO challenges (slug, kind, send_time) VALUES
('fajr_jamaah', 'yes_no', '06:00:00'),
('quran_pages', 'count', '21:00:00'),
('dhikr_count', 'count', '22:00:00'),
('ibadah_rating', 'scale_1_5', '23:00:00');

-- Русские переводы
INSERT INTO challenge_translations (challenge_id, language, title, description, questions) VALUES
(1, 'ru', 'Фаджр джамаатом', 'Ежедневная молитва Фаджр в мечети', 
 '["Читал ли ты сегодня утренний намаз джамаатом?", "Совершил ли ты фаджр в мечети сегодня?"]'::jsonb),
(2, 'ru', 'Чтение Корана', 'Ежедневное чтение Священного Корана',
 '["Сколько страниц Корана ты прочитал сегодня?"]'::jsonb),
(3, 'ru', 'Зикр', 'Поминание Аллаха',
 '["Сколько раз ты прочитал зикр сегодня?"]'::jsonb),
(4, 'ru', 'Оценка ибадата', 'Самооценка качества поклонения',
 '["Оцени свой сегодняшний ибадат от 1 до 5:"]'::jsonb);

-- Английские переводы
INSERT INTO challenge_translations (challenge_id, language, title, description, questions) VALUES
(1, 'en', 'Fajr in Jamaah', 'Daily Fajr prayer in congregation',
 '["Did you pray Fajr in congregation today?", "Did you perform Fajr at the mosque today?"]'::jsonb),
(2, 'en', 'Quran Reading', 'Daily reading of the Holy Quran',
 '["How many Quran pages did you read today?"]'::jsonb),
(3, 'en', 'Dhikr', 'Remembrance of Allah',
 '["How many times did you make dhikr today?"]'::jsonb),
(4, 'en', 'Ibadah Rating', 'Self-assessment of worship quality',
 '["Rate your ibadah today from 1 to 5:"]'::jsonb);

-- Арабские переводы
INSERT INTO challenge_translations (challenge_id, language, title, description, questions) VALUES
(1, 'ar', 'صلاة الفجر جماعة', 'صلاة الفجر اليومية في المسجد',
 '["هل صليت الفجر جماعة اليوم؟", "هل أديت الفجر في المسجد اليوم؟"]'::jsonb),
(2, 'ar', 'قراءة القرآن', 'القراءة اليومية للقرآن الكريم',
 '["كم صفحة من القرآن قرأت اليوم؟"]'::jsonb),
(3, 'ar', 'الذكر', 'ذكر الله تعالى',
 '["كم مرة ذكرت الله اليوم؟"]'::jsonb),
(4, 'ar', 'تقييم العبادة', 'التقييم الذاتي لجودة العبادة',
 '["قيّم عبادتك اليوم من 1 إلى 5:"]'::jsonb);