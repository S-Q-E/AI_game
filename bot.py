import os
import re
import asyncio
from contextlib import asynccontextmanager
from typing import Optional, Dict, Any

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, BotCommand, BotCommandScopeAllPrivateChats
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from aiogram.utils.chat_action import ChatActionSender
import httpx
import redis.asyncio as redis

# =========================
# Config (env)
# =========================

BOT_TOKEN = os.getenv("BOT_TOKEN")  # required
BACKEND_BASE_URL = os.getenv("BACKEND_BASE_URL", "http://localhost:8000")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")  # required for AI NPC
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "30"))
REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")  # Windows Docker host -> localhost

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN not set")

# =========================
# HTTP
# =========================

@asynccontextmanager
async def get_http():
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        yield client

# =========================
# Redis
# =========================

rds: redis.Redis = redis.from_url(REDIS_URL, decode_responses=True)
PLAYER_KEY = "aethel:player:{chat_id}"
LANG_KEY = "aethel:lang:{chat_id}"

async def get_player_id(chat_id: int) -> Optional[int]:
    v = await rds.get(PLAYER_KEY.format(chat_id=chat_id))
    return int(v) if v is not None else None

async def set_player_id(chat_id: int, player_id: int):
    await rds.set(PLAYER_KEY.format(chat_id=chat_id), int(player_id))

async def get_lang(chat_id: int) -> str:
    v = await rds.get(LANG_KEY.format(chat_id=chat_id))
    return v or "ru"

async def set_lang(chat_id: int, lang: str):
    await rds.set(LANG_KEY.format(chat_id=chat_id), lang)

# =========================
# Backend helpers
# =========================

async def backend_create_player(name: str) -> int:
    payload = {"name": name}
    async with get_http() as http:
        r = await http.post(f"{BACKEND_BASE_URL}/api/player", json=payload)
        r.raise_for_status()
        data = r.json()
        return int(data["id"])

async def backend_get_player(player_id: int) -> Optional[Dict[str, Any]]:
    async with get_http() as http:
        r = await http.get(f"{BACKEND_BASE_URL}/api/player/{player_id}")
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.json()

async def backend_command(player_id: int, command: str, lang: str) -> Dict[str, Any]:
    payload = {"player_id": player_id, "command": command, "lang": lang}
    async with get_http() as http:
        r = await http.post(f"{BACKEND_BASE_URL}/api/command", json=payload)
        r.raise_for_status()
        return r.json()

async def backend_ai_response(request_id: str, player_id: Optional[int], npc_name: Optional[str], ai_text: str) -> Dict[str, Any]:
    payload = {"request_id": request_id, "ai_text": ai_text, "player_id": player_id, "npc_name": npc_name}
    async with get_http() as http:
        r = await http.post(f"{BACKEND_BASE_URL}/api/ai_response", json=payload)
        r.raise_for_status()
        return r.json()

# =========================
# OpenAI
# =========================

async def call_openai(prompt: str, lang: str) -> str:
    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY not set, but AI requested.")
    headers = {"Authorization": f"Bearer {OPENAI_API_KEY}", "Content-Type": "application/json"}
    system_msg = (
        "Ты NPC в текстовой RPG 'Chronicles of Aethel'. Отвечай строго на русском, в образе, кратко и атмосферно. 1–2 предложения."
        if lang == "ru"
        else "You are an NPC in the text RPG 'Chronicles of Aethel'. Respond strictly in English, in-character, concise. 1–2 sentences."
    )
    body = {"model": OPENAI_MODEL, "messages": [{"role": "system", "content": system_msg},
                                                {"role": "user", "content": prompt}],
            "temperature": 0.7}
    async with get_http() as http:
        r = await http.post("https://api.openai.com/v1/chat/completions", headers=headers, json=body)
        r.raise_for_status()
        data = r.json()
        return (data.get("choices", [{}])[0].get("message", {}).get("content", "") or "").strip() or "..."

# =========================
# Bot + UI
# =========================

