import threading
import time
import os
import traceback
from pathlib import Path
from typing import Callable, Optional

try:
    import cv2
except Exception:
    cv2 = None

try:
    import numpy as np
except Exception:
    np = None

from google.genai import types

try:
    from actions.screen_processor import _load_face_profile, _save_face_profile, _face_match
except Exception:
    _load_face_profile = None
    _save_face_profile = None
    _face_match = None

VISION_SYSTEM = None

VISION_TOOL_DECLARATION = types.FunctionDeclaration(
    name="vision",
    description="Uses the camera to capture, analyze, and report what is visible to Jarvis.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "action": types.Schema(type=types.Type.STRING,
                description="start | stop | status | snapshot | describe | enroll_face | verify_face | detect_objects"),
            "camera_index": types.Schema(type=types.Type.INTEGER,
                description="Camera index to use."),
            "filename": types.Schema(type=types.Type.STRING,
                description="Filename for saved snapshot."),
            "command": types.Schema(type=types.Type.STRING,
                description="Optional description or additional command."),
        },
        required=["action"]
    )
)


def _load_face_detector():
    if not cv2:
        return None
    try:
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        if os.path.exists(cascade_path):
            return cv2.CascadeClassifier(cascade_path)
    except Exception:
        pass
    return None


def _load_object_cascade(name: str):
    if not cv2:
        return None
    try:
        path = cv2.data.haarcascades + name
        if os.path.exists(path):
            return cv2.CascadeClassifier(path)
    except Exception:
        pass
    return None


def _largest_face(faces):
    if not faces:
        return None
    return max(faces, key=lambda rect: rect[2] * rect[3])


class VisionSystem:
    def __init__(
        self,
        alert_cb: Optional[Callable[[str], None]] = None,
        person_cb: Optional[Callable[[str], None]] = None,
        camera_index: int = 0,
    ):
        self.alert_cb = alert_cb
        self.person_cb = person_cb
        self.camera_index = camera_index
        self.running = False
        self._thread = None
        self._capture = None
        self._frame = None
        self._lock = threading.Lock()
        self._face_detector = _load_face_detector()
        self._object_cascades = {
            "fullbody": _load_object_cascade("haarcascade_fullbody.xml"),
            "upperbody": _load_object_cascade("haarcascade_upperbody.xml"),
            "eye": _load_object_cascade("haarcascade_eye.xml"),
        }
        self.config = {
            "fps": 15,
            "face_check_interval": 1.5,
            "ai_check_interval": 30.0,
            "motion_threshold": 2000,
            "enable_yolo": False,
            "enable_ocr": False,
            "enable_emotions": True,
            "enable_ai_scene": True,
            "night_vision": True,
            "stranger_snapshot": True,
        }
        self.last_face_seen = False
        self.last_face_time = 0.0

    def start(self):
        if self.running:
            return
        self.running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self.running = False
        if self._capture is not None:
            try:
                self._capture.release()
            except Exception:
                pass
            self._capture = None

    def _open_capture(self):
        if not cv2:
            raise RuntimeError("OpenCV is not installed.")
        self._capture = cv2.VideoCapture(self.camera_index)
        if not self._capture.isOpened():
            self._capture.release()
            self._capture = None
            raise RuntimeError(f"Camera index {self.camera_index} could not be opened.")
        self._capture.set(cv2.CAP_PROP_FPS, self.config["fps"])

    def _loop(self):
        try:
            self._open_capture()
        except Exception as exc:
            self.running = False
            message = f"Vision error: {exc}"
            if self.alert_cb:
                self.alert_cb(message)
            return

        while self.running:
            try:
                ret, frame = self._capture.read()
                if not ret:
                    time.sleep(0.5)
                    continue
                with self._lock:
                    self._frame = frame

                now = time.time()
                if self._face_detector and now - self.last_face_time > self.config["face_check_interval"]:
                    self._check_faces(frame)
                    self.last_face_time = now

                time.sleep(1.0 / max(1, self.config["fps"]))
            except Exception:
                traceback.print_exc()
                time.sleep(1.0)

    def _check_faces(self, frame):
        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self._face_detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
            found = len(faces) > 0
            if found and not self.last_face_seen:
                message = f"Vision sees {len(faces)} person(s) in front of the camera."
                if self.person_cb:
                    self.person_cb(message)
            self.last_face_seen = found
        except Exception:
            pass

    def _detect_objects(self, frame):
        if not cv2:
            return []
        objects = []
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        for label, cascade in self._object_cascades.items():
            if cascade is None:
                continue
            try:
                rects = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
                if len(rects) > 0:
                    objects.append({"label": label, "count": len(rects)})
            except Exception:
                pass
        return objects

    def _get_frame(self):
        if self._frame is None:
            return None
        with self._lock:
            return self._frame.copy()

    def _face_profile_match(self, frame):
        if _load_face_profile is None or _face_match is None:
            return None
        profile = _load_face_profile()
        if profile is None:
            return None
        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self._face_detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
            if not faces:
                return False
            face_rect = _largest_face(faces)
            x, y, w, h = face_rect
            face_crop = gray[y:y+h, x:x+w]
            return bool(_face_match(face_crop, profile))
        except Exception:
            return None

    def _save_current_face_profile(self, frame):
        if _save_face_profile is None:
            return False
        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self._face_detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
            if not faces:
                return False
            face_rect = _largest_face(faces)
            x, y, w, h = face_rect
            face_crop = gray[y:y+h, x:x+w]
            _save_face_profile(face_crop)
            return True
        except Exception:
            return False

    def capture_snapshot(self, filename: str = "vision_snapshot.jpg") -> str:
        if not cv2:
            raise RuntimeError("OpenCV is not installed.")
        with self._lock:
            frame = None if self._frame is None else self._frame.copy()
        if frame is None:
            raise RuntimeError("No camera frame available yet.")
        path = Path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not cv2.imwrite(str(path), frame):
            raise RuntimeError("Failed to write snapshot file.")
        return str(path.resolve())

    def describe_scene(self) -> str:
        with self._lock:
            frame = None if self._frame is None else self._frame.copy()
        if frame is None:
            return "No camera frame available yet."

        details = []
        if self._face_detector:
            try:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                faces = self._face_detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
                details.append(f"Detected {len(faces)} face(s)")
                if _load_face_profile is not None and faces:
                    match = self._face_profile_match(frame)
                    if match is True:
                        details.append("Recognized authorized face")
                    elif match is False:
                        details.append("Unknown face detected")
            except Exception:
                pass
        else:
            details.append("Face detection unavailable")

        objects = self._detect_objects(frame)
        for obj in objects:
            details.append(f"Detected {obj['count']} {obj['label']}(s)")

        if not details:
            return "Camera is running, but no detailed analysis is available."
        return ". ".join(details)

    def get_status(self) -> str:
        if not self.running:
            return "Vision is stopped."
        if self._capture is None:
            return "Vision is running but camera is not available yet."
        return f"Vision is running on camera index {self.camera_index}."


