#!/usr/bin/env python3
"""Debug TTS system"""
import subprocess
import os
import json
import time
import sys

print('=== TEST 1: PowerShell System.Speech ===')
text = 'Привет, это тест голоса'
escaped = json.dumps(text)
command = (
    'Add-Type -AssemblyName System.Speech; '
    '$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; '
    '$s.Speak(' + escaped + ')'
)
print(f'Text: {text}')
try:
    result = subprocess.run(
        ['powershell', '-NoProfile', '-Command', command],
        capture_output=True,
        text=True,
        timeout=5
    )
    print(f'✓ PowerShell executed')
    print(f'  Return code: {result.returncode}')
    if result.stdout.strip():
        print(f'  Stdout: {result.stdout}')
    if result.stderr.strip():
        print(f'  Stderr: {result.stderr}')
except Exception as e:
    print(f'✗ PowerShell failed: {e}')

print('\n=== TEST 2: pyttsx3 ===')
try:
    import pyttsx3
    print('✓ pyttsx3 imported')
    engine = pyttsx3.init()
    engine.setProperty('rate', 150)
    print(f'✓ Engine initialized')
    rate = engine.getProperty('rate')
    print(f'  Rate: {rate}')
    voices = engine.getProperty('voices')
    print(f'  Available voices: {len(voices)}')
    for i, v in enumerate(voices[:3]):
        print(f'    {i}: {v.name}')
    
    print(f'\n  Speaking...')
    engine.say('Привет пользователь')
    engine.runAndWait()
    print('✓ pyttsx3 executed')
except Exception as e:
    print(f'✗ pyttsx3 failed: {e}')
    import traceback
    traceback.print_exc()

print('\n=== TEST 3: Check Windows audio devices ===')
try:
    import sounddevice as sd
    devices = sd.query_devices()
    print(f'✓ Found {len(devices)} audio devices')
    print(f'  Default output: {sd.default.device}')
    for i, dev in enumerate(devices):
        if dev['max_output_channels'] > 0:
            print(f'    {i}: {dev["name"]} (out: {dev["max_output_channels"]})')
except Exception as e:
    print(f'✗ sounddevice check failed: {e}')

print('\n=== Done ===')
