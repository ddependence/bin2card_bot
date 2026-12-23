import asyncio
import os
import re
from datetime import datetime, timedelta

import aiohttp
import aiosqlite
from aiogram import Bot, Dispatcher
from aiogram.filters import Command, CommandStart, CommandObject
from aiogram.types import Message
from dotenv import load_dotenv

# ==================== КОНФИГ ====================
load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()]
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
API_KEY = os.getenv("API_KEY", "")
API_TIMEOUT = int(os.getenv("API_TIMEOUT", "5"))

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN не задан в .env")
if not API_KEY:
    raise RuntimeError("API_KEY не задан в .env")
if not ADMIN_IDS:
    raise RuntimeError("ADMIN_IDS не заданы в .env")

API_HEADERS = {"X-API-Key": API_KEY}

# ==================== БОТ ====================
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

CARD_PATTERN = re.compile(r"^(\d{16}|\d{4}\s\d{4}\s\d{4}\s\d{4})$")
DB_PATH = "bot_database.db"


# ==================== API CLIENT ====================
async def api_lookup_bin(bin_number: str) -> tuple[str, dict | None]:
    """
    Возвращает (status, data):
      - ("ok", {...})       — 200
      - ("not_found", None) — 404
      - ("auth_error", None) — 401
      - ("rate_limit", None) — 429
      - ("error", None)      — прочее
    """
    url = f"{API_URL}/bin/{bin_number}"
    timeout = aiohttp.ClientTimeout(total=API_TIMEOUT)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url, headers=API_HEADERS) as resp:
                if resp.status == 200:
                    return ("ok", await resp.json())
                if resp.status == 404:
                    return ("not_found", None)
                if resp.status == 401:
                    print("❌ API: неверный API_KEY")
                    return ("auth_error", None)
                if resp.status == 429:
                    print("❌ API: превышен лимит запросов")
                    return ("rate_limit", None)
                print(f"API {resp.status}: {await resp.text()}")
                return ("error", None)
    except asyncio.TimeoutError:
        print(f"API timeout: {url}")
        return ("error", None)
    except aiohttp.ClientError as e:
        print(f"API client error: {e}")
        return ("error", None)
    except Exception as e:
        print(f"API unexpected error: {e}")
        return ("error", None)


async def api_health() -> bool:
    try:
        async with aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=3)
        ) as session:
            async with session.get(f"{API_URL}/health") as resp:
                return resp.status == 200
    except Exception:
        return False


# ==================== БАЗА БОТА ====================
async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id       INTEGER PRIMARY KEY,
                username      TEXT,
                first_name    TEXT,
                registered_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS card_requests (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id      INTEGER,
                card_number  TEXT,
                passed_luhn  INTEGER,
                timestamp    DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()


async def add_user(user_id: int, username: str | None, first_name: str | None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id, username, first_name) VALUES (?, ?, ?)",
            (user_id, username, first_name),
        )
        await db.commit()


async def add_card_request(user_id: int, card_number: str, passed_luhn: bool):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO card_requests (user_id, card_number, passed_luhn) VALUES (?, ?, ?)",
            (user_id, card_number, int(passed_luhn)),
        )
        await db.commit()


async def get_stats() -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM users") as cur:
            users_count = (await cur.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM card_requests") as cur:
            total_requests = (await cur.fetchone())[0]

        today = datetime.utcnow().date().isoformat()
        yesterday = (datetime.utcnow().date() - timedelta(days=1)).isoformat()

        async with db.execute(
            "SELECT COUNT(*) FROM card_requests WHERE date(timestamp) = ?", (today,)
        ) as cur:
            today_requests = (await cur.fetchone())[0]
        async with db.execute(
            "SELECT COUNT(*) FROM card_requests WHERE date(timestamp) = ?", (yesterday,)
        ) as cur:
            yesterday_requests = (await cur.fetchone())[0]

    return {
        "users": users_count,
        "total": total_requests,
        "today": today_requests,
        "yesterday": yesterday_requests,
    }


async def get_top_cards(limit: int = 10):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT cr.card_number, u.username
            FROM card_requests cr
            LEFT JOIN users u ON u.user_id = cr.user_id
            WHERE cr.passed_luhn = 1
            ORDER BY cr.timestamp DESC
            LIMIT ?
            """,
            (limit,),
        ) as cur:
            return await cur.fetchall()


async def get_user_cards(user_id: int, limit: int = 5):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT card_number FROM card_requests
            WHERE user_id = ? AND passed_luhn = 1
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (user_id, limit),
        ) as cur:
            return [row[0] for row in await cur.fetchall()]


async def get_last_users(limit: int = 10):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT user_id, username, first_name, registered_at
            FROM users ORDER BY registered_at DESC LIMIT ?
            """,
            (limit,),
        ) as cur:
            return await cur.fetchall()


