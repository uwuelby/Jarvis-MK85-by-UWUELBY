#!/usr/bin/env python3
"""Direct TTS test"""
import sys
sys.path.insert(0, '.')

import time
import threading
from main import Jarvis

# Create minimal Jarvis instance
print("[TEST] Creating Jarvis...")
j = Jarvis()
j.ui = None  # No UI

print("[TEST] Testing speak()...")
j.speak("Привет, я жарвис. Это тест голоса.")

print("[TEST] Waiting for TTS to complete...")
time.sleep(5)

print("[TEST] Done!")
