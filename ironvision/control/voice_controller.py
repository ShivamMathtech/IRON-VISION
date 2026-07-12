from __future__ import annotations

import threading
from collections.abc import Callable

from ironvision.core.logger import get_logger

LOGGER = get_logger(__name__)


class VoiceController:
    def __init__(self) -> None:
        self._busy = threading.Lock()

    def listen_once(
        self,
        on_text: Callable[[str], None],
        on_status: Callable[[str, bool], None],
    ) -> None:
        if not self._busy.acquire(blocking=False):
            on_status("Voice listener is already active", False)
            return
        thread = threading.Thread(
            target=self._listen_worker,
            args=(on_text, on_status),
            daemon=True,
            name="IronVisionVoice",
        )
        thread.start()

    def _listen_worker(self, on_text, on_status) -> None:
        try:
            import sounddevice as sd
            import speech_recognition as sr

            sample_rate = 16_000
            duration_seconds = 5
            on_status("Listening for 5 seconds...", True)
            recording = sd.rec(
                int(duration_seconds * sample_rate),
                samplerate=sample_rate,
                channels=1,
                dtype="int16",
            )
            sd.wait()
            audio = sr.AudioData(recording.tobytes(), sample_rate, 2)
            on_status("Recognizing voice...", True)
            recognizer = sr.Recognizer()
            text = recognizer.recognize_google(audio)
            on_text(text)
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("Voice command failed: %s", exc)
            on_status(f"Voice command unavailable: {exc}", False)
        finally:
            self._busy.release()
