# 📱 JARVIS MK37 - QR KOD ULANISH ALIFBOSI

## **🚀 STEP 1: JARVIS ISHGA TUSHIRISH**

**Terminal 1 da:**
```bash
python integration/main.py
```

**NATIJA - Terminal da ko'rsatiladi:**
```
================================================================================
║                 🚀 JARVIS MK37 AUTO-HOST SERVER STARTED                   ║
================================================================================

  📍 SERVER CONFIGURATION:
     Local IP:    192.168.1.5
     Port:        8888
     Token:       5729

  🔐 CONNECTION INFORMATION:
     String: jarvis://192.168.1.5:8888?token=5729
     Command: python integration/host_client.py 192.168.1.5 8888 5729

  📱 SCAN QR CODE WITH PHONE CAMERA:

  ██████████████████████████████████████████████████████
  ██        ██  ██    ██  ██    ██      ██  ██    ██
  ██  ██████████  ██████████  ██  ██████  ██  ██████
  ██  ██    ██  ██    ██  ██  ██  ██    ██  ██    ██
  ██  ██████████  ██████████  ██  ██████████  ██████
  ██        ██  ██    ██  ██  ██      ██    ██
  ██████████████████████████████████████████████████████

  ⏳ WAITING FOR DEVICE CONNECTION...
  🔄 QR CODE WILL REFRESH EVERY 1 MINUTE

================================================================================
```

---

## **📱 STEP 2: TELEFONDAN ULANISH**

### **VARIANT A - QR Kodni Skanerlang (ENG OSON)**

1. **Telefonagi kamera app ni oching**
   - iOS: Native Camera app
   - Android: Native Camera app yoki "Google Lens"

2. **QR kodni terminaldan skanerlang**
   - Terminal da ko'rsatilgan QR kod ga kamera tutasiz
   - Avtomatik ravishda URL chiqadi: `jarvis://192.168.1.5:8888?token=5729`

3. **URL dan IP/Port/Token oladi**
   - IP: `192.168.1.5`
   - Port: `8888`
   - Token: `5729`

---

### **VARIANT B - Python Client Orqali Ulanish (TAVSIYA)**

**Terminal 2 da (yangi PowerShell):**

```bash
python integration/host_client.py 192.168.1.5 8888 5729
```

**YA'NI: Terminal 1 dan ko'rsatilgan IP, Port, Token bilan:**

```bash
# Agar terminal 1 da:
# Local IP: 192.168.X.X
# Port: 8888
# Token: XXXX
# ⬇️
python integration/host_client.py 192.168.X.X 8888 XXXX
```

---

## **✅ NATIJA - INTERACTIVE SHELL OCHILADI**

```
[*] Connecting to 192.168.1.5:8888...
✅ Connected! Response: Welcome to JARVIS MK37! Connected as 192.168.100.15:54321

JARVIS Auto-Host Interactive Shell
Type 'help' for commands, 'quit' to exit
============================================================

> status
Response: {"status": "online", "version": "3.0"}

> help
Available commands:
  status              - Get JARVIS status
  memory <query>      - Query memory (tasks, threats, connections)
  add_task <name>     - Add new task
  scan <target>       - Scan target through Tor
  google              - Create Google account
  github <email>      - Create GitHub account
  help                - Show this help
  quit                - Exit shell

> add_task "Scan google.com for security"
Response: {"task_id": 1, "message": "Task added: Scan google.com for security"}

> memory tasks
Response: {"tasks": [{"id": 1, "task": "Scan google.com for security", "status": "pending", "priority": "normal"}]}

> quit
Disconnecting...
```

---

## **🔄 QR KOD HAR 1 MINUTDA YANGILANIB TURADI**

Terminal 1 da har 60 sekunddan keyin yangi QR kod chiqadi:

