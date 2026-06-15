#!/usr/bin/env python
"""JARVIS Status Check - Quick verification of all components"""

import asyncio
import json
from pathlib import Path
import sys

async def check_status():
    print("\n" + "="*60)
    print("JARVIS MK37 - SYSTEM STATUS CHECK".center(60))
    print("="*60 + "\n")
    
    # 1. Check QR PNG
    print("[1] QR CODE IMAGE")
    qr_path = Path(__file__).parent / "connection_qr.png"
    if qr_path.exists():
        size = qr_path.stat().st_size
        print(f"   ✓ File exists: {qr_path}")
        print(f"   ✓ Size: {size} bytes")
    else:
        print(f"   ✗ NOT FOUND: {qr_path}")
    
    # 2. Check Auto-Host initialization
    print("\n[2] AUTO-HOST (QR Server)")
    try:
        from integration.host_manager import auto_host
        result = await auto_host.initialize()
        if result:
            print(f"   ✓ Initialized: {result}")
            print(f"   ✓ Local IP: {auto_host.local_ip}")
            print(f"   ✓ Port: {auto_host.port}")
            print(f"   ✓ Token: {auto_host.access_token}")
            print(f"   ✓ URL: {auto_host.get_connection_string()}")
        else:
            print("   ✗ Initialization failed")
    except Exception as e:
        print(f"   ✗ Error: {e}")
    
    # 3. Check API Keys
    print("\n[3] API CONFIGURATION")
    api_config = Path(__file__).parent / "config" / "api_keys.json"
    if api_config.exists():
        try:
            with open(api_config) as f:
                cfg = json.load(f)
            keys_found = []
            if cfg.get("gemini_api_key"):
                keys_found.append("Gemini")
            if cfg.get("telegram"):
                keys_found.append("Telegram")
            if keys_found:
                print(f"   ✓ Keys configured: {', '.join(keys_found)}")
            else:
                print("   ⚠ No API keys found in config")
        except Exception as e:
            print(f"   ✗ Error reading config: {e}")
    else:
        print(f"   ⚠ Config not found: {api_config}")
    
    # 4. Check Memory
    print("\n[4] MEMORY SYSTEM")
    try:
        from memory.memory_manager import load_memory
        mem = load_memory()
        print(f"   ✓ Memory loaded: {len(mem)} entries")
    except Exception as e:
        print(f"   ✗ Error: {e}")
    
    # 5. Check TTS
    print("\n[5] TEXT-TO-SPEECH (TTS)")
    try:
        import pyttsx3
        print(f"   ✓ pyttsx3 available (fallback)")
    except ImportError:
        print(f"   ⚠ pyttsx3 not available (will use PowerShell TTS)")
    
    # 6. Check Audio
    print("\n[6] AUDIO SYSTEM")
    try:
        import sounddevice as sd
        devs = sd.query_devices()
        print(f"   ✓ sounddevice available")
        print(f"   ✓ Audio devices: {len(devs)} found")
    except Exception as e:
        print(f"   ⚠ sounddevice: {e}")
    
    print("\n" + "="*60)
    print("STATUS CHECK COMPLETE".center(60))
    print("="*60)
    print("\nREADY TO START JARVIS:")
    print("  python main.py              (Desktop UI)")
    print("  python -m integration.main  (Integration mode)")
    print("\nTO CONNECT FROM PHONE:")
    print("  1. Scan connection_qr.png with iPhone camera")
    print("  2. Or visit: http://{auto_host.local_ip}:{auto_host.port}")
    print("="*60 + "\n")

if __name__ == "__main__":
    asyncio.run(check_status())
