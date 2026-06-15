#!/usr/bin/env python3
"""Direct pyttsx3 test with volume"""
import pyttsx3
import time

print("[TEST] Creating pyttsx3 engine...")
engine = pyttsx3.init()

print("[TEST] Setting properties...")
engine.setProperty('rate', 150)
engine.setProperty('volume', 1.0)  # Max volume

print("[TEST] Available voices:")
voices = engine.getProperty('voices')
for i, v in enumerate(voices):
    print(f"  {i}: {v.name}")

print("\n[TEST] Speaking test phrase...")
engine.say('Привет, это тест голоса. Жарвис включается.')
engine.runAndWait()

print("[TEST] Done!")
