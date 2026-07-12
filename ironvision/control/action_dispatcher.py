from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable

import pyautogui

from ironvision.control.system_controller import SystemController
from ironvision.core.config import ConfigManager
from ironvision.core.models import FaceStatus, GestureDetection


class ActionDispatcher:
    def __init__(
        self,
        config: ConfigManager,
        controller: SystemController,
        status_callback: Callable[[str, bool], None] | None = None,
    ) -> None:
        self.config = config
        self.controller = controller
        self.status_callback = status_callback
        self.face_authorized = False
        self._last_action_at: dict[str, float] = {}
        self._last_label = "None"
        self._stable_count = 0
        self._latched_label: str | None = None
        self._mouse_x = 0.5
        self._mouse_y = 0.5
        self._pinch_active = False
        self._lock = threading.RLock()

    def update_face(self, status: FaceStatus) -> None:
        self.face_authorized = status.authorized

    def handle_gesture(self, detection: GestureDetection) -> None:
        if detection.label in ("None", "Unknown"):
            self._stable_count = 0
            self._last_label = detection.label
            self._latched_label = None
            return

        if self.config.get("air_mouse_enabled", False) and detection.label == "Pointing_Up":
            self._handle_air_mouse(detection)
            return

        if detection.label == self._last_label:
            self._stable_count += 1
        else:
            self._last_label = detection.label
            self._stable_count = 1

        required_frames = 1 if detection.label.startswith("Swipe_") else 3
        if self._stable_count < required_frames or detection.confidence < 0.63:
            return
        if detection.label == self._latched_label and not detection.label.startswith("Swipe_"):
            return

        mapping = self.config.get("gesture_actions", {})
        action = mapping.get(detection.label)
        if not action:
            return
        self._stable_count = 0
        if not detection.label.startswith("Swipe_"):
            self._latched_label = detection.label
        self.dispatch(action, source=f"gesture:{detection.label}")

    def dispatch(self, action: str, value=None, source: str = "ui", force: bool = False) -> tuple[bool, str]:
        with self._lock:
            if not force and source.startswith("gesture"):
                if not self.config.get("gesture_control_enabled", True):
                    return self._report(False, "Gesture control is disabled")
                if not self.config.get("controls_armed", False):
                    return self._report(False, "Controls are disarmed")

            if self.config.get("require_face_authorization", False):
                if action not in {"open_network", "open_bluetooth"} and not self.face_authorized:
                    return self._report(False, "Action blocked: face authorization required")

            if action in {"shutdown", "restart"} and not self.config.get("power_actions_enabled", False):
                return self._report(False, "Power actions are disabled in Settings")

            cooldown = float(self.config.get("gesture_cooldown_seconds", 1.2))
            now = time.monotonic()
            last_at = self._last_action_at.get(action, 0.0)
            if source.startswith("gesture") and now - last_at < cooldown:
                return False, "Gesture cooldown"
            self._last_action_at[action] = now

        success, message = self.controller.execute(action, value)
        return self._report(success, message)

    def _handle_air_mouse(self, detection: GestureDetection) -> None:
        if not self.config.get("controls_armed", False):
            return
        index_tip = detection.metadata.get("index_tip")
        if not index_tip:
            return

        raw_x, raw_y = index_tip
        # Ignore the camera edges and map the central region to the full display.
        x = min(1.0, max(0.0, (raw_x - 0.12) / 0.76))
        y = min(1.0, max(0.0, (raw_y - 0.12) / 0.76))
        smoothing = 0.28
        self._mouse_x += (x - self._mouse_x) * smoothing
        self._mouse_y += (y - self._mouse_y) * smoothing
        screen_w, screen_h = pyautogui.size()
        pyautogui.moveTo(int(self._mouse_x * screen_w), int(self._mouse_y * screen_h), duration=0.01)

        pinch = float(detection.metadata.get("pinch_distance", math.inf)) < 0.055
        if pinch and not self._pinch_active:
            pyautogui.click()
            self._report(True, "Air mouse click")
        self._pinch_active = pinch

    def _report(self, success: bool, message: str) -> tuple[bool, str]:
        if self.status_callback:
            self.status_callback(message, success)
        return success, message