bot = Bot(BOT_TOKEN)
dp = Dispatcher()

def ru_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Осмотреться"), KeyboardButton(text="Инвентарь")],
            [KeyboardButton(text="Идти север"), KeyboardButton(text="Идти юг")],
            [KeyboardButton(text="Идти запад"), KeyboardButton(text="Идти восток")],
            [KeyboardButton(text="Поговорить с бардом"), KeyboardButton(text="Поговорить с таинственный незнакомец")],
            [KeyboardButton(text="Поговорить с ювелиром"), KeyboardButton(text="Поговорить с охотником")],
            [KeyboardButton(text="Поговорить с оракулом осколков"), KeyboardButton(text="Поговорить с архивариусом")],
            [KeyboardButton(text="Поговорить с Марой Локс"), KeyboardButton(text="Поговорить с брокером шепотов")],
            [KeyboardButton(text="Торговать слух"), KeyboardButton(text="Репутации")],
            [KeyboardButton(text="Слухи"), KeyboardButton(text="Сеанс: буря")],
            [KeyboardButton(text="Рекрутировать Нима"), KeyboardButton(text="Рекрутировать Кайла")],
            [KeyboardButton(text="Обчистить барда"), KeyboardButton(text="Разведать север")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Напишите команду...",
    )

async def setup_bot_menu():
    # Полностью русское меню команд
    ru_commands = [
        BotCommand(command="start", description="Запуск и приветствие"),
        BotCommand(command="help", description="Справка по командам"),
        BotCommand(command="lang", description="Сменить язык (ru/en)"),
        BotCommand(command="player", description="Состояние игрока"),
        BotCommand(command="menu", description="Показать клавиатуру"),
        BotCommand(command="menu_hide", description="Скрыть клавиатуру"),
    ]
    await bot.set_my_commands(ru_commands, scope=BotCommandScopeAllPrivateChats(), language_code="ru")
    # Дублируем для en
    en_commands = [
        BotCommand(command="start", description="Start and welcome"),
        BotCommand(command="help", description="Help"),
        BotCommand(command="lang", description="Change language (ru/en)"),
        BotCommand(command="player", description="Player status"),
        BotCommand(command="menu", description="Show keyboard"),
        BotCommand(command="menu_hide", description="Hide keyboard"),
    ]
    await bot.set_my_commands(en_commands, scope=BotCommandScopeAllPrivateChats(), language_code="en")

# =========================
# RU normalization
# =========================

RU_DIR = {
    "север": "north", "юг": "south", "восток": "east", "запад": "west",
    "с": "north", "ю": "south", "в": "east", "з": "west",
}

RU_NPC = {
    "бард": "bard",
    "таинственный незнакомец": "mysterious_stranger",
    "загадочный незнакомец": "mysterious_stranger",
    "незнакомец": "mysterious_stranger",
    "ювелир": "jeweler", "ювелиром": "jeweler",
    "охотник": "hunter", "охотником": "hunter",
    "оракул осколков": "oracle_of_shards", "оракул": "oracle_of_shards",
    "архивариус рош": "archivist_rosh", "архивариус": "archivist_rosh", "рош": "archivist_rosh",
    "мара локс": "mara_lox", "мару локс": "mara_lox", "марой локс": "mara_lox",
    "брокер шепотов": "whisper_broker", "брокером шепотов": "whisper_broker",
}

RU_ENEMY = {"бандит": "bandit", "бандита": "bandit"}


