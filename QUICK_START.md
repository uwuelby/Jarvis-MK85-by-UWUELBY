# ⚙️ JARVIS MK37 — БЫСТРЫЙ СТАРТ И ДИАГНОСТИКА

## 🚀 БЫСТРЫЙ СТАРТ (5 МИНУТ)

### 1. Проверка окружения
```powershell
cd C:\Users\LOQ\Desktop\Jarvis-MK37-main
python -c "import google.genai; print('✅ Google GenAI OK')"
python -c "from playwright import sync_browser; print('✅ Playwright OK')"
python -c "import pyaudio; print('✅ PyAudio OK')"
```

### 2. Запуск Jarvis
```powershell
python main.py
```

### 3. Первые команды
```
"Привет" → проверка микрофона
"Какая погода в Ташкенте?" → веб-поиск
"Открой Google" → браузер
"Переключись на голос Fenrir" → смена голоса
```

---

## 🔍 ДИАГНОСТИКА ОШИБОК

### ❌ WebSocket Error 1008 (Policy Violation)

**Что это означает:**
- Сессия завершилась по причине превышения лимита (60 минут)
- Нарушение политики Google GenAI
- Неправильное закрытие соединения

**Решение:**
✅ **Уже реализовано в коде!**
- Jarvis автоматически переподключается
- Экспоненциальная задержка (2s, 4s, 6s... макс 30s)
- Логирование события в UI

**Действие:** Просто подожди ~5 секунд, Jarvis переподключится.

---

### ❌ UnicodeDecodeError: 'charmap' codec

**Что это означает:**
- Проблема с кодировкой текста в subprocess-командах
- Windows использует cp1251 для кириллицы

**Решение:**
✅ **Уже исправлено!**
- Все `subprocess.run()` вызовы используют:
  - `encoding='utf-8'`
  - `errors='replace'`
- Обрабатывает спецсимволы без ошибок

---

### ❌ Микрофон не работает

**Проверка:**
```powershell
python -c "import sounddevice as sd; print(sd.default_device())"
python -c "from actions.screen_processor import test_mic; test_mic()"
```

**Решение:**
- Проверь права доступа к микрофону
- Выбери правильное устройство в `main.py` (SEND_SAMPLE_RATE)
- Тест: `"Слышишь ли ты меня?"`

---

### ❌ Браузер не запускается

**Проверка:**
```powershell
python -c "from actions.browser_control import browser_control; print(browser_control({'action':'go_to','url':'https://google.com'}))"
```

**Решение:**
- Убедись что Chrome/Chromium установлен
- Проверь путь к профилю: `C:\Users\LOQ\AppData\Local\Google\Chrome\User Data`
- Закрой Chrome перед автоматизацией

---

### ❌ Kali Linux не подключается

**Проверка:**
```powershell
python -c "from main import kali; print(kali.run_command('whoami'))"
```

**Решение:**
- SSH ключ должен быть в `~/.ssh/id_rsa`
- Kali машина должна быть доступна на `172.20.10.3:22`
- Пользователь: `kali`, пароль либо SSH ключ

**Переопределение:**
```python
# в main.py
KALI_SSH_HOST = "ваш_адрес"
KALI_SSH_USER = "ваш_пользователь"
KALI_SSH_ENABLED = True
```

---

### ❌ Google API не работает

**Проверка:**
```powershell
python -c "from main import _get_api_key; print(_get_api_key()[:20]+'...')"
```

**Решение:**
- API ключ должен быть в `config/api_keys.json`:
  ```json
  {
    "google_api_key": "ваш_ключ_здесь",
    "jarvis_voice": "Fenrir"
  }
  ```
- Получи ключ: https://aistudio.google.com/app/apikey

---

## 📊 ЛОГИРОВАНИЕ И ОТЛАДКА

### Включение Debug Mode

**main.py:**
```python
# Строка 2683
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Просмотр логов

**В реальном времени:**
```powershell
Get-Content -Path "logs/jarvis.log" -Wait
```

**Последние ошибки:**
```powershell
Get-Content -Path "logs/jarvis.log" | Select-String "ERROR|❌|⚠️" | Select-Object -Last 20
```

---

## 🔄 ПРОЦЕСС ПЕРЕПОДКЛЮЧЕНИЯ (RECONNECTION LOGIC)

Когда происходит разрыв соединения:

```
[JARVIS] 🔌 Connecting...
   ↓
