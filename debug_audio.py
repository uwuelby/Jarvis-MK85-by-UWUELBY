#!/usr/bin/env python3
"""Debug Windows TTS and audio output"""
import subprocess
import os
import sys

print("=== Windows Audio Configuration ===\n")

# Check volume
print("[1] Checking Windows volume...")
try:
    result = subprocess.run(
        ["powershell", "-Command", 
         "Add-Type -AssemblyName System.Windows.Forms; "
         "[System.Windows.Forms.SystemInformation]::SystemMenuFont; "
         "$vol = (Get-Volume -ErrorAction SilentlyContinue); "
         "Write-Host \"Volume level: $($vol.Volume)\" -ForegroundColor Cyan"],
        capture_output=True,
        text=True,
        timeout=5
    )
    print(result.stdout if result.stdout else "Could not determine volume")
    if result.stderr:
        print(f"Stderr: {result.stderr}")
except Exception as e:
    print(f"Error: {e}")

# Check default audio device
print("\n[2] Checking default audio device...")
try:
    result = subprocess.run(
        ["powershell", "-Command", 
         "Get-AudioDevice -List | Where-Object { $_.Type -eq 'Playback' -and $_.Default -eq $true } | Select-Object -ExpandProperty Name"],
        capture_output=True,
        text=True,
        timeout=5
    )
    print(f"Default playback device: {result.stdout.strip() if result.stdout.strip() else 'Not found'}")
except Exception as e:
    print(f"Error: {e}")

# Test Windows TTS directly
print("\n[3] Testing Windows TTS directly...")
try:
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "Add-Type -AssemblyName System.Speech; "
         "[System.Speech.Synthesis.SpeechSynthesizer]::new().Speak('Тест голоса'); "
         "Write-Host 'TTS executed successfully'"],
        capture_output=True,
        text=True,
        timeout=10
    )
    print(f"Result: {result.stdout if result.stdout else 'No output'}")
    print(f"Errors: {result.stderr if result.stderr else 'None'}")
    print(f"Return code: {result.returncode}")
except subprocess.TimeoutExpired:
    print("Windows TTS timed out (this is normal if audio is playing)")
except Exception as e:
    print(f"Error: {e}")

# List audio output drivers
print("\n[4] Listing audio output drivers...")
try:
    result = subprocess.run(
        ["powershell", "-Command",
         "Get-PnpDevice -Class MEDIA | Where-Object { $_.Status -eq 'OK' } | Select-Object -ExpandProperty Name"],
        capture_output=True,
        text=True,
        timeout=5
    )
    devices = result.stdout.strip().split('\n') if result.stdout.strip() else []
    print(f"Active audio devices: {len(devices)}")
    for dev in devices[:5]:
        print(f"  - {dev}")
except Exception as e:
    print(f"Error: {e}")

print("\n[5] Testing sounddevice output...")
try:
    import sounddevice as sd
    import numpy as np
    
    print(f"Default output device: {sd.default.device}")
    dev_info = sd.query_devices(sd.default.device[1])
    print(f"Device: {dev_info['name']}")
    print(f"Max output channels: {dev_info['max_output_channels']}")
    
    # Try playing a simple tone
    if dev_info['max_output_channels'] > 0:
        print("Playing 1-second test tone...")
        sr = 22050
        duration = 1
        freq = 440  # A4
        t = np.linspace(0, duration, int(sr * duration))
        audio = np.sin(2 * np.pi * freq * t) * 0.3  # 30% volume
        sd.play(audio, sr)
        sd.wait()
        print("Test tone completed")
except Exception as e:
    print(f"Error: {e}")

print("\n=== End Debug ===")
