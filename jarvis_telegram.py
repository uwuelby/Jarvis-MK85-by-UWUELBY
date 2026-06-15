import os
import json
import sys
import telebot
from pathlib import Path
from google import genai
from google.genai import types

# Папка йўлларини аниқлаш
def get_base_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent

BASE_DIR = get_base_dir()
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"

# api_keys.json ичидан Gemini калитини ўқиб олиш
def _get_api_key() -> str:
    with open(API_CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)["gemini_api_key"]

# Сиз тақдим этган маълумотлар
TELEGRAM_TOKEN = "8937201031:AAHHZl8MlIxqXjwb5T7qQoBaYgGoj2wyROs"
GEMINI_KEY = _get_api_key()

bot = telebot.TeleBot(TELEGRAM_TOKEN)
# Тўғри конфигурация ва v1beta версия билан уланиш
client = genai.Client(api_key=GEMINI_KEY, http_options={"api_version": "v1beta"})

# Жарвиснинг овозли модели (main.py даги каби)
LIVE_MODEL = "gemini-2.5-flash"

SYSTEM_PROMPT = (
    "You are JARVIS, Tony Stark's AI assistant. "
    "The user is talking to you via Telegram voice messages through headphones. "
    "Be concise, direct, and helpful. Always respond naturally as JARVIS."
)

print("[JARVIS-TG] 🤖 Жарвис Телеграм тизими ишга тушмоқда...")

# 🎧 Қулоқчиндан келувчи овозли хабарларни қайта ишлаш
@bot.message_handler(content_types=['voice'])
def handle_voice_command(message):
    try:
        print("[JARVIS-TG] 🎤 Қулоқчиндан овозли буйруқ келди, юклаб олиняпти...")
        
        file_info = bot.get_file(message.voice.file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        
        voice_file_path = "tg_user_voice.ogg"
        with open(voice_file_path, 'wb') as f:
            f.write(downloaded_file)
            
        with open(voice_file_path, "rb") as f:
            audio_bytes = f.read()

        print("[JARVIS-TG] 🧠 Овоз таҳлил қилиняпти ва Жарвис моделига юбориляпти...")
        
        response = client.models.generate_content(
            model=LIVE_MODEL,
            contents=[
                types.Part.from_bytes(data=audio_bytes, mime_type="audio/ogg"),
                SYSTEM_PROMPT
            ]
        )
        
        reply_text = response.text or "Буйруқ тушунарли, бошлиқ."
        print(f"[JARVIS-TG] 📝 Жарвис жавоби: {reply_text}")
        
        # Наушникда эшитилиши учун жавобни матн сифатида қайтарамиз
        bot.reply_to(message, reply_text)
        
        if os.path.exists(voice_file_path):
            os.remove(voice_file_path)
            
    except Exception as e:
        print(f"[JARVIS-TG] ❌ Хатолик юз берди: {e}")
        bot.reply_to(message, "Кечирасиз бошлиқ, алоқада хатолик бўлди.")

# 💬 Матнли хабарлар учун
@bot.message_handler(func=lambda message: True)
def handle_text_command(message):
    try:
        response = client.models.generate_content(
            model=LIVE_MODEL,
            contents=[f"{SYSTEM_PROMPT}\nUser: {message.text}"]
        )
        bot.reply_to(message, response.text)
    except Exception as e:
        bot.reply_to(message, f"Хатолик: {e}")

print("[JARVIS-TG] 🚀 Жарвис Телеграмда ОНЛАЙН! Қулоқчин орқали буйруқ беришингиз мумкин.")
bot.infinity_polling()