def normalize_ru_command(text: str) -> str:
    t = text.strip().lower()

    # Базовые кнопки
    if t == "осмотреться": return "look"
    if t == "инвентарь": return "inventory"

    if t.startswith("идти "):
        rest = t.split(" ", 1)[1]
        if rest in RU_DIR:
            return f"go {RU_DIR[rest]}"

    # Разговоры
    if t.startswith("поговорить с "):
        name_ru = t.replace("поговорить с", "", 1).strip()
        name_en = RU_NPC.get(name_ru, name_ru)
        return f"talk to {name_en}"

    # Бой
    if t.startswith("атаковать "):
        name_ru = t.replace("атаковать", "", 1).strip()
        name_en = RU_ENEMY.get(name_ru, name_ru)
        return f"attack {name_en}"

    # Слухи / репутации / сессия
    if t == "репутации": return "reputation"
    if t == "слухи": return "rumors"
    if t in {"сеанс: буря", "сеанс буря", "начать сеанс"}: return "session start"

    # Торговать слух [опц. тема]
    m = re.match(r"^(торговать|обменять)\s+слух[:\s]*(.*)$", t)
    if m:
        topic = (m.group(2) or "").strip()
        if topic:
            return f"trade rumor {topic}"
        return "trade rumor"

    # Компаньоны
    m = re.match(r"^рекрутировать\s+(ним|кайл|nym|kyle)$", t)
    if m:
        who = m.group(1)
        name = "nym" if who in {"ним", "nym"} else "kyle"
        return f"recruit {name}"

    m = re.match(r"^(обчистить|обокрасть|карман)\s+(.+)$", t)
    if m:
        npc_ru = m.group(2).strip()
        npc_en = RU_NPC.get(npc_ru, npc_ru)
        return f"pickpocket {npc_en}"

    m = re.match(r"^разведать\s+([а-яёa-z]+)$", t)
    if m:
        dir_ru = m.group(1)
        dir_en = RU_DIR.get(dir_ru, dir_ru)
        return f"scout {dir_en}"

    # Свободная форма
    if t in {"осмотреть", "оглянуться", "оглядеться", "смотреть"}:
        return "look"
    if t in {"вещи", "i"}:
        return "inventory"

    m = re.match(r"^(идти|go)\s+(?:на\s+)?([а-яёa-z]+)$", t)
    if m:
        dir_word = m.group(2)
        dir_en = RU_DIR.get(dir_word, dir_word)
        return f"go {dir_en}"

    if t in RU_DIR:
        return f"go {RU_DIR[t]}"

    m = re.match(r"^(?:поговорить|говорить)\s+(?:с\s+)?(.+)$", t)
    if m:
        name_ru = m.group(1).strip()
        name_en = RU_NPC.get(name_ru, name_ru)
        return f"talk to {name_en}"

    m = re.match(r"^(?:атаковать|ударить|бить)\s+(.+)$", t)
    if m:
        name_ru = m.group(1).strip()
        name_en = RU_ENEMY.get(name_ru, name_ru)
        return f"attack {name_en}"

    return text

# =========================
# Formatting
# =========================

def localize_basic_text_en_to_ru(text: str) -> str:
    # Мини‑локализация популярных строк
    # Reputation: ...
    text = re.sub(r"^Reputation:\s*", "Репутации: ", text)

    # You have X rumor(s).
    m = re.match(r"^You have\s+(\d+)\s+rumor\(s\)\.", text)
    if m:
        n = int(m.group(1))
        suffix = "слух" if n == 1 else ("слуха" if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else "слухов")
        text = f"У вас {n} {suffix}."

    # You carry: ...
    text = re.sub(r"^You carry:\s*", "Вы несёте: ", text)

    return text

def format_basic_reply(resp: Dict[str, Any], lang: str) -> str:
    parts = []
    if resp.get("result"):
        base = resp["result"]
        if lang == "ru":
            base = localize_basic_text_en_to_ru(base)
        parts.append(base)
    p = resp.get("player")
    if p:
        loc_name = p.get("current_location_name") or p.get("current_location")
        if lang == "ru":
            parts.append(f"\nЗдоровье: {p.get('health')} | Локация: {loc_name} | Слухи: {p.get('rumors')}")
        else:
            parts.append(f"\nHP: {p.get('health')} | Location: {loc_name} | Rumors: {p.get('rumors')}")
    return "\n".join(parts).strip()

# =========================
# Handlers
# =========================

