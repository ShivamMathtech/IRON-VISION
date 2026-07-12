from __future__ import annotations

import math
import time
from collections import deque
from pathlib import Path

import cv2
import mediapipe as mp

from ironvision.core.logger import get_logger
from ironvision.core.models import GestureDetection

LOGGER = get_logger(__name__)

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]


class GestureEngine:
    def __init__(self, model_path: Path) -> None:
        self.model_path = Path(model_path)
        self.recognizer = None
        self._wrist_history: deque[tuple[float, float]] = deque(maxlen=12)
        self._last_swipe_at = 0.0
        self._load()

    @property
    def ready(self) -> bool:
        return self.recognizer is not None

    def _load(self) -> None:
        if not self.model_path.exists():
            LOGGER.warning("Gesture model missing: %s", self.model_path)
            return
        try:
            from mediapipe.tasks import python
            from mediapipe.tasks.python import vision

            options = vision.GestureRecognizerOptions(
                base_options=python.BaseOptions(model_asset_path=str(self.model_path)),
                running_mode=vision.RunningMode.IMAGE,
                num_hands=1,
                min_hand_detection_confidence=0.55,
                min_hand_presence_confidence=0.55,
                min_tracking_confidence=0.55,
            )
            self.recognizer = vision.GestureRecognizer.create_from_options(options)
            LOGGER.info("Gesture recognizer loaded")
        except Exception as exc:  # noqa: BLE001
            LOGGER.exception("Could not initialize Gesture Recognizer: %s", exc)
            self.recognizer = None

    def process(self, frame_bgr):
        annotated = frame_bgr.copy()
        if self.recognizer is None:
            cv2.putText(
                annotated,
                "Gesture model unavailable - run setup_models.py",
                (18, 34),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                (0, 180, 255),
                2,
                cv2.LINE_AA,
            )
            return annotated, GestureDetection()

        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        try:
            result = self.recognizer.recognize(image)
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("Gesture recognition failed: %s", exc)
            return annotated, GestureDetection()

        if not result.hand_landmarks:
            self._wrist_history.clear()
            return annotated, GestureDetection()

        landmarks = result.hand_landmarks[0]
        points = [(float(p.x), float(p.y), float(p.z)) for p in landmarks]
        label = "Unknown"
        confidence = 0.0
        handedness = "Unknown"

        if result.gestures and result.gestures[0]:
            category = result.gestures[0][0]
            label = category.category_name or "Unknown"
            confidence = float(category.score or 0.0)
        if result.handedness and result.handedness[0]:
            handedness = result.handedness[0][0].category_name or "Unknown"

        swipe = self._detect_swipe(points[0][0], label)
        if swipe:
            label = swipe
            confidence = 0.96

        thumb = points[4]
        index_tip = points[8]
        pinch_distance = math.dist((thumb[0], thumb[1]), (index_tip[0], index_tip[1]))

        detection = GestureDetection(
            label=label,
            confidence=confidence,
            landmarks=points,
            handedness=handedness,
            metadata={
                "index_tip": (index_tip[0], index_tip[1]),
                "pinch_distance": pinch_distance,
            },
        )
        self._draw(annotated, detection)
        return annotated, detection

    def _detect_swipe(self, wrist_x: float, base_label: str) -> str | None:
        now = time.monotonic()
        if base_label != "Open_Palm":
            self._wrist_history.clear()
            return None

        self._wrist_history.append((now, wrist_x))
        while self._wrist_history and now - self._wrist_history[0][0] > 0.55:
            self._wrist_history.popleft()

        if len(self._wrist_history) < 5 or now - self._last_swipe_at < 1.0:
            return None

        oldest_time, oldest_x = self._wrist_history[0]
        delta = wrist_x - oldest_x
        elapsed = now - oldest_time
        if elapsed <= 0 or abs(delta) < 0.23:
            return None

        self._last_swipe_at = now
        self._wrist_history.clear()
        return "Swipe_Right" if delta > 0 else "Swipe_Left"

    @staticmethod
    def _draw(frame, detection: GestureDetection) -> None:
        height, width = frame.shape[:2]
        points_px = [(int(x * width), int(y * height)) for x, y, _ in detection.landmarks]
        for start, end in HAND_CONNECTIONS:
            cv2.line(frame, points_px[start], points_px[end], (255, 210, 0), 2, cv2.LINE_AA)
        for index, point in enumerate(points_px):
            radius = 6 if index in (4, 8) else 4
            cv2.circle(frame, point, radius, (0, 255, 170), -1, cv2.LINE_AA)

        text = f"{detection.label}  {detection.confidence * 100:.0f}%"
        cv2.rectangle(frame, (14, 12), (330, 55), (8, 24, 34), -1)
        cv2.putText(frame, text, (25, 42), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (65, 235, 255), 2, cv2.LINE_AA)

    def close(self) -> None:
        if self.recognizer is not None:
            try:
                self.recognizer.close()
            except Exception:
                pass
