from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from ironvision.core.logger import get_logger
from ironvision.core.models import FaceStatus

LOGGER = get_logger(__name__)


class FaceAuthenticator:
    def __init__(
        self,
        detector_model: Path,
        recognizer_model: Path,
        profile_path: Path,
        metadata_path: Path,
        similarity_threshold: float = 0.42,
    ) -> None:
        self.detector_model = Path(detector_model)
        self.recognizer_model = Path(recognizer_model)
        self.profile_path = Path(profile_path)
        self.metadata_path = Path(metadata_path)
        self.similarity_threshold = float(similarity_threshold)
        self.detector = None
        self.recognizer = None
        self.profile_embedding: np.ndarray | None = None
        self.profile_name = "Authorized User"
        self._load_models()
        self._load_profile()

    @property
    def ready(self) -> bool:
        return self.detector is not None and self.recognizer is not None

    @property
    def enrolled(self) -> bool:
        return self.profile_embedding is not None

    def _load_models(self) -> None:
        if not self.detector_model.exists() or not self.recognizer_model.exists():
            LOGGER.warning("Face models are missing")
            return
        try:
            self.detector = cv2.FaceDetectorYN.create(
                str(self.detector_model), "", (320, 320), 0.85, 0.3, 5000
            )
            self.recognizer = cv2.FaceRecognizerSF.create(str(self.recognizer_model), "")
            LOGGER.info("Face authentication models loaded")
        except Exception as exc:  # noqa: BLE001
            LOGGER.exception("Could not initialize face authentication: %s", exc)
            self.detector = None
            self.recognizer = None

    def _load_profile(self) -> None:
        if self.profile_path.exists():
            try:
                self.profile_embedding = np.load(self.profile_path).astype(np.float32)
            except Exception as exc:  # noqa: BLE001
                LOGGER.warning("Could not load face profile: %s", exc)
        if self.metadata_path.exists():
            try:
                self.profile_name = json.loads(self.metadata_path.read_text(encoding="utf-8")).get(
                    "name", self.profile_name
                )
            except Exception:
                pass

    def _detect(self, frame_bgr):
        if self.detector is None:
            return None
        height, width = frame_bgr.shape[:2]
        self.detector.setInputSize((width, height))
        _, faces = self.detector.detect(frame_bgr)
        if faces is None or len(faces) == 0:
            return None
        return max(faces, key=lambda face: float(face[2] * face[3]))

    def _feature(self, frame_bgr, face_row) -> np.ndarray | None:
        if self.recognizer is None:
            return None
        try:
            aligned = self.recognizer.alignCrop(frame_bgr, face_row)
            return self.recognizer.feature(aligned).astype(np.float32)
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("Could not extract face feature: %s", exc)
            return None

    def enroll(self, frame_bgr, name: str) -> tuple[bool, str]:
        if not self.ready:
            return False, "Face models are unavailable. Run setup_models.py."
        face = self._detect(frame_bgr)
        if face is None:
            return False, "No clear face detected. Look at the camera and try again."
        feature = self._feature(frame_bgr, face)
        if feature is None:
            return False, "Could not create face profile."
        self.profile_embedding = feature
        self.profile_name = name.strip() or "Authorized User"
        np.save(self.profile_path, feature)
        self.metadata_path.write_text(
            json.dumps({"name": self.profile_name}, indent=2), encoding="utf-8"
        )
        return True, f"Face profile enrolled for {self.profile_name}."

    def verify(self, frame_bgr) -> FaceStatus:
        if not self.ready:
            return FaceStatus(message="Face models unavailable")
        face = self._detect(frame_bgr)
        if face is None:
            return FaceStatus(message="No face detected")

        x, y, w, h = [int(v) for v in face[:4]]
        bbox = (x, y, w, h)
        if self.profile_embedding is None:
            return FaceStatus(face_found=True, bbox=bbox, message="No enrolled profile")

        feature = self._feature(frame_bgr, face)
        if feature is None:
            return FaceStatus(face_found=True, bbox=bbox, message="Face feature error")

        similarity = float(
            self.recognizer.match(
                self.profile_embedding,
                feature,
                cv2.FaceRecognizerSF_FR_COSINE,
            )
        )
        authorized = similarity >= self.similarity_threshold
        message = "AUTHORIZED" if authorized else "UNAUTHORIZED"
        return FaceStatus(
            face_found=True,
            authorized=authorized,
            similarity=similarity,
            bbox=bbox,
            message=message,
        )

    @staticmethod
    def draw(frame_bgr, status: FaceStatus) -> None:
        if status.bbox is None:
            return
        x, y, w, h = status.bbox
        color = (50, 230, 120) if status.authorized else (50, 80, 255)
        cv2.rectangle(frame_bgr, (x, y), (x + w, y + h), color, 2)
        label = f"{status.message} {status.similarity:.2f}" if status.similarity else status.message
        cv2.putText(
            frame_bgr,
            label,
            (x, max(25, y - 10)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            color,
            2,
            cv2.LINE_AA,
        )
