import os
import json
import logging
import asyncio
from pathlib import Path

from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from .bots_pack import AutoresponderBotHandler, LeadBotHandler, SalesBotHandler
from .offers import generate_commercial_proposal

load_dotenv()
logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID")

if BOT_TOKEN and BOT_TOKEN.lower() in {
    "your_telegram_bot_token_here",
    "paste_new_token_from_botfather_here",
}:
    BOT_TOKEN = None

bot = Bot(token=BOT_TOKEN) if BOT_TOKEN else None
dp = Dispatcher()


async def notify_admin(text: str) -> None:
    """Send a copy of an event or lead to the configured admin chat."""
    if bot is None or not ADMIN_CHAT_ID:
        return
    try:
        await bot.send_message(chat_id=ADMIN_CHAT_ID, text=f"🔔 [ADMIN ALERT]\n\n{text}", parse_mode="Markdown")
    except Exception as exc:
        logging.exception("Failed to notify admin: %s", exc)


def get_main_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛍 Каталог решений", callback_data="show_catalog")],
        [InlineKeyboardButton(text="📄 Запросить КП", callback_data="request_kp")],
        [InlineKeyboardButton(text="💬 Чат с AI-ассистентом", callback_data="ai_help")],
    ])


def _get_gemini_api_key() -> str:
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if key:
        return key.strip()
    config_path = Path("config/api_keys.json")
    if config_path.exists():
        data = json.loads(config_path.read_text(encoding="utf-8"))
        return str(data.get("gemini_api_key") or data.get("GOOGLE_API_KEY") or "").strip()
    return ""


async def ask_gemini(prompt: str) -> str:
    """Answer a Telegram question with Gemini without exposing the API key."""
    api_key = _get_gemini_api_key()
    if not api_key:
        return "Gemini пока не настроен. Добавьте GEMINI_API_KEY в .env или config/api_keys.json."

    def _request() -> str:
        from google import genai

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(model="gemini-2.0-flash", contents=prompt)
        return (response.text or "").strip() or "Gemini не вернул текстовый ответ."

    try:
        return await asyncio.to_thread(_request)
    except Exception:
        logging.exception("Gemini request failed")
        return "Не удалось получить ответ Gemini. Проверьте ключ и доступность API."


@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    welcome_text = (
        f"👋 **Привет, {message.from_user.first_name}!**\n\n"
        "Я — автоматизированный ассистент по разработке цифровых решений.\n"
        "Помогу выбрать пакет услуг, рассчитаю стоимость и сформирую коммерческое предложение за пару секунд!"
    )
    await message.answer(welcome_text, reply_markup=get_main_keyboard(), parse_mode="Markdown")


@dp.message(Command("catalog"))
async def process_catalog(message: types.Message):
    catalog_text = SalesBotHandler.get_catalog()
    await message.answer(catalog_text, parse_mode="Markdown")


@dp.callback_query(F.data == "show_catalog")
async def process_catalog_callback(callback: types.CallbackQuery):
    await callback.message.answer(SalesBotHandler.get_catalog(), parse_mode="Markdown")
    await callback.answer()


@dp.message(Command("kp"))
async def process_kp(message: types.Message):
    args = message.text.split()
    if len(args) < 3:
        await message.answer(
            "⚠️ **Использование:** `/kp <категория> <пакет>`\n\n*Пример:* `/kp bot_dev Standard`",
            parse_mode="Markdown",
        )
        return

    category, package = args[1], args[2]
    kp_text = generate_commercial_proposal(category, package, message.from_user.first_name)
    await message.answer(kp_text, parse_mode="Markdown")

    admin_alert = (
        f"👤 **User** @{message.from_user.username or message.from_user.first_name}\n"
        f"Категория: `{category}`\nПакет: `{package}`"
    )
    await notify_admin(admin_alert)


@dp.callback_query(F.data == "request_kp")
async def request_kp_callback(callback: types.CallbackQuery):
    await callback.message.answer(
        "📄 Укажите запрос в формате: `/kp <категория> <пакет>`\n\nПример: `/kp bot_dev Standard`",
        parse_mode="Markdown",
    )
    await callback.answer()


@dp.callback_query(F.data == "ai_help")
async def ai_help_callback(callback: types.CallbackQuery):
    await callback.message.answer(
        "🤖 Напишите вопрос командой `/ai ваш вопрос`.\n"
        "Например: `/ai как улучшить Telegram-бота?`",
        parse_mode="Markdown",
    )
    await callback.answer()


@dp.message(Command("ai"))
async def ai_command(message: types.Message):
    prompt = message.text.partition(" ")[2].strip()
    if not prompt:
        await message.answer("Использование: `/ai ваш вопрос`", parse_mode="Markdown")
        return
    await message.answer("🤖 Думаю...")
    answer = await ask_gemini(prompt)
    await message.answer(answer)


@dp.message()
async def handle_user_query(message: types.Message):
    faq_answer = AutoresponderBotHandler.answer_faq(message.text)
    await message.answer(faq_answer, parse_mode="Markdown")


async def main():
    if bot is None:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set. Export it before starting the bot.")
    print("🚀 Запуск Единого Агрегатора Продаж...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
