markdown

# 💳 BIN2Card Bot

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

Telegram-бот для проверки банковских карт: валидация формата, проверка по алгоритму Луна и определение информации о карте (BIN, платёжная система, банк, тип, категория, страна) через собственный REST API на основе локальной базы данных BIN-номеров.

---

## ✨ Возможности

- 🤖 **Telegram-бот** на `aiogram 3`
- ✅ **Валидация формата** — 16 цифр подряд или 4 блока по 4 цифры через пробел
- 🔐 **Проверка Луна** — отсев несуществующих номеров
- 🔍 **BIN-лукап** — определение BIN, платёжной системы, банка, типа, категории, страны
- 🌐 **REST API** на `FastAPI` с авто-документацией (Swagger)
- 🔑 **Аутентификация** по `X-API-Key`
- 🚦 **Rate limiting** (`slowapi`)
- 🛡️ **Заголовки безопасности** + скрытие версии сервера
- 💾 **SQLite** — офлайн-база ~458 000 BIN-номеров (read-only)
- 👮 **Админ-команды**: статистика, топ карт, история пользователей
- 📊 **Учёт статистики**: пользователи, запросы по дням

---

## 🏗️ Архитектура

┌─────────────────┐ HTTPS ┌─────────────────┐ SQL ┌──────────────────┐
│ Telegram User │ ──────────────► │ bot.py │ ─────────────► │ bot_database.db │
└─────────────────┘ │ (aiogram) │ │ (users, requests)│
└────────┬────────┘ └──────────────────┘
│ HTTP + X-API-Key
▼
┌─────────────────┐ ┌──────────────────┐
│ api_server.py │ ─── SQL ─────► │ bin_database.db │
│ (FastAPI) │ (read-only) │ (~458k BIN-ов) │
└─────────────────┘ └──────────────────┘
text


---

## 📦 Стек технологий

- **Python** 3.11+
- **aiogram** 3.34 — Telegram-фреймворк
- **FastAPI** 0.168 — REST API
- **uvicorn** 0.58 — ASGI-сервер
- **aiosqlite** 0.22 — асинхронный SQLite
- **aiohttp** 3.14 — HTTP-клиент
- **slowapi** 0.1.10 — rate limiting
- **python-dotenv** 1.2 — конфигурация

---

## 🚀 Установка

### 1. Клонирование

