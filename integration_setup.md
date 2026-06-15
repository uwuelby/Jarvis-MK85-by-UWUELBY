# 🤖 JARVIS MK37 V3.0 - Master-Integration Setup Guide

## 📦 Installation

### 1. Install Dependencies
```bash
pip install -r integration/requirements_integration.txt
```

### 2. Tor Setup (for network scanning)
```bash
# Ubuntu/Debian
sudo apt install tor

# macOS
brew install tor

# Start Tor service
sudo systemctl start tor  # Linux
brew services start tor  # macOS
```

### 3. Environment Variables
Create `.env` file in project root:
```env
# C2 Server
C2_HOST=0.0.0.0
C2_PORT=9999
C2_TOKEN=jarvis_mk37_secret_token_2026

# Tor
TOR_CONTROL_PORT=9051
TOR_SOCKS_PORT=9050
TOR_CONTROL_PASSWORD=

# Security
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_chat_id

# Automation
GOOGLE_AUTOMATION_ENABLED=true
PLAYWRIGHT_HEADLESS=true
GITHUB_TOKEN=your_github_token

# Debug
DEBUG=false
VERBOSE=false
```

---

## 🚀 Running JARVIS Master-Integration

### Start Main System (All modules)
```bash
python integration/main.py
```

### What Starts:
1. **Auto-Host Server** - QR code connection manager
   - Listens on `Local_IP:8888`
   - Generates 4-digit access token
   - Creates QR code with connection info
   - Token-based authentication

2. **C2 Server** - Listens on `0.0.0.0:9999`
   - Token-authenticated socket server
   - Encrypted command protocol
   
3. **Security Guard** - 24/7 monitoring
   - Voice alerts (pyttsx3)
   - Telegram notifications
   - Threat logging
   
4. **Tor Scanner** - Network reconnaissance
   - IP rotation every 5 seconds (NEWNYM)
   - Target scanning through Tor
   
5. **Automation Engine** - Ready for tasks
   - Playwright with stealth mode
   - Google/GitHub automation

6. **Memory System** - Persistent storage
   - JSON-based task tracking
   - Threat history
   - Connection logs

---

## 📱 Connect via QR Code (Auto-Host)

### On Phone/Mobile Device:

1. **Start JARVIS**: Run `python integration/main.py`

2. **See QR Code in Terminal**:
```
[JARVIS] Server started on 192.168.1.5:8888
[JARVIS] Access Token: 5729
[JARVIS] Scan this QR code to connect:
(ASCII QR code displayed)
```

3. **Scan with Phone**:
   - Use any QR code scanner app (native camera or dedicated app)
   - Scan the ASCII QR code in terminal
   - Will get connection string: `jarvis://192.168.1.5:8888?token=5729`

4. **Connect Using Python**:
```python
import asyncio
import socket

async def connect_to_jarvis(host, port, token):
    reader, writer = await asyncio.open_connection(host, port)
    
    # Send token
    writer.write(token.encode())
    await writer.drain()
    
    # Receive welcome
    response = await reader.read(1024)
    print(response.decode())
    
    # Now send commands
    writer.close()
    await writer.wait_closed()

# Parse QR data: jarvis://192.168.1.5:8888?token=5729
asyncio.run(connect_to_jarvis("192.168.1.5", 8888, "5729"))
```

5. **Or Use Auto-Host Client Script** (Recommended):
```bash
# Method 1: Using QR string
python integration/host_client.py --qr "jarvis://192.168.1.5:8888?token=5729"

# Method 2: Manual parameters
python integration/host_client.py 192.168.1.5 8888 5729

# Interactive shell opens:
> status
> memory tasks
> add_task "scan target.com"
> help
> quit
```

---

## 📱 Remote Control (Phone/Client)

### Option A: HTTP API
```bash
# Start C2 Client API server (separate terminal)
uvicorn integration.c2_system.client:app --host 0.0.0.0 --port 8000
```

**Send command from phone/remote:**
```bash
curl -X POST http://your-server-ip:8000/execute \
  -H "Content-Type: application/json" \
  -d '{
    "command": "add_task",
    "args": {"task": "scan google.com", "priority": "high"}
  }'
```

### Option B: Python Client
```python
from integration.c2_system import send_jarvis_command

# Send command
result = await send_jarvis_command("memory_query", {"query": "tasks"})
print(result)
```

---

## 🛡️ Security Features

### Auto-Host Token System
- **4-digit random token** generated on startup
- Token regenerated each session (unique)
- Token required for all connections
- Invalid tokens are logged as security events