```
================================================================================
║ 🔄 QR CODE REFRESHED [15:30:45] - Scan with phone camera ║
================================================================================

  ██████████████████████████████████████████████████████
  (yangi QR kod ASCII formatida)
  ██████████████████████████████████████████████████████

  📱 QUICK CONNECT:
     Terminal: python integration/host_client.py 192.168.1.5 8888 5729
     URL: jarvis://192.168.1.5:8888?token=5729

================================================================================
```

---

## **🛡️ XAVFSIZLIK FEATURES**

✅ **Token Authentication** - 4-xonali tasodifiy token (har seans yangi)
✅ **Encrypted Connection** - Fernet cipher bilan encoded
✅ **Auto-Refresh QR** - Har 1 minutda yangi QR kod
✅ **Multi-Client** - Bir vaqtda ko'p device ulanishi mumkin
✅ **Persistent Memory** - Barcha ulanish `memory.json` ga yoziladi
✅ **Attack Prevention** - Invalid token attempts logged as security events

---

## **📊 REAL-TIME MONITORING**

Terminal 1 da ko'rsatiladi:

```
[2026-06-05 15:30:50] [HOST_MANAGER] Device connected: 192.168.100.15:54321
✅ Device Connected: 192.168.100.15:54321
   Access Token: 5729
   Connection logged to memory.json
```

---

## **🎯 QAYSI METHOD TANLASH?**

| Method | Qo'llanish | Qiynchiligi |
|--------|-----------|-----------|
| **QR Kod** | Telefon kamerasi | ⭐ Oson |
| **Python Client** | `python host_client.py IP PORT TOKEN` | ⭐⭐ O'rtacha |
| **Manual Socket** | Direct TCP connection | ⭐⭐⭐ Qiyin |

**TAVSIYA:** Python Client (Variant B) - Eng tez va ishonchli

---

## **❓ AGAR MUAMMO BO'LSA?**

### **QR kod o'qilmayapti?**
- Terminal fontini kattalashtiring
- QR kod noto'g'ri skanerlangan - qayta skanerlang
- Telefon Light kutubxona o'rnating

### **Ulanish taqsirlanyapti?**
- IP manzili to'g'ri ekanligini tekshiring: `ipconfig` (Windows) yoki `hostname -I` (Linux)
- Port 8888 ochiq ekanligini tekshiring
- Firewall ruxsati berilganini tekshiring

### **Token noto'g'ri?**
- Terminal 1 da ko'rsatilgan tokenni nusxa qiling
- Token har seans yangi (JARVIS qayta ishga tushganda)

---

## **🔌 ULANISH JARAYONI (TECHNICAL)**

```
1. JARVIS starts → Local IP detected → Token generated
                ↓
2. QR Code created → jarvis://192.168.1.5:8888?token=5729
                ↓
3. Phone scans QR → Gets IP, Port, Token
                ↓
4. Client connects to 192.168.1.5:8888
                ↓
5. Sends token: "5729"
                ↓
6. JARVIS verifies → Access granted
                ↓
7. Connection logged to memory.json
                ↓
8. Ready for commands!
```

---

## **🚀 KAYTA BOSHLASH?**

Terminal 1 JARVIS ishga tushgan, Terminal 2 da ulanasiz:

```bash
# TERMINAL 1 (JARVIS)
python integration/main.py

# TERMINAL 2 (CLIENT) - Terminal 1 dan IP/Token olgan keyin
python integration/host_client.py 192.168.1.5 8888 5729
```

**TAYYOR! Endi JARVIS bilan ishlashingiz mumkin.** 🎉

---

## **📝 QUYIDAGI KOMANDALAR MAVJUD**

```
> status                    - System status
> memory tasks             - Pending tasks
> memory threats           - Security threats
> memory connections       - Connected devices
> add_task "name"          - Add new task
> scan google.com:80       - Scan through Tor
> google                   - Create Google account
> github user@email.com    - Create GitHub account
> help                     - Show help
> quit                     - Exit client
```

---

**JARVIS MK37 V3.0 - TAYYOR BO'LISH UCHUN TAYYOR!** 🎯
