"""Простой модуль слуха: VAD на уровне энергии и события начала/окончания речи.
Экспортирует `SimpleListener`, который принимает callback и вызывает его при старте/стопе речи.
"""
import threading
import time

try:
    import sounddevice as sd
    import numpy as np
except Exception:
    sd = None
    np = None


class SimpleListener:
    def __init__(self, callback=None, samplerate=16000, channels=1, chunk_size=1024, vad_threshold=0.01):
        self.callback = callback
        self.samplerate = samplerate
        self.channels = channels
        self.chunk_size = chunk_size
        self.vad_threshold = vad_threshold
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1.0)

    def _run(self):
        if sd is None or np is None:
            # No audio backend — emit unavailable heartbeat
            while not self._stop.is_set():
                if self.callback:
                    self.callback({'event': 'audio_unavailable'})
                time.sleep(1.0)
            return

        def callback(indata, frames, time_info, status):
            try:
                audio = np.frombuffer(indata, dtype=np.int16).astype(np.float32)
            except Exception:
                return
            rms = float(np.sqrt(np.mean(audio**2)))
            is_speaking = rms > (self.vad_threshold * 32768)
            if is_speaking:
                if self.callback:
                    self.callback({'event': 'speech_start', 'rms': rms})
            else:
                if self.callback:
                    self.callback({'event': 'speech_end', 'rms': rms})

        try:
            with sd.InputStream(samplerate=self.samplerate, channels=self.channels, blocksize=self.chunk_size, callback=callback):
                while not self._stop.is_set():
                    time.sleep(0.1)
        except Exception:
            if self.callback:
                self.callback({'event': 'audio_error'})
