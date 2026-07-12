from __future__ import annotations

import hashlib
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / "models"
MODELS.mkdir(exist_ok=True)

FILES = {
    "gesture_recognizer.task": {
        "url": "https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task",
        "minimum_bytes": 1_000_000,
    },
    "face_detection_yunet_2023mar.onnx": {
        "url": "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
        "minimum_bytes": 100_000,
    },
    "face_recognition_sface_2021dec.onnx": {
        "url": "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
        "minimum_bytes": 10_000_000,
    },
}


def valid_file(path: Path, minimum_bytes: int) -> bool:
    if not path.exists() or path.stat().st_size < minimum_bytes:
        return False
    head = path.read_bytes()[:200].lower()
    return b"git-lfs" not in head and b"<html" not in head


def download(name: str, url: str, minimum_bytes: int) -> None:
    target = MODELS / name
    if valid_file(target, minimum_bytes):
        print(f"[OK] {name} already exists ({target.stat().st_size:,} bytes)")
        return

    partial = target.with_name(target.name + ".part")
    partial.unlink(missing_ok=True)
    print(f"[GET] {name}")
    try:
        with requests.get(url, stream=True, timeout=(15, 120), allow_redirects=True) as response:
            response.raise_for_status()
            with partial.open("wb") as handle:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        handle.write(chunk)
        if not valid_file(partial, minimum_bytes):
            raise RuntimeError(f"Downloaded file is incomplete or invalid ({partial.stat().st_size:,} bytes)")
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)

    with target.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()[:12]
    print(f"[OK] {name}: {target.stat().st_size:,} bytes, sha256={digest}...")


def main() -> int:
    failures = []
    for name, metadata in FILES.items():
        try:
            download(name, metadata["url"], int(metadata["minimum_bytes"]))
        except Exception as exc:  # noqa: BLE001
            failures.append((name, str(exc)))
            print(f"[ERROR] {name}: {exc}")

    if failures:
        print("\nSome models could not be downloaded. Re-run this script with internet access.")
        return 1
    print("\nAll computer-vision models are ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