@dp.message(CommandStart())
async def on_start(message: Message):
    await setup_bot_menu()
    chat_id = message.chat.id
    # язык по умолчанию — русский
    lang = await get_lang(chat_id)
    if not lang:
        lang = "ru"
        await set_lang(chat_id, lang)

    async with ChatActionSender(bot=bot, chat_id=chat_id, action="typing"):
        # ensure player
        pid = await ensure_player_id(message)
        if lang == "ru":
            await message.answer(
                "Добро пожаловать в Chronicles of Aethel!\n"
                "Команды: осмотреться, инвентарь, идти север/юг/восток/запад, "
                "поговорить с бардом/ювелиром/охотником/оракулом/архивариусом/Марой Локс/брокером шепотов, "
                "атаковать бандита, торговать слух [тема], слухи, репутации, сеанс: буря, "
                "рекрутировать Нима/Кайла, обчистить <npc>, разведать <направление>.",
                reply_markup=ru_keyboard()
            )
        else:
            await message.answer(
                "Welcome to Chronicles of Aethel! Try: look, inventory, go north/south/east/west, "
                "talk to bard/jeweler/hunter/oracle_of_shards/archivist_rosh/mara_lox/whisper_broker, "
                "attack bandit, trade rumor [topic], rumors, reputation, session start, "
                "recruit nym/kyle, pickpocket <npc>, scout <direction>.",
                reply_markup=ReplyKeyboardRemove()
            )
        # Отдельно покажем player_id
        await message.answer(f"{'Твой player_id' if lang=='ru' else 'Your player_id'}: {pid}")

@dp.message(Command("menu"))
async def on_menu(message: Message):
    lang = await get_lang(message.chat.id)
    if lang == "ru":
        await message.answer("Клавиатура включена.", reply_markup=ru_keyboard())
    else:
        await message.answer("Keyboard enabled.", reply_markup=ReplyKeyboardRemove())

@dp.message(Command("menu_hide"))
async def on_menu_hide(message: Message):
    lang = await get_lang(message.chat.id)
    if lang == "ru":
        await message.answer("Клавиатура скрыта.", reply_markup=ReplyKeyboardRemove())
    else:
        await message.answer("Keyboard hidden.", reply_markup=ReplyKeyboardRemove())

@dp.message(Command("help"))
async def on_help(message: Message):
    lang = await get_lang(message.chat.id)
    if lang == "ru":
        await message.answer(
            "Справка:\n"
            "- осмотреться — описание локации\n"
            "- инвентарь — показать инвентарь\n"
            "- идти <направление> — север/юг/восток/запад\n"
            "- поговорить с <персонаж> — бард, ювелир, охотник, оракул осколков, архивариус, Мара Локс, брокер шептов\n"
            "- атаковать <враг> — бандит\n"
            "- торговать слух [тема] — обменять 1 слух на наводку\n"
            "- слухи — баланс слухов\n"
            "- репутации — репутации фракций\n"
            "- сеанс: буря — шанс временных эффектов\n"
            "- рекрутировать Нима/Кайла — открыть pickpocket/scout\n"
            "- обчистить <npc> — карманная кража (нужен Ним)\n"
            "- разведать <направление> — разведка пути (нужен Кайл)\n"
            "- /player — состояние игрока\n"
            "- /lang ru|en — сменить язык\n"
            "- /menu — показать клавиатуру"
        )
    else:
        await message.answer(
            "Help:\n"
            "- look, inventory, go <dir>\n"
            "- talk to <npc>: bard, jeweler, hunter, oracle_of_shards, archivist_rosh, mara_lox, whisper_broker\n"
            "- attack <enemy>: bandit\n"
            "- trade rumor [topic], rumors, reputation\n"
            "- session start\n"
            "- recruit nym/kyle; pickpocket <npc> (needs Nym); scout <dir> (needs Kyle)\n"
            "- /player, /lang, /menu"
        )

