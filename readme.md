# Jarvis-MK85 by UWUELBY

**Jarvis-MK85** is a personal AI assistant created and owned by **UWUELBY**.

Jarvis-MK85 is a Windows desktop AI assistant with real-time voice
conversation, microphone listening, computer control, persistent memory,
camera vision, browser automation, network monitoring, Kali Linux integration,
security tools and a holographic-style interface.

GitHub: **https://github.com/uwuelby/Jarvis-MK85-by-UWUELBY**  
Author: **UWUELBY**  
Telegram: **@uwuelby**  
Year: **2026**

## Search Keywords

Jarvis-MK85, Jarvis AI assistant, UWUELBY Jarvis, voice assistant, desktop AI,
Gemini Live assistant, Windows AI assistant, Python AI assistant, Jarvis voice
control, AI automation, computer control assistant, Kali Linux assistant,
network monitoring assistant, holographic Jarvis UI, personal AI assistant,
Russian voice assistant, smart home AI, browser automation AI.

## Ownership

This is **UWUELBY's personal project**.

People may use Jarvis for personal, private and non-commercial purposes, but
they may not sell it, re-upload it as their own project, remove the author name,
rename it as their own product, or create a paid service/product from it.

Only **UWUELBY** can sell, commercially license or commercially distribute
Jarvis.

See `LICENSE` for the full terms.

## Public Repository

The official public repository should be:

```text
https://github.com/uwuelby/Jarvis-MK85-by-UWUELBY
```

If you see this project under another GitHub owner, it is not the official
public link unless UWUELBY says otherwise.

## What Jarvis Can Do

### Voice And Conversation

- Listens through the microphone in real time.
- Supports whisper-friendly microphone mode with configurable gain and VAD.
- Responds by voice using Gemini Live voices such as Fenrir, Orus, Charon,
  Kore and Puck.
- Supports local neural TTS fallback through Edge TTS.
- Supports Windows TTS fallback when audio output is unavailable.
- Can be interrupted while speaking.
- Supports text commands from the UI.
- Keeps the interface state in sync: listening, thinking, speaking and muted.

### AI Brain

- Uses Gemini Live API for real-time assistant behavior.
- Keeps a system prompt/persona for Jarvis-style answers.
- Responds in Russian by default.
- Supports concise voice-friendly answers.
- Handles tool calls asynchronously so long operations do not freeze the
  websocket.
- Has a response watchdog and automatic reconnect logic.

### Memory

- Saves and loads persistent memory.
- Stores short-term conversation context.
- Supports layered memory for emotions, notes and context.
- Supports vector memory when optional dependencies are installed.
- Remembers user commands and recent assistant state.
- Can remind about pending tasks after restart.

### Computer Control

- Opens applications.
- Runs local commands.
- Controls files and folders.
- Reads and processes documents.
- Controls desktop actions.
- Helps with scripts, coding tasks and local automation.
- Can generate and run small prototypes through project tools.

### Browser And Web Automation

- Browser automation through Playwright.
- Web search actions.
- YouTube/video helper tools.
- Flight search helper.
- Live web dashboard.
- Remote browser/phone control pages.

### Vision

- Camera-based vision module.
- Scene analysis.
- Object detection support.
- OCR/screen processing support.
- Face/profile based authentication support.
- Holographic-style UI and optional vision monitor.

### Kali Linux And Security Tools

- Connects to Kali through SSH or WSL when configured.
- Runs authorized Kali commands through a controlled interface.
- Supports Nmap, Nikto, Gobuster, SQLMap, Hydra and OSINT-style workflows when
  installed on Kali.
- Can run recon-style tasks with timeouts and safety checks.
- Includes dangerous-command confirmation logic.
- Continues working even when Kali is offline.

### Network Monitoring

- 24/7 network monitor.
- Detects new devices in the LAN.
- Tracks known devices.
- Can report suspicious ports and network changes.
- Includes network guardian/security monitor modules.
- Supports configurable trusted device lists.

### Smart Home And Integrations

