from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from threading import RLock
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "config" / "default_config.json"
USER_CONFIG = ROOT / "config" / "user_config.json"


class ConfigManager:
    def __init__(self) -> None:
        self._lock = RLock()
        self._data = self._load()

    def _load(self) -> dict[str, Any]:
        defaults = json.loads(DEFAULT_CONFIG.read_text(encoding="utf-8"))
        if USER_CONFIG.exists():
            try:
                override = json.loads(USER_CONFIG.read_text(encoding="utf-8"))
                return self._deep_merge(defaults, override)
            except (OSError, json.JSONDecodeError):
                return defaults
        return defaults

    @staticmethod
    def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
        result = deepcopy(base)
        for key, value in override.items():
            if isinstance(value, dict) and isinstance(result.get(key), dict):
                result[key] = ConfigManager._deep_merge(result[key], value)
            else:
                result[key] = value
        return result

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return self._data.get(key, default)

    def set(self, key: str, value: Any, persist: bool = True) -> None:
        with self._lock:
            self._data[key] = value
            if persist:
                self.save()

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return deepcopy(self._data)

    def save(self) -> None:
        USER_CONFIG.parent.mkdir(parents=True, exist_ok=True)
        USER_CONFIG.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