[JARVIS] ✅ Connected.    (если успех)
   ↓
[Работа...]

[Если ошибка WebSocket 1008]
   ↓
[JARVIS] ⚠️ APIError received
   ↓
[JARVIS] 🔁 GenAI APIError — graceful reconnect.
   ↓
[Ожидание 2-30 секунд...]
   ↓
[JARVIS] 🔌 Connecting... (повтор)
```

**Макс попыток:** Бесконечно (пока Jarvis работает)  
**Задержка между попытками:** 2s → 4s → 6s → ... → 30s

---

## 🧪 ТЕСТИРОВАНИЕ КОМПОНЕНТОВ

### Test 1: Browser Automation
```python
from actions.browser_control import browser_control

# Открытие сайта
result = browser_control({'action': 'go_to', 'url': 'https://google.com'})
print(result)

# Заполнение формы
result = browser_control({'action': 'fill_form', 'fields': {
    'input[name="q"]': 'python'
}})
print(result)

# Клик
result = browser_control({'action': 'smart_click', 'description': 'Search'})
print(result)
```

### Test 2: Kali Tools
```python
from main import kali

# Проверка подключения
code, out = kali.run_command('whoami')
print(f"Code: {code}, Output: {out}")

# Запуск инструмента
code, out = kali.run_command('nmap -V')
print(f"Code: {code}, Output: {out}")
```

### Test 3: File Management
```python
from actions.file_controller import file_controller

# Список файлов
result = file_controller({'action': 'list', 'path': 'downloads'})
print(result)

# Создание файла
result = file_controller({'action': 'create_file', 'path': 'documents', 'name': 'test.txt', 'content': 'Hello'})
print(result)
```

### Test 4: Voice Switching
```python
from main import _apply_voice_from_file

# Загрузить голос из файла
result = _apply_voice_from_file('C:\\Users\\LOQ\\Downloads\\voice.txt')
print(result)

# Проверить текущий голос
from main import JARVIS_VOICE
print(f"Current voice: {JARVIS_VOICE}")
```

---

## 🎯 ОПТИМИЗАЦИЯ ПРОИЗВОДИТЕЛЬНОСТИ

### 1. Снижение задержек микрофона
```python
# main.py, строка 187
CHUNK_SIZE = 512  # уменьшить с 1024 для меньшей задержки
```

### 2. Увеличение буфера аудио
```python
# Строка 2675
self.out_queue = asyncio.Queue(maxsize=50)  # увеличить с 30
```

### 3. Оптимизация Kali SSH
```python
# main.py, строка 1479
timeout = 60  # для быстрого Kali установить меньше
```

---

## 📈 МОНИТОРИНГ ЗДОРОВЬЯ СИСТЕМЫ

```python
# Частая проверка
from main import Jarvis
jarvis = Jarvis()

# CPU и память
import psutil
print(f"CPU: {psutil.cpu_percent()}%")
print(f"Memory: {psutil.virtual_memory().percent}%")

# Активные потоки
import threading
print(f"Active threads: {threading.active_count()}")

# Очереди
print(f"Audio queue size: {jarvis.audio_in_queue.qsize()}")
print(f"Out queue size: {jarvis.out_queue.qsize()}")
```

---

## 🛑 КРИТИЧЕСКИЕ КОМАНДЫ

| Команда | Действие | Риск |
|---------|----------|------|
| `"Выключи компьютер"` | Shutdown на 60s | ⚠️ Высокий |
| `"Удали C:\Windows"` | Блокирует опасные пути | ✅ Безопасно |
| `"Kali: rm -rf /"` | Отклоняется | ✅ Безопасно |
| `"Firewall panic mode"` | Блокирует весь трафик | ⚠️ Опасно |

---

## 📞 СВЯЗЬ И ПОДДЕРЖКА

- **Логи:** `logs/jarvis.log`
- **Отчеты:** `osint_reports/`, `recon_reports/`, `generated_scripts/`
- **Конфиг:** `config/api_keys.json`
- **Память:** `memory/long_term.json`

---

**Обновлено:** 2026-06-04  
**Статус:** ✅ Все системы функциональны
