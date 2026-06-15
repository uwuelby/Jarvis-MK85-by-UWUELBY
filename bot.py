import json
import logging
import os
import time
from pathlib import Path
from telegram import Update
from telegram.ext import Updater, CommandHandler, MessageHandler, Filters, CallbackContext

LOG = Path("remote_commands.log")
API_FILE = Path("api_keys.json")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("jarvis_telegram")


def load_token():
    if API_FILE.exists():
        try:
            data = json.loads(API_FILE.read_text(encoding="utf-8"))
            return data.get("telegram") or data.get("TELEGRAM_TOKEN")
        except Exception:
            return os.environ.get("TELEGRAM_TOKEN")
    return os.environ.get("TELEGRAM_TOKEN")


def append_log(command, user, chat_id):
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"{time.time()}\t{user}\t{chat_id}\t{command}\n")


def start(update: Update, context: CallbackContext):
    update.message.reply_text("Jarvis remote control online. Use /cmd <command> to send a command.")


def cmd(update: Update, context: CallbackContext):
    text = " ".join(context.args).strip()
    user = update.effective_user.username or str(update.effective_user.id)
    chat_id = update.effective_chat.id
    if not text:
        update.message.reply_text("Usage: /cmd <your command>")
        return
    append_log(text, user, chat_id)
    # For safety we queue the command; integrate main.py to consume remote_commands.log
    update.message.reply_text(f"Команда поставлена в очередь: {text}")


def status(update: Update, context: CallbackContext):
    if not LOG.exists():
        update.message.reply_text("Очередь пуста.")
        return
    lines = LOG.read_text(encoding="utf-8").strip().splitlines()[-10:]
    update.message.reply_text("Последние команды:\n" + "\n".join(lines[-10:]))


def echo(update: Update, context: CallbackContext):
    update.message.reply_text("Используйте /cmd для управления Jarvis.")


def main():
    token = load_token()
    if not token:
        logger.error("Telegram token not found in api_keys.json or TELEGRAM_TOKEN environment variable.")
        return
    updater = Updater(token)
    dp = updater.dispatcher
    dp.add_handler(CommandHandler("start", start))
    dp.add_handler(CommandHandler("cmd", cmd))
    dp.add_handler(CommandHandler("status", status))
    dp.add_handler(MessageHandler(Filters.text & ~Filters.command, echo))
    updater.start_polling()
    logger.info("Jarvis Telegram bot started.")
    updater.idle()


if __name__ == "__main__":
    main()
