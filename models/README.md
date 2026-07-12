# Model directory

`install_windows.bat` or `python setup_models.py` downloads:

- `gesture_recognizer.task` — MediaPipe gesture recognizer
- `face_detection_yunet_2023mar.onnx` — OpenCV YuNet face detector
- `face_recognition_sface_2021dec.onnx` — OpenCV SFace recognizer

These binary model files are intentionally fetched during installation so the source package remains manageable.