- MQTT orchestrator support.
- Environment automation actions.
- Smart home style command hooks.
- Distributed orchestrator for multi-device coordination.
- AI bridge for integration with other agents/services.

### Automation And Productivity

- Reminder actions.
- Daily planner/scheduler assistant.
- Productivity tracker.
- Project inspector.
- Finance analysis helper.
- Engineering design assistant.
- Learning companion.
- Adaptive recommender.
- Dreaming/online learning modules.

### Interface

- Main Tkinter UI.
- Holographic-style UI modules.
- Status indicators for listening, speaking, thinking and locked/muted state.
- Text input.
- Camera/auth controls.
- Phone/browser control surfaces.

### Telegram And Remote Control

- Telegram bot module is present.
- Remote control scripts are present.
- API/dashboard components are present.
- Tokens and private config must be added locally and are not committed.

## Important Safety Notes

Jarvis is a local assistant framework. Some modules can run terminal commands,
network scans or Kali tools. Use it only on systems and networks you own or are
authorized to test.

The author is not responsible for misuse, damage, data loss, policy violations
or illegal activity.

## Installation

Clone the repository:

```bash
git clone https://github.com/uwuelby/Jarvis-MK85-by-UWUELBY.git
cd Jarvis-MK85-by-UWUELBY
```

Install dependencies:

```bash
pip install -r requirements.txt
playwright install
```

Create local configuration:

```bash
copy config\api_keys.example.json config\api_keys.json
```

Open `config/api_keys.json` and add your own Gemini API key.

Run Jarvis:

```bash
python main.py
```

## Configuration

Private configuration is stored in `config/api_keys.json`.

This file is intentionally ignored by git. Do not upload real API keys,
Telegram tokens, SSH details, face profiles, memory files or voice samples.

Useful settings:

- `gemini_api_key`: Gemini API key.
- `jarvis_voice`: Gemini voice, for example `Fenrir`.
- `jarvis_use_neural_tts`: use Edge TTS instead of Gemini voice.
- `jarvis_mic_gain`: microphone amplification for quiet speech.
- `jarvis_vad_threshold`: voice activity threshold.
- `kali_ssh_host`: Kali VM IP.
- `kali_ssh_user`: Kali SSH username.
- `kali_ssh_port`: Kali SSH port.
- `jarvis_require_admin`: whether Jarvis should auto-request administrator
  rights on startup.

## Kali Setup

Jarvis works without Kali. Kali is only needed for Kali-specific security tools.

To connect Kali over SSH:

```bash
sudo systemctl enable --now ssh
```

From Windows, add your public key to Kali:

```powershell
type $env:USERPROFILE\.ssh\id_rsa.pub | ssh kali@192.168.1.116 "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
```

Check the connection:

```powershell
ssh kali@192.168.1.116 "echo JARVIS_KALI_OK"
```

## Project Structure

```text
main.py                 Main Jarvis runtime
ui.py                   Main desktop UI
actions/                Tool/action modules
automation/             Browser and sandbox automation
config/                 Example config and prompt loader
core/                   Core brain/hearing/proactive modules
memory/                 Memory systems
vision/                 Vision system
learning/               Online learning and dreaming modules
distributed/            Orchestrator modules
integrations/           AI bridge and external integrations
web/                    Dashboard/API surface
utils/                  Voice and helper utilities
tests/                  Basic tests
```

## License

Jarvis-MK85 is released under a custom **Personal Use
Source-Available Non-Commercial License**.

Allowed:

- personal use;
- education and research;
- private local modification;
- studying the code.

Not allowed:

- selling Jarvis;
- reselling modified copies;
- uploading a renamed copy as your own project;
- removing UWUELBY credits;
- building a paid product, SaaS, API or commercial service from this code;
- using the Jarvis name/branding/interface identity for a competing product.

Commercial permission can only be granted by **UWUELBY**.

Contact: **@uwuelby** on Telegram.

## Author

**UWUELBY**

Telegram: **@uwuelby**

Jarvis-MK85 © 2026 UWUELBY. All rights reserved.
