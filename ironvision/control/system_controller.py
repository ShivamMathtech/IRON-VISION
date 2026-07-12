from __future__ import annotations

import ctypes
import os
import platform
import shlex
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Callable

import pyautogui

from ironvision.core.logger import get_logger

LOGGER = get_logger(__name__)
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.05


class SystemController:
    def __init__(self, screenshot_dir: Path) -> None:
        self.screenshot_dir = Path(screenshot_dir)
        self.screenshot_dir.mkdir(parents=True, exist_ok=True)
        self.is_windows = platform.system().lower() == "windows"

    def execute(self, action: str, value=None) -> tuple[bool, str]:
        actions: dict[str, Callable] = {
            "play_pause": lambda: self._press("playpause", "Play/Pause"),
            "stop_media": lambda: self._press("stop", "Stop media"),
            "previous_track": lambda: self._press("prevtrack", "Previous track"),
            "next_track": lambda: self._press("nexttrack", "Next track"),
            "mute": lambda: self._press("volumemute", "Mute toggled"),
            "volume_up": lambda: self._press_many("volumeup", 3, "Volume increased"),
            "volume_down": lambda: self._press_many("volumedown", 3, "Volume decreased"),
            "screenshot": self.take_screenshot,
            "show_desktop": lambda: self._hotkey(("win", "d"), "Desktop toggled"),
            "lock": self.lock,
            "sleep": self.sleep,
            "shutdown": self.shutdown,
            "restart": self.restart,
            "open_network": lambda: self.open_settings("ms-settings:network"),
            "open_bluetooth": lambda: self.open_settings("ms-settings:bluetooth"),
            "brightness_up": lambda: self.change_brightness(10),
            "brightness_down": lambda: self.change_brightness(-10),
        }
        if action == "launch_app":
            return self.launch_app(str(value or ""))
        handler = actions.get(action)
        if handler is None:
            return False, f"Unknown action: {action}"
        try:
            return handler()
        except pyautogui.FailSafeException:
            return False, "PyAutoGUI fail-safe triggered. Move the pointer away from the top-left corner."
        except Exception as exc:  # noqa: BLE001
            LOGGER.exception("Action failed: %s", action)
            return False, f"{action} failed: {exc}"

    @staticmethod
    def _press(key: str, message: str) -> tuple[bool, str]:
        pyautogui.press(key)
        return True, message

    @staticmethod
    def _press_many(key: str, presses: int, message: str) -> tuple[bool, str]:
        pyautogui.press(key, presses=presses, interval=0.04)
        return True, message

    @staticmethod
    def _hotkey(keys: tuple[str, ...], message: str) -> tuple[bool, str]:
        pyautogui.hotkey(*keys)
        return True, message

    def take_screenshot(self) -> tuple[bool, str]:
        filename = self.screenshot_dir / f"iron_vision_{datetime.now():%Y%m%d_%H%M%S}.png"
        pyautogui.screenshot(str(filename))
        return True, f"Screenshot saved: {filename.name}"

    def lock(self) -> tuple[bool, str]:
        if self.is_windows:
            ctypes.windll.user32.LockWorkStation()
            return True, "System locked"
        subprocess.Popen(["loginctl", "lock-session"])
        return True, "Lock command sent"

    def sleep(self) -> tuple[bool, str]:
        if self.is_windows:
            subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
        else:
            subprocess.Popen(["systemctl", "suspend"])
        return True, "Sleep command sent"

    def shutdown(self) -> tuple[bool, str]:
        if self.is_windows:
            subprocess.Popen(["shutdown", "/s", "/t", "0"])
        else:
            subprocess.Popen(["shutdown", "-h", "now"])
        return True, "Shutdown command sent"

    def restart(self) -> tuple[bool, str]:
        if self.is_windows:
            subprocess.Popen(["shutdown", "/r", "/t", "0"])
        else:
            subprocess.Popen(["shutdown", "-r", "now"])
        return True, "Restart command sent"

    def launch_app(self, command: str) -> tuple[bool, str]:
        command = command.strip()
        if not command:
            return False, "No application command configured"
        if self.is_windows:
            subprocess.Popen(f'start "" {command}', shell=True)
        else:
            subprocess.Popen(shlex.split(command))
        return True, f"Launched: {command}"

    def open_settings(self, uri: str) -> tuple[bool, str]:
        if self.is_windows:
            os.startfile(uri)  # type: ignore[attr-defined]
            return True, "Windows Settings opened"
        return False, "This settings shortcut is Windows-only"

    @staticmethod
    def change_brightness(delta: int) -> tuple[bool, str]:
        import screen_brightness_control as sbc

        current_values = sbc.get_brightness()
        current = int(current_values[0] if isinstance(current_values, list) else current_values)
        target = max(0, min(100, current + int(delta)))
        sbc.set_brightness(target)
        return True, f"Brightness set to {target}%"
