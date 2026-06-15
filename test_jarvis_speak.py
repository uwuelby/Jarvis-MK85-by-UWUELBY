#!/usr/bin/env python3
"""Make Jarvis speak immediately"""
import sys
sys.path.insert(0, '.')

from main import Jarvis
import time
import threading

# Create Jarvis
j = Jarvis()
j.ui = None  # Disable UI

# Test messages
messages = [
    "Привет! Я жарвис, виртуальный ассистент.",
    "Windows TTS работает нормально.",
    "Если вы это слышите, то голос включен.",
]

print("\n[TEST] Starting TTS tests...")
for msg in messages:
    print(f"\n[TEST] Speaking: {msg}")
    j.speak(msg)
    time.sleep(3)  # Wait for TTS to complete

print("\n[TEST] All tests completed!")
