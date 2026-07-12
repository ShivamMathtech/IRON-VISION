from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Callable

import cv2

from ironvision.core.logger import get_logger
from ironvision.core.models import FaceStatus, GestureDetection
from ironvision.vision.face_auth import FaceAuthenticator
from ironvision.vision.gesture_engine import GestureEngine

LOGGER = get_logger(__name__)


class CameraEngine:
    def __init__(
        self,
        camera_index: int,
        width: int,
        height: int,
        fps: int,
        model_dir: Path,
        face_threshold: float,
    ) -> None:
        self.camera_index = int(camera_index)
        self.width = int(width)
        self.height = int(height)
        self.fps = int(fps)
        self.model_dir = Path(model_dir)
        root = self.model_dir.parent
        self.gesture = GestureEngine(self.model_dir / "gesture_recognizer.task")
        self.face = FaceAuthenticator(
            self.model_dir / "face_detection_yunet_2023mar.onnx",
            self.model_dir / "face_recognition_sface_2021dec.onnx",
            root / "face_profile.npy",
            root / "face_profile.json",
            similarity_threshold=face_threshold,
        )
        self.on_frame: Callable | None = None
        self.on_gesture: Callable[[GestureDetection], None] | None = None
        self.on_face: Callable[[FaceStatus], None] | None = None
        self.on_error: Callable[[str], None] | None = None
        self._thread: threading.Thread | None = None
        self._running = threading.Event()
        self._latest_raw = None
        self._latest_lock = threading.RLock()
        self._frame_count = 0
        self._last_face_status = FaceStatus()

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._running.set()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="IronVisionCamera")
        self._thread.start()

    def stop(self) -> None:
        self._running.clear()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.5)
        self.gesture.close()

    def latest_frame(self):
        with self._latest_lock:
            return None if self._latest_raw is None else self._latest_raw.copy()

    def enroll_face(self, name: str) -> tuple[bool, str]:
        frame = self.latest_frame()
        if frame is None:
            return False, "Camera frame is not ready."
        return self.face.enroll(frame, name)

    def _loop(self) -> None:
        capture = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
        if not capture.isOpened():
            capture = cv2.VideoCapture(self.camera_index)
        if not capture.isOpened():
            self._emit_error(f"Unable to open camera index {self.camera_index}")
            return

        capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        capture.set(cv2.CAP_PROP_FPS, self.fps)
        target_delay = 1.0 / max(1, self.fps)

        try:
            while self._running.is_set():
                started = time.monotonic()
                ok, frame = capture.read()
                if not ok:
                    self._emit_error("Camera frame capture failed")
                    time.sleep(0.2)
                    continue

                frame = cv2.flip(frame, 1)
                with self._latest_lock:
                    self._latest_raw = frame.copy()

                self._frame_count += 1
                annotated = frame.copy()
                detection = GestureDetection()
                face_status = FaceStatus()

                if self._frame_count % 2 == 0:
                    annotated, detection = self.gesture.process(annotated)
                    if self.on_gesture:
                        self.on_gesture(detection)

                if self._frame_count % 6 == 0:
                    self._last_face_status = self.face.verify(frame)
                    if self.on_face:
                        self.on_face(self._last_face_status)
                face_status = self._last_face_status

                if face_status.bbox:
                    self.face.draw(annotated, face_status)

                if self.on_frame:
                    self.on_frame(annotated)

                elapsed = time.monotonic() - started
                if elapsed < target_delay:
                    time.sleep(target_delay - elapsed)
        finally:
            capture.release()

    def _emit_error(self, message: str) -> None:
        LOGGER.error(message)
        if self.on_error:
            self.on_error(message)