```bash
git clone https://github.com/ddependence/bin2card_bot.git
cd bin2card_bot

2. Виртуальное окружение

Windows:
powershell

python -m venv venv
venv\Scripts\activate

Linux / macOS:
bash

python3 -m venv venv
source venv/bin/activate

3. Зависимости
bash

pip install -r requirements.txt

4. Скачивание базы BIN
bash

curl -O https://raw.githubusercontent.com/Techbuddie-Solutions/binlist-data/main/bins.csv

5. Импорт базы
bash

python import_bins.py

Создаст bin_database.db (~45 МБ, ~458 000 записей). 20–40 секунд.
6. Конфигурация

Скопируйте .env.example в .env и заполните:
bash

cp .env.example .env

Переменная	Описание
API_KEY	Секретный ключ API (сгенерируйте: python -c "import secrets; print(secrets.token_urlsafe(32))")
API_HOST	Адрес API (по умолчанию 0.0.0.0)
API_PORT	Порт API (по умолчанию 8000)
DOCS_ON	true — /docs доступна (dev), false — скрыта (prod)
RATE_LIMIT	Лимит запросов (например 60/minute)
BOT_TOKEN	Токен бота от @BotFather
ADMIN_IDS	Telegram ID админов через запятую (узнать: @userinfobot)
API_URL	URL API, который использует бот
API_TIMEOUT	Таймаут запросов к API (сек)
▶️ Запуск
Терминал 1 — API
bash

python api_server.py

Ожидаемый вывод:
text

INFO      bin_api  Starting API on 0.0.0.0:8000  |  docs=True  |  rate_limit=60/minute
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)

Терминал 2 — Бот
bash

python bot.py

Ожидаемый вывод:
text

🔧 API_URL: http://127.0.0.1:8000
🔑 API_KEY: ************************pQ4
👮 ADMIN_IDS: [341430097]
✅ API доступен: http://127.0.0.1:8000
✅ API_KEY принят API
✅ База бота инициализирована: bot_database.db
🚀 Бот запущен. Нажмите Ctrl+C для остановки.

📡 API
Аутентификация

Все эндпоинты, кроме /health, требуют заголовок:
text

X-API-Key: <ваш_ключ_из_.env>

Эндпоинты
Метод	URL	Описание
GET	/health	Проверка API (без ключа)
GET	/bin/{prefix}	Информация по BIN (префиксный поиск 4–8 цифр)
GET	/country/{country}	Кол-во BIN страны
GET	/countries?limit=20	Топ стран
GET	/count?country=...&brand=...	Гибкий подсчёт с фильтрами
GET	/search?country=...&brand=...	Список BIN с фильтрами
Примеры
bash

KEY="ваш_ключ"

curl -H "X-API-Key: $KEY" http://127.0.0.1:8000/bin/002102
curl -H "X-API-Key: $KEY" http://127.0.0.1:8000/country/RUSSIA
curl -H "X-API-Key: $KEY" http://127.0.0.1:8000/countries?limit=5
curl -H "X-API-Key: $KEY" "http://127.0.0.1:8000/count?country=RUSSIA&brand=MIR"
curl -H "X-API-Key: $KEY" "http://127.0.0.1:8000/search?country=RUSSIA&limit=3"

Swagger UI

При DOCS_ON=true: http://127.0.0.1:8000/docs
Нажмите Authorize → введите X-API-Key → Execute.
🎯 Использование бота
Пользовательские
Команда	Описание
/start	Приветствие и инструкция

Форматы ввода карты:

    2200152375530667

    2200 1523 7553 0667

Проверки: формат → Луна → BIN-лукап → ответ с 6 параметрами.
Админские (только ADMIN_IDS)
Команда	Описание
/stat	Пользователи, запросы всего/сегодня/вчера
/top	Последние 10 карт (прошедшие Луна)
/cards @username	Последние 5 карт пользователя
/cards 123456789	То же по числовому ID
/users	10 последних зарегистрированных
/help	Список команд
🔐 Безопасность
Что защищено
Угроза	Защита
SQL-инъекции	Параметризованные запросы (?)
Перебор BIN	X-API-Key (401 без ключа)
Timing-атака на ключ	secrets.compare_digest
DoS / перебор	Rate limit 60/min (120/min для /health)
Случайная запись в БД	mode=ro (read-only SQLite)
Утечка внутренностей при 500	Глобальный обработчик + логи
XSS / clickjacking / sniffing	X-Content-Type-Options, X-Frame-Options, Referrer-Policy, Permissions-Policy
Раскрытие версии сервера	server_header=False
Публичная документация в prod	DOCS_ON=false
Секреты в git	.env в .gitignore
Ротация ключа

    Сгенерируйте новый: python -c "import secrets; print(secrets.token_urlsafe(32))"

    Обновите API_KEY в .env

    Перезапустите API, затем бота

Продакшен

    Установите DOCS_ON=false

    Разворачивайте за reverse proxy (Nginx/Caddy) с HTTPS

    Включите HSTS в api_server.py (раскомментируйте строку)

    Ограничьте API_HOST=127.0.0.1, если API не доступен снаружи

    Настройте отдельный rate limit на уровне Nginx

📁 Структура проекта
text

bin2card_bot/
├── api_server.py         # FastAPI + auth + rate limit + security
├── bot.py                # Telegram-бот
├── import_bins.py        # Импорт CSV → SQLite
├── requirements.txt
├── .env                  # Секреты (не в git!)
├── .env.example          # Шаблон
├── .gitignore
├── CHANGELOG.md
├── SECURITY.md
├── LICENSE
├── README.md
├── bins.csv              # Исходные данные (не в git)
├── bin_database.db       # БД BIN (генерируется)
└── bot_database.db       # БД бота (генерируется)

🗄️ Структура БД
bin_database.db → bins
Поле	Тип	Описание
bin	TEXT (PK)	BIN, 4–8 цифр
brand	TEXT	Платёжная система
type	TEXT	DEBIT / CREDIT
category	TEXT	STANDARD / GOLD / PLATINUM…
issuer	TEXT	Банк-эмитент
issuer_phone	TEXT	Телефон банка
issuer_url	TEXT	Сайт банка
alpha_2	TEXT	ISO alpha-2
alpha_3	TEXT	ISO alpha-3
country	TEXT	Название страны
source	TEXT	Источник
seen	TEXT	Дата обновления
bot_database.db → users, card_requests

См. bot.py (функция init_db).
🛠️ Разработка
Обновление базы BIN
bash

python import_bins.py

INSERT OR REPLACE — безопасно перезапускать. После обновления — перезапустите API.
Обновление зависимостей
bash

pip install --upgrade -r requirements.txt

🐛 Известные ограничения

    База покрывает ~458 000 BIN, редкие/новые могут не найтись

    Rate limit in-memory (для нескольких uvicorn --workers нужен Redis backend)

    Проверка Луна не гарантирует существование карты — только формат

    Статистика /stat считается по UTC

🤝 Вклад

PR приветствуются. Для крупных изменений сначала откройте issue.
📄 Лицензия

MIT License. См. LICENSE.