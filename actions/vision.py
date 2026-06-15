"""Простой модуль зрения для Jarvis.
Использует OpenCV (если установлен) для захвата видеопотока и детекции лиц/тел.
Экспортирует `VisionMonitor` — класс, который запускает поток и вызывает callback с событиями.
"""
from threading import Thread, Event
import time

try:
    import cv2
except Exception:
    cv2 = None


class VisionMonitor:
    def __init__(self, callback=None, camera_index=0, interval=1.0):
        self.callback = callback
        self.camera_index = camera_index
        self.interval = interval
        self._stop = Event()
        self._thread = None

        # Try to load a face cascade as a lightweight detector
        self.face_cascade = None
        if cv2:
            try:
                self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
            except Exception:
                self.face_cascade = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = Thread(target=self._run, daemon=True, name="VisionMonitor")
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1.0)

    def _run(self):
        if cv2 is None:
            # fallback: just emit periodic heartbeat
            while not self._stop.is_set():
                if self.callback:
                    self.callback({'event': 'vision_unavailable'})
                time.sleep(self.interval)
            return

        cap = cv2.VideoCapture(self.camera_index)
        if not cap.isOpened():
            if self.callback:
                self.callback({'event': 'camera_error'})
            return

        while not self._stop.is_set():
            ret, frame = cap.read()
            if not ret:
                if self.callback:
                    self.callback({'event': 'frame_error'})
                time.sleep(self.interval)
                continue

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = []
            if self.face_cascade is not None:
                faces = self.face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60,60))

            if len(faces) > 0:
                # Simplified: report person detected and bounding boxes
                boxes = [{'x': int(x), 'y': int(y), 'w': int(w), 'h': int(h)} for (x,y,w,h) in faces]
                if self.callback:
                    self.callback({'event': 'person', 'boxes': boxes})
            else:
                if self.callback:
                    self.callback({'event': 'no_person'})

            time.sleep(self.interval)
