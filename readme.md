<div align="center">

<img src="assets/jarvis_logo.png" width="120" alt="Jarvis MK85"/>

# ⬡ J.A.R.V.I.S MK85
### Just A Rather Very Intelligent System

[![Version](https://img.shields.io/badge/version-MK85-00d4ff?style=for-the-badge)](https://github.com/uwuelby/jarvis-mk85)
[![License](https://img.shields.io/badge/license-Custom--NC-ff3355?style=for-the-badge)](LICENSE)
[![Author](https://img.shields.io/badge/author-UWUELBY-00fff5?style=for-the-badge)](https://t.me/uwuelby)
[![Python](https://img.shields.io/badge/python-3.11+-green?style=for-the-badge)](https://python.org)
[![Telegram](https://img.shields.io/badge/Telegram-@uwuelby-blue?style=for-the-badge&logo=telegram)](https://t.me/uwuelby)

**Создано UWUELBY © 2026**
*Все права защищены. Коммерческое использование запрещено.*

**Created with vibe coding.**

[🚀 Установка](#-установка) • [⚡ Возможности](#-возможности) • [📱 Телефон](#-управление-с-телефона) • [📜 Лицензия](#-лицензия) • [👤 Автор](#-автор)

</div>

---

## ⚠️ ВАЖНО

> **Этот проект создан UWUELBY.**
> Коммерческое использование **ЗАПРЕЩЕНО**.
> При форке обязательно указывать оригинального автора.
> По вопросам: Telegram **@uwuelby**

---

## 🤖 Что такое Jarvis MK85?

Jarvis MK85 — персональный AI-ассистент, вдохновлённый JARVIS из фильма Iron Man.
Работает в реальном времени, видит через камеру, слышит и говорит,
управляет компьютером, умным домом и целой сетью устройств.

**Создан:** UWUELBY  
**Год:** 2026  
**Версия:** MK85 V5.0  
**Telegram:** [@uwuelby](https://t.me/uwuelby)  
**Метод:** vibe coding

---

## ⚡ Возможности

### 🎙️ Голос и общение
- Голос в стиле Iron Man 3 (Fenrir/Charon)
- Понимает речь в реальном времени
- Прерывается когда ты говоришь
- Управление через телефон

### 👁️ Зрение
- Распознавание лиц (своих и чужих)
- Определение эмоций, возраста, пола
- Обнаружение объектов (YOLO)
- Анализ сцены через Gemini Vision
- Ночное зрение
- OCR — читает текст с камеры

### 🧠 Память
- SQLite база — помнит после перезагрузки
- Запоминает факты, задачи, разговоры
- При старте напоминает незавершённые задачи

### 🔴 Kali Linux / Безопасность
- Nmap, Hydra, SQLMap, Nikto, Gobuster
- OSINT — Sherlock, theHarvester, Holehe
- Google Dorking, Full Recon
- Управление файерволом, IDS

### 🛡️ Мониторинг сети 24/7
- Новое устройство в сети → оповещение
- DNS hijacking, ARP spoofing
- Подозрительные порты и соединения
- Блокировка угроз

### 📱 Телефон
- WebSocket сервер (порт 9000)
- Управление с браузера телефона
- Кнопки Kali operations
- Реальные графики CPU/RAM

### 🏠 Умный дом
- Philips Hue, Smart plugs
- Raspberry Pi через SSH
- IP-камеры, Smart lock
- Сцены: movie, sleep, work, alarm

### 🤖 Multi-AI
- Gemini + GPT-4 + Claude одновременно
- Лучший ответ из всех AI
- Сравнение мнений разных AI

### 💤 Dream Mode
- Обучение пока ты спишь
- Изучает интернет по заданным темам
- Утром: "Пока вас не было, я изучил..."

### 🌐 Distributed
- Несколько компьютеров / Raspberry Pi
- Jarvis прыгает между устройствами
- Выбирает наименее нагруженный узел

### 🎭 Личность
- Настроение (focused, alert, relaxed...)
- Определяет твою эмоцию по голосу
- Проактивные действия без запроса

---

## 🚀 Установка

```bash
# 1. Клонировать
git clone https://github.com/uwuelby/jarvis-mk85
cd jarvis-mk85

# 2. Установить зависимости
pip install -r requirements.txt

# 3. Настроить API ключ
cp config/api_keys.example.json config/api_keys.json
# Открой config/api_keys.json и вставь свой Gemini API ключ

# 4. Запустить
python main.py
```

### Получить Gemini API ключ:
[aistudio.google.com](https://aistudio.google.com) → Get API Key → Бесплатно

---

## ⚙️ Конфигурация

`config/api_keys.json`:
```json
{
  "gemini_api_key": "ВАШ_КЛЮЧ_ЗДЕСЬ",
  "telegram_token": "ОПЦИОНАЛЬНО",
  "jarvis_pin": "1337"
}
```

Пароль блокировки Jarvis по умолчанию: `1337`.

---

## 📦 Зависимости

```bash
# Основные (обязательно)
pip install google-genai sounddevice fastapi uvicorn numpy

# Зрение
pip install opencv-python face-recognition

# Эмоции голоса
pip install librosa

# Обучение
pip install scikit-learn

# Умный дом
pip install requests websockets

# Multi-AI (опционально)
pip install openai anthropic
```

---

## 📱 Управление с телефона

1. Запусти `python main.py`
2. Открой в браузере телефона: `http://[IP_КОМПЬЮТЕРА]:9000`
3. Подключись и управляй Jarvis с телефона

Holographic 3D интерфейс: `http://[IP]:9000/holographic`

---

## 📂 Структура проекта

```text
jarvis-mk85/
├── main.py                  ← Главный файл
├── ui.py                    ← Интерфейс
├── vision/                  ← Система зрения
├── memory/                  ← База памяти
├── actions/                 ← Модули действий
├── learning/                ← Самообучение
├── distributed/             ← Распределённая сеть
├── config/
│   ├── api_keys.example.json
│   └── api_keys.json        ← Твои ключи (не в git)
├── requirements.txt
├── LICENSE
└── README.md
```

---

## 📜 Лицензия

**JARVIS MK85 Custom Non-Commercial License © 2026 UWUELBY**

| | Community |
|---|---|
| Личное использование | ✅ |
| Обучение | ✅ |
| Модификация | ✅ (с указанием автора) |
| Коммерческое использование | ❌ |
| Продажа | ❌ |
| Переименование | ❌ |

По вопросам коммерческой лицензии: **@uwuelby** (Telegram)

---

## 👤 Автор

<div align="center">

**UWUELBY**

[![Telegram](https://img.shields.io/badge/Telegram-@uwuelby-2CA5E0?style=for-the-badge&logo=telegram)](https://t.me/uwuelby)

*Создано с ❤️ в 2026*

</div>

---

<div align="center">
<sub>⬡ J.A.R.V.I.S MK85 © 2026 UWUELBY — All Rights Reserved</sub>
</div>
# Jarvis-MK37 — Extended modules

Добавлены легковесные модули анализа настроения и адаптивных рекомендаций.

Что сделано:
- `memory/audio_sentiment.py` — простой анализ настроения текста (эвристики).
- `adaptive/recommender.py` — базовый рекомендатор по правилам (пример: повторные `nmap`).
- Интеграция в `main.py`: анализ настроения при получении текста и фоновый цикл адаптации.

Тесты:
- Запустить тесты (если установлен `pytest`):

```bash
python -m pytest -q
```

Зависимости:
- Проект использует ряд внешних библиотек (см. `requirements.txt`).
- Для продвинутого анализа аудио можно установить `librosa`, `pyannote.audio` и др.

Если хотите, подключу более точный анализ речи и автоматически обновлю `requirements.txt`.

Планируемые расширения (каркасы добавлены):

- Голосовой анализ настроения (`memory/voice_sentiment.py`) — prosody, VAD, librosa.
- Самообучение онлайн (`learning/online_learning.py`) и offline "мечты" (`learning/dreaming.py`).
- Распределённый оркестратор (`distributed/orchestrator.py`) для запуска задач на нескольких хостах.
- Мост для общения с другими ИИ (`integrations/ai_bridge.py`).
- Каркас голографического 3D UI (`ui/holographic_ui.py`) — интеграция с внешним рендерером.

Эти модули — заготовки с документацией и точками входа; для продвинутой работы потребуются внешние зависимости
и интеграция с движками/ML-фреймворками.

Если хотите быстро установить опциональные heavy-зависимости (librosa, torch, grpcio, open3d и т.д.),
запустите локально скрипт:

```bash
python tools/install_extras.py --python /path/to/your/python
```

Если вы используете виртуальное окружение в проекте (`.venv`), укажите его Python:

```bash
python tools/install_extras.py --python .venv/Scripts/python.exe
```

Скрипт попытается установить набор пакетов и выведет результат. После успешной установки я могу
включить полноценную интеграцию для голосового анализа, распределённого исполнения и 3D UI по вашему запросу.
# 🤖 MARK XXXVII (37)
### The Ultimate Cross-Platform Personal AI Assistant — By FatihMakes

> 📺 **[Watch the full setup video on YouTube](https://youtu.be/3dqgUsonmn8?si=eh_McOF5V8bduTo1)**

A real-time voice AI that can hear, see, understand, and control your computer — on any OS. Supporting Windows, macOS, and Linux. Local execution. Zero subscriptions. Engineered for total autonomy.

---

## ✨ Overview

MARK XXXVII is the most versatile evolution of the Jarvis project. It transforms your operating system into a living, breathing intelligent entity. Through natural voice commands, Mark 37 analyzes your screen, manages your files, and executes complex workflows across different environments.

It's not just an assistant — it's an extension of your digital life.

---

## 🚀 Capabilities

### Core Features
| Feature | Description |
|---|---|
| 🎙️ Real-time Voice | Ultra-low latency conversation in any language |
| 🖥️ System Control | Launch apps, manage files, execute terminal commands |
| 🧩 Autonomous Tasks | High-level planning for complex, multi-step goals |
| 👁️ Visual Awareness | Real-time screen processing and webcam vision |
| 🧠 Persistent Memory | Deeply remembers your projects, preferences, and personal context |
| 🔒 Privacy First | Physical mute button (F4 / UI) and fully local control |
| ⌨️ Keyboard & Voice | Switch seamlessly between typing and speaking |

---

## 🆕 What's New in XXXVII

- 🐧🍎 **Cross-Platform Support** *(Experimental)* — Now runs on Windows, macOS, and Linux. Core features work across all platforms; some OS-specific tasks may vary during the testing phase.
- 💤 **Graceful Shutdown** — Tell Jarvis to "Shut down" or "Close" and it exits the session properly.
- 🧠 **Strengthened Memory** — Improved long-term retention and context recall; better understanding of relationships and history.
- 🔧 **Action Core Optimizations** — Major bugs in action scripts fixed for smoother system execution.
- ⚡ **Optimized Performance** — Faster response times and refined tool-calling logic.

---

## ⚡ Quick Start

```bash
git clone https://github.com/FatihMakes/Jarvis-MK37.git
cd Jarvis-MK37
pip install -r requirements.txt
playwright install
python main.py
```

> ⚠️ **Installation Note:** Due to the new cross-platform integration, OS-specific libraries are not all bundled in `requirements.txt` to keep the install lightweight. If you encounter a `ModuleNotFoundError`, simply run `pip install <module_name>` for your specific system.

---

## 📋 Requirements

| Requirement | Details |
|---|---|
| **OS** | Windows 10/11, macOS, or Linux |
| **Python** | 3.11 or 3.12 |
| **Microphone** | Required for voice commands |
| **API Key** | Free Gemini API key |

---

## ⚠️ License

Personal and non-commercial use only.
Licensed under **[Creative Commons BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)**.

---

## 👤 Connect with the Creator

Engineered by an 18-year-old developer building a real JARVIS-style assistant.
⭐ **Star the repository to support the journey to Mark 85.**

| Platform | Link |
|---|---|
| YouTube | [@FatihMakes](https://www.youtube.com/@FatihMakes) |
| Instagram | [@fatihmakes](https://www.instagram.com/fatihmakes) |

---

## 🛠️ Новые локальные инструменты (быстрое руководство)

- Telegram remote control: запустите `python bot.py` и добавьте токен в `api_keys.json` как поле `"telegram"` или экспортируйте `TELEGRAM_TOKEN`.
- Live dashboard: запустите `python web/dashboard.py` и откройте `http://127.0.0.1:8050` для просмотра логов и статуса Jarvis (дополнительно main API на :9000).
- Vector memory: `memory/vector_memory.py` использует `sentence-transformers` + `faiss` (опционально). После установки зависимостей Jarvis автоматически начнёт сохранять диалоги в векторную базу.
- Browser automation: `automation/browser_automation.py` использует Playwright (после `playwright install`).
- Sandboxed executor: `automation/sandbox_executor.py` — вспомогательный раннер для безопасного запуска команд с таймаутом и ограничениями (Unix).

### Быстрые команды установки

```bash
pip install -r requirements.txt
playwright install
python bot.py      # Telegram bot
python web/dashboard.py  # Dashboard
python main.py     # Запустить Jarvis
```

Если нужно, могу интегрировать подробное руководство по настройке Kali/OSINT-инструментов и whitelist для удалённого управления.