@dp.message(Command("lang"))
async def on_lang(message: Message):
    args = (message.text or "").split()
    if len(args) >= 2 and args[1].lower() in {"ru", "en"}:
        lang = args[1].lower()
        await set_lang(message.chat.id, lang)
        if lang == "ru":
            await message.answer("Язык интерфейса: русский.", reply_markup=ru_keyboard())
        else:
            await message.answer("Language set to English.", reply_markup=ReplyKeyboardRemove())
    else:
        await message.answer("Использование: /lang ru|en\nUsage: /lang ru|en")

@dp.message(Command("player"))
async def on_player(message: Message):
    lang = await get_lang(message.chat.id)
    pid = await ensure_player_id(message)
    data = await backend_get_player(pid)
    if not data:
        await message.answer("Игрок не найден. Попробуйте /start." if lang == "ru" else "Player not found. Try /start.")
        return
    if lang == "ru":
        await message.answer(f"Игрок: {data['name']}\nЗдоровье: {data['health']}\nЛокация: {data['current_location']}\nСлухи: {data.get('rumors')}")
    else:
        await message.answer(f"Player: {data['name']}\nHP: {data['health']}\nLocation: {data['current_location']}\nRumors: {data.get('rumors')}")

async def ensure_player_id(message: Message) -> int:
    chat_id = message.chat.id
    pid = await get_player_id(chat_id)
    if pid:
        exists = await backend_get_player(pid)
        if exists:
            return pid
    # create
    u = message.from_user
    base_name = u.username or (u.first_name or "Traveler")
    safe_name = f"TG_{base_name}_{chat_id}"
    new_pid = await backend_create_player(safe_name[:50])
    await set_player_id(chat_id, new_pid)
    return new_pid

@dp.message(F.text)
async def on_text(message: Message):
    chat_id = message.chat.id
    lang = await get_lang(chat_id)
    text = (message.text or "").strip()
    if not text:
        return

    pid = await ensure_player_id(message)
    cmd = normalize_ru_command(text) if lang == "ru" else text

    try:
        async with ChatActionSender(bot=bot, chat_id=chat_id, action="typing"):
            resp = await backend_command(pid, cmd, lang)
    except Exception as e:
        await message.answer(f"Ошибка запроса к серверу: {e}" if lang == "ru" else f"Server error: {e}")
        return

    basic = format_basic_reply(resp, lang)
    if basic:
        await message.answer(basic)

    ai = resp.get("ai_request") or {}
    if ai.get("required"):
        prompt = ai.get("prompt", "")
        request_id = ai.get("request_id")
        npc_name = ai.get("npc_name")

        if not prompt or not request_id:
            await message.answer("AI-запрос некорректен (нет prompt/request_id)." if lang == "ru" else "Invalid AI request.")
            return

        await message.answer("NPC обдумывает ответ..." if lang == "ru" else "NPC is thinking...")

        try:
            async with ChatActionSender(bot=bot, chat_id=chat_id, action="typing"):
                ai_text = await call_openai(prompt, lang=lang)
        except Exception as e:
            await message.answer(f"AI ошибка: {e}" if lang == "ru" else f"AI error: {e}")
            return

        try:
            _ = await backend_ai_response(request_id, pid, npc_name, ai_text)
        except Exception as e:
            await message.answer(f"Не удалось сохранить AI-ответ: {e}" if lang == "ru" else f"Failed to persist AI reply: {e}")

        await message.answer(ai_text)

@dp.message()
async def on_other(message: Message):
    lang = await get_lang(message.chat.id)
    await message.answer(
        "Отправьте текстовую команду, например: осмотреться, идти север, поговорить с оракулом, торговать слух, атаковать бандита."
        if lang == "ru"
        else "Send a text command, e.g., look, go north, talk to oracle_of_shards, trade rumor, attack bandit."
    )

async def main():
    print("Aethel Telegram Bot (Redis, RU menu, new features) is running...")
    await setup_bot_menu()
    await dp.start_polling(bot, allowed_updates=["message"])

if __name__ == "__main__":
    import asyncio as _asyncio
    _asyncio.run(main())