# ==================== ВСПОМОГАТЕЛЬНЫЕ ====================
def luhn_check(card_number: str) -> bool:
    digits = [int(c) for c in card_number if c.isdigit()]
    if len(digits) != 16:
        return False
    checksum = 0
    parity = len(digits) % 2
    for i, d in enumerate(digits):
        if i % 2 == parity:
            d *= 2
            if d > 9:
                d -= 9
        checksum += d
    return checksum % 10 == 0


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


# ==================== ПОЛЬЗОВАТЕЛЬСКИЕ КОМАНДЫ ====================
@dp.message(CommandStart())
async def cmd_start(message: Message):
    await add_user(
        message.from_user.id,
        message.from_user.username,
        message.from_user.first_name,
    )
    await message.answer(
        "👋 Привет! Я бот для проверки банковских карт.\n\n"
        "Введите номер карты (16 цифр).\n"
        "Без пробелов: `2200152375530667`\n"
        "С пробелами: `2200 1523 7553 0667`",
        parse_mode="Markdown",
    )


# ==================== АДМИНСКИЕ КОМАНДЫ ====================
@dp.message(Command("stat"))
async def cmd_stat(message: Message):
    if not is_admin(message.from_user.id):
        return
    stats = await get_stats()
    await message.answer(
        "📊 **Статистика бота**\n\n"
        f"👥 Пользователей: {stats['users']}\n"
        f"📨 Запросов всего: {stats['total']}\n"
        f"📅 Сегодня: {stats['today']}\n"
        f"📅 Вчера: {stats['yesterday']}",
        parse_mode="Markdown",
    )


@dp.message(Command("top"))
async def cmd_top(message: Message):
    if not is_admin(message.from_user.id):
        return
    rows = await get_top_cards(10)
    if not rows:
        await message.answer("📭 Пока нет карт, прошедших проверку Луна.")
        return
    lines = ["🔝 **Последние 10 карт (прошедшие Луна):**\n"]
    for i, (card, username) in enumerate(rows, 1):
        user_part = f" (@{username})" if username else ""
        lines.append(f"{i}. `{card}`{user_part}")
    await message.answer("\n".join(lines), parse_mode="Markdown")


@dp.message(Command("cards"))
async def cmd_cards(message: Message, command: CommandObject):
    if not is_admin(message.from_user.id):
        return
    args = command.args
    if not args:
        await message.answer(
            "ℹ️ Использование: `/cards @username` или `/cards 123456789`",
            parse_mode="Markdown",
        )
        return

    target = args.strip()

    if target.startswith("@"):
        username = target[1:]
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT user_id FROM users WHERE username = ?", (username,)
            ) as cur:
                row = await cur.fetchone()
        if not row:
            await message.answer(f"❌ Пользователь @{username} не найден.")
            return
        user_id = row[0]
    else:
        try:
            user_id = int(target)
        except ValueError:
            await message.answer("❌ Укажите @username или числовой ID.")
            return

    cards = await get_user_cards(user_id, 5)
    if not cards:
        await message.answer("📭 У этого пользователя нет карт, прошедших Луна.")
        return
    lines = [f"💳 **Последние 5 карт пользователя** `{target}`:\n"]
    for card in cards:
        lines.append(f"• `{card}`")
    await message.answer("\n".join(lines), parse_mode="Markdown")


