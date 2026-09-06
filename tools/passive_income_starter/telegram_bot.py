from __future__ import annotations

import os
from typing import List, Optional

try:
    from telegram import Update
    from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters
except Exception:  # pragma: no cover - optional dependency
    Update = None
    Application = None
    CommandHandler = None
    ContextTypes = None
    MessageHandler = None
    filters = None

from .offers import generate_commercial_proposal, generate_lead_capture_message, offer_variants


async def _start(update: Optional[object], context: Optional[object]) -> None:
    if update is None or context is None:
        return
    await update.message.reply_text(
        "Здравствуйте! Отправьте кратко задачу или пожелание — я сформирую 3 варианта предложения и подготовлю заявку."
    )


async def _handle_text(update: Optional[object], context: Optional[object]) -> None:
    if update is None or context is None:
        return
    task = (update.message.text or "").strip()
    if not task:
        await update.message.reply_text("Напишите кратко задачу, чтобы сформировать оффер.")
        return

    variants = offer_variants(task)
    for index, variant in enumerate(variants[:3], 1):
        await update.message.reply_text(f"Вариант {index}\n\n{variant}")

    await update.message.reply_text(
        generate_lead_capture_message(task, contact_hint="Telegram / email / WhatsApp / ссылка на проект")
    )


async def _handle_kp(update: Optional[object], context: Optional[object]) -> None:
    if update is None or context is None:
        return
    text = (update.message.text or "").strip()
    args = text.split()
    if len(args) < 3:
        await update.message.reply_text("Использование: `/kp <категория> <пакет>`\nПример: `/kp bot_dev Standard`")
        return

    category, package = args[1], args[2]
    kp = generate_commercial_proposal(category, package, update.message.from_user.first_name)
    await update.message.reply_text(kp, parse_mode="Markdown")


def build_app(token: str | None = None):
    token = token or os.getenv("PASSIVE_INCOME_BOT_TOKEN")
    if not token:
        raise RuntimeError("Set PASSIVE_INCOME_BOT_TOKEN or pass token=...")
    if Application is None:
        raise RuntimeError("python-telegram-bot is required to run this bot.")

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", _start))
    app.add_handler(CommandHandler("kp", _handle_kp))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, _handle_text))
    return app


if __name__ == "__main__":
    app = build_app()
    print("Passive-income bot started. Use /start to begin.")
    app.run_polling()
