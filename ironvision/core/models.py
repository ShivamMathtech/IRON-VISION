from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class GestureDetection:
    label: str = "None"
    confidence: float = 0.0
    landmarks: list[tuple[float, float, float]] = field(default_factory=list)
    handedness: str = "Unknown"
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class FaceStatus:
    face_found: bool = False
    authorized: bool = False
    similarity: float = 0.0
    bbox: tuple[int, int, int, int] | None = None
    message: str = "No face"
