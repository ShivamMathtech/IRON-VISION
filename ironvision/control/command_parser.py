from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(slots=True)
class ParsedCommand:
    action: str | None
    value: str | None = None
    requires_confirmation: bool = False
    message: str = ""


class CommandParser:
    APP_ALIASES = {
        "visual studio code": "VS Code",
        "vs code": "VS Code",
        "vscode": "VS Code",
        "chrome": "Chrome",
        "browser": "Chrome",
        "notepad": "Notepad",
        "calculator": "Calculator",
        "file explorer": "File Explorer",
        "explorer": "File Explorer",
    }

    def parse(self, text: str) -> ParsedCommand:
        normalized = re.sub(r"[^a-z0-9 ]+", " ", text.lower()).strip()
        normalized = re.sub(r"\s+", " ", normalized)
        if not normalized:
            return ParsedCommand(None, message="Enter a command")

        if any(term in normalized for term in ("shutdown", "shut down", "power off")):
            return ParsedCommand("shutdown", requires_confirmation=True, message="Shutdown requested")
        if any(term in normalized for term in ("restart", "reboot")):
            return ParsedCommand("restart", requires_confirmation=True, message="Restart requested")
        if "sleep" in normalized:
            return ParsedCommand("sleep", requires_confirmation=True, message="Sleep requested")
        if "lock" in normalized:
            return ParsedCommand("lock", message="Lock requested")
        if "screenshot" in normalized or "screen shot" in normalized:
            return ParsedCommand("screenshot", message="Screenshot requested")
        if "show desktop" in normalized or "hide windows" in normalized:
            return ParsedCommand("show_desktop", message="Desktop requested")
        if any(term in normalized for term in ("volume up", "increase volume", "louder")):
            return ParsedCommand("volume_up", message="Volume up requested")
        if any(term in normalized for term in ("volume down", "decrease volume", "quieter")):
            return ParsedCommand("volume_down", message="Volume down requested")
        if "mute" in normalized or "unmute" in normalized:
            return ParsedCommand("mute", message="Mute toggle requested")
        if any(term in normalized for term in ("play", "pause", "resume")):
            return ParsedCommand("play_pause", message="Media toggle requested")
        if "next" in normalized and any(term in normalized for term in ("song", "track", "media")):
            return ParsedCommand("next_track", message="Next track requested")
        if any(term in normalized for term in ("previous song", "previous track", "last song")):
            return ParsedCommand("previous_track", message="Previous track requested")
        if "brightness up" in normalized or "increase brightness" in normalized:
            return ParsedCommand("brightness_up", message="Brightness up requested")
        if "brightness down" in normalized or "decrease brightness" in normalized:
            return ParsedCommand("brightness_down", message="Brightness down requested")
        if "wifi" in normalized or "network settings" in normalized:
            return ParsedCommand("open_network", message="Network settings requested")
        if "bluetooth" in normalized:
            return ParsedCommand("open_bluetooth", message="Bluetooth settings requested")

        if normalized.startswith(("open ", "launch ", "start ")):
            for alias, app_name in self.APP_ALIASES.items():
                if alias in normalized:
                    return ParsedCommand("launch_app", app_name, message=f"Launch {app_name}")

        return ParsedCommand(None, message=f"Command not recognized: {text}")