def get_vision(
    alert_cb: Optional[Callable[[str], None]] = None,
    person_cb: Optional[Callable[[str], None]] = None,
    camera_index: int = 0,
) -> VisionSystem:
    global VISION_SYSTEM
    if VISION_SYSTEM is None or not VISION_SYSTEM.running:
        VISION_SYSTEM = VisionSystem(alert_cb=alert_cb, person_cb=person_cb, camera_index=camera_index)
        VISION_SYSTEM.start()
    return VISION_SYSTEM


def vision_tool_handler(parameters=None, player=None, **kwargs):
    args = parameters or {}
    action = str(args.get("action", "status")).strip().lower()
    camera_index = args.get("camera_index", 0)
    filename = str(args.get("filename", "vision_snapshot.jpg")).strip()
    command = str(args.get("command", "")).strip()

    global VISION_SYSTEM
    if action == "start":
        try:
            VISION_SYSTEM = get_vision(alert_cb=None, person_cb=None, camera_index=int(camera_index))
            return "Vision system started."
        except Exception as e:
            return f"Vision start failed: {e}"

    if action == "stop":
        if VISION_SYSTEM is None:
            return "Vision is not running."
        VISION_SYSTEM.stop()
        return "Vision system stopped."

    if action == "status":
        if VISION_SYSTEM is None:
            return "Vision is not initialized."
        return VISION_SYSTEM.get_status()

    if action == "snapshot":
        if VISION_SYSTEM is None or not VISION_SYSTEM.running:
            return "Vision is not running. Start it first."
        try:
            output = VISION_SYSTEM.capture_snapshot(filename)
            return f"Snapshot saved: {output}"
        except Exception as e:
            return f"Snapshot failed: {e}"

    if action in ("describe", "analyze", "scene"):
        if VISION_SYSTEM is None or not VISION_SYSTEM.running:
            return "Vision is not running. Start it first."
        return VISION_SYSTEM.describe_scene()

    if action in ("enroll_face", "train_face", "save_face"):
        if VISION_SYSTEM is None or not VISION_SYSTEM.running:
            return "Vision is not running. Start it first."
        frame = VISION_SYSTEM._get_frame()
        if frame is None:
            return "No camera frame available yet."
        saved = VISION_SYSTEM._save_current_face_profile(frame)
        return "Face profile enrolled successfully." if saved else "No face detected to enroll."

    if action in ("verify_face", "match_face", "authorize"):
        if VISION_SYSTEM is None or not VISION_SYSTEM.running:
            return "Vision is not running. Start it first."
        frame = VISION_SYSTEM._get_frame()
        if frame is None:
            return "No camera frame available yet."
        match = VISION_SYSTEM._face_profile_match(frame)
        if match is True:
            return "Face verified: authorized person detected."
        if match is False:
            return "Face verified: unknown person detected."
        return "Face verification is not available. Please enroll a face profile first."

    if action in ("detect_objects", "objects", "inspect_objects"):
        if VISION_SYSTEM is None or not VISION_SYSTEM.running:
            return "Vision is not running. Start it first."
        frame = VISION_SYSTEM._get_frame()
        if frame is None:
            return "No camera frame available yet."
        detected = VISION_SYSTEM._detect_objects(frame)
        if not detected:
            return "No objects recognized by the camera cascades."
        return ", ".join(f"{item['count']} {item['label']}" for item in detected)

    if action == "command":
        if command:
            if command.lower().startswith("snapshot"):
                return vision_tool_handler({"action": "snapshot", "filename": filename})
            if command.lower().startswith("describe"):
                return vision_tool_handler({"action": "describe"})
        return "Unknown vision command. Use action=start|stop|status|snapshot|describe."

    return "Invalid vision action. Supported actions: start, stop, status, snapshot, describe."