@dp.message(Command("users"))
async def cmd_users(message: Message):
    if not is_admin(message.from_user.id):
        return
    rows = await get_last_users(10)
    if not rows:
        await message.answer("📭 Пользователей пока нет.")
        return
    lines = ["👥 **Последние 10 зарегистрированных пользователей:**\n"]
    for user_id, username, first_name, reg_at in rows:
        name = first_name or "—"
        uname = f"@{username}" if username else "без username"
        lines.append(f"• `{user_id}` — {name} ({uname}) — {str(reg_at)[:10]}")
    await message.answer("\n".join(lines), parse_mode="Markdown")


@dp.message(Command("help"))
async def cmd_help(message: Message):
    if not is_admin(message.from_user.id):
        return
    await message.answer(
        "🛠 **Команды администратора**\n\n"
        "/stat — общая статистика\n"
        "/top — последние 10 карт (прошедшие Луна)\n"
        "/cards @username — последние 5 карт пользователя\n"
        "/cards 123456789 — то же по ID\n"
        "/users — последние 10 зарегистрированных\n"
        "/help — это сообщение",
        parse_mode="Markdown",
    )


# ==================== ОБРАБОТЧИК КАРТ ====================
@dp.message()
async def handle_card_number(message: Message):
    if not message.text:
        await message.answer("❌ Отправьте номер карты текстом.")
        return

    text = message.text.strip()

    if not CARD_PATTERN.match(text):
        await message.answer(
            "❌ Неверный формат номера карты.\n"
            "Введите 16 цифр подряд или 4 блока по 4 цифры через пробел."
        )
        return

    clean_card = text.replace(" ", "")
    luhn_ok = luhn_check(clean_card)
    await add_card_request(message.from_user.id, clean_card, luhn_ok)

    if not luhn_ok:
        await message.answer(
            "❌ Такой карты не существует (проверка Луна не пройдена).\n"
            "Проверьте номер и попробуйте снова."
        )
        return

    status, data = await api_lookup_bin(clean_card[:8])

    if status == "auth_error":
        await message.answer("⚠️ Ошибка авторизации API. Обратитесь к администратору.")
        return
    if status == "rate_limit":
        await message.answer("⚠️ Слишком много запросов. Попробуйте через минуту.")
        return
    if status == "error":
        await message.answer("⚠️ API временно недоступен. Попробуйте позже.")
        return
    if status == "not_found" or data is None:
        await message.answer(
            "⚠️ Не удалось определить информацию по BIN.\n"
            "Возможно, карта редкая или отсутствует в базе."
        )
        return

    card_type = (data.get("type") or "Неизвестно").capitalize()
    category = (data.get("category") or "Неизвестно").capitalize()

    lines = [
        "✅ Карта прошла все проверки!\n",
        f"🔹 **BIN:** `{data.get('bin') or clean_card[:6]}`",
        f"🔹 **Платежная система:** {data.get('brand') or 'Неизвестно'}",
        f"🔹 **Банк:** {data.get('issuer') or 'Неизвестно'}",
        f"🔹 **Тип карты:** {card_type}",
        f"🔹 **Категория карты:** {category}",
        f"🔹 **Страна:** {data.get('country') or 'Неизвестно'}",
    ]
    await message.answer("\n".join(lines), parse_mode="Markdown")


# ==================== ЗАПУСК ====================
async def main():
    print(f"🔧 API_URL: {API_URL}")
    print(f"🔑 API_KEY: {'*' * (len(API_KEY) - 4) + API_KEY[-4:] if len(API_KEY) > 4 else '***'}")
    print(f"👮 ADMIN_IDS: {ADMIN_IDS}")

    if not await api_health():
        print(f"⚠️  API по адресу {API_URL} недоступен. Запустите api_server.py")
    else:
        print(f"✅ API доступен: {API_URL}")
        status, _ = await api_lookup_bin("000000")
        if status == "auth_error":
            print("❌ API_KEY неверный — API вернул 401")
        elif status in ("ok", "not_found"):
            print("✅ API_KEY принят API")
        else:
            print(f"ℹ️  Проверка ключа вернула статус: {status}")

    await init_db()
    print("✅ База бота инициализирована: bot_database.db")
    print("🚀 Бот запущен. Нажмите Ctrl+C для остановки.\n")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())