### QR Code Benefits
- No manual IP/port typing needed
- Secure token embedded in QR
- Camera captures all connection parameters
- One-scan easy connection

### Token Authentication Flow
```
Phone scans QR → Gets: 192.168.1.5:8888?token=5729
Phone opens connection → Sends token: "5729"
JARVIS verifies token → Access granted
If token wrong → Connection rejected, threat logged
```

### Token Authentication
- All commands require valid C2_TOKEN
- Cryptographic encryption (Fernet)
- Automatic decryption/validation

### 24/7 Monitoring
- Checks every 10 seconds
- Voice alerts when threats detected
- Telegram notifications
- Full threat logging

### Tor Integration
- New exit IP every 5 seconds
- Untraceable network scanning
- Automatic circuit rotation

---

## 📝 Available Commands

### Memory Management
```python
# Query memory
await send_jarvis_command("memory_query", {"query": "tasks"})
await send_jarvis_command("memory_query", {"query": "threats"})
await send_jarvis_command("memory_query", {"query": "connections"})

# Add task
await send_jarvis_command("add_task", {
    "task": "Download report",
    "priority": "high"
})
```

### Automation
```python
# Create Google account
await send_jarvis_command("google_create", {
    "first_name": "Test",
    "last_name": "User"
})

# Create GitHub account
await send_jarvis_command("github_create", {
    "email": "test@example.com",
    "password": "SecurePass123!"
})
```

### Network Scanning
```python
# Scan target through Tor
await send_jarvis_command("tor_scan", {
    "target": "example.com",
    "ports": [80, 443, 8080]
})
```

---

## 📊 Log Files

All systems log to `integration/logs/`:

- `security.log` - Threat detections, security events
- `system.log` - General system events, component messages
- `errors.log` - All exceptions and error details

View in real-time:
```bash
tail -f integration/logs/security.log
tail -f integration/logs/system.log
tail -f integration/logs/errors.log
```

---

## 💾 Persistent Memory (JSON)

Location: `integration/memory.json`

Structure:
```json
{
  "tasks": [],
  "completed_tasks": [],
  "threats": [],
  "network_state": {},
  "automation_history": [],
  "server_connections": [],
  "metadata": {
    "created": "2026-06-05T...",
    "last_updated": "2026-06-05T...",
    "version": "3.0"
  }
}
```

---

## 🔧 Troubleshooting

### QR Code not displaying
```bash
# Check that qrcode library is installed
pip install qrcode[pil]

# Check terminal supports Unicode
export LANG=en_US.UTF-8
```

### Can't scan QR code
- Make sure phone's camera app has QR code recognition
- Download QR scanner app: "QR Code Reader" (Google Play / App Store)
- Increase terminal font size for better visibility
- Screenshot terminal and scan from image

### Connection timeout
```bash
# Check if JARVIS server is running
python integration/main.py

# Check local IP is correct
hostname -I  # Linux/Mac
ipconfig     # Windows
```

### Invalid token error
- Each JARVIS session has a new token
- Share token only with trusted devices
- Invalid token attempts are logged as security events

### Tor not connecting
```bash
# Check if Tor service is running
sudo systemctl status tor

# Restart Tor
sudo systemctl restart tor
```

### Playwright installation issues
```bash
# Install Chromium browser
playwright install chromium
```

### Voice alerts not working
```bash
# Check audio output
python -c "import pyttsx3; pyttsx3.init().say('Test'); pyttsx3.init().runAndWait()"
```

---

## 🎯 Architecture

```
JARVIS Master-Integration
├── Auto-Host Server (Port 8888)
│   ├── QR Code Generation (ASCII + PNG)
│   ├── Token Management (4-digit random)
│   └── Device Connection Handler
├── C2 Server (Socket + Token Auth)
│   ├── Command Handler Registry
│   └── Encrypted Protocol (Fernet)
├── Security Guard (24/7 Monitoring)
│   ├── Voice Alerts (pyttsx3)
│   ├── Telegram Notifications
│   └── Threat Logging
├── Networking (Tor Scanner)
│   ├── IP Rotation (NEWNYM)
│   └── Target Scanning
├── Automation Engine
│   ├── Playwright + Stealth
│   ├── Google Automation
│   └── GitHub Automation
└── Memory System
    ├── JSON Persistence
    ├── Task Tracking
    └── Threat History
```

---

## 📞 Support

For issues or feature requests, check:
- `integration/logs/` for error details
- System console output for real-time messages
- Memory file (`integration/memory.json`) for state

---

**JARVIS MK37 V3.0 - Ready to serve, Sir.** 🎩
