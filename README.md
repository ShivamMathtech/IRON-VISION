# IRON VISION

A Windows-focused desktop control center that uses computer vision, face verification, hand gestures, voice/text commands, and system automation to control a laptop through a futuristic local UI.

## Included working modules

- **Live webcam pipeline** with hand landmarks and gesture classification.
- **Gesture laptop control** for media, volume, screenshots, desktop view, and track navigation.
- **Air mouse** using the index finger, with thumb–index pinch clicking.
- **Face enrollment and verification** using OpenCV YuNet + SFace models.
- **System control** for lock, sleep, shutdown, restart, screenshots, brightness, and media keys.
- **Application launcher** for VS Code, Chrome, Notepad, Calculator, and File Explorer.
- **Command assistant** supporting typed commands and microphone commands.
- **System monitoring** for CPU, RAM, disk, battery, and network throughput.
- **Safety controls** including disarmed-by-default gestures, optional face authorization, cooldowns, and disabled-by-default power actions.

## Supported setup

- Windows 10 or Windows 11
- Python **3.11 or 3.12**
- Integrated or USB webcam
- Internet is needed only for dependency installation and online speech recognition. The included CV models run locally.

> Python 3.13 is intentionally blocked because MediaPipe compatibility may vary.

## One-click Windows installation

1. Extract the ZIP.
2. Double-click `install_windows.bat`.
3. After installation, double-click `run_windows.bat`.

The installer creates `.venv`, installs dependencies, and verifies/downloads the model files if any are missing.

## Manual installation

```powershell
cd iron_vision_control
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python setup_models.py
python app.py
```

## Default gesture mappings

| Gesture | Laptop action |
|---|---|
| Open Palm | Play / Pause |
| Closed Fist | Mute / Unmute |
| Thumb Up | Volume Up |
| Thumb Down | Volume Down |
| Victory | Screenshot |
| I Love You | Show Desktop |
| Swipe Left | Previous Track |
| Swipe Right | Next Track |
| Pointing Up | Air mouse movement when enabled |
| Thumb-index pinch | Air mouse click |

## First-run workflow

1. Start the application and confirm the webcam feed appears.
2. Open **Face Control**, look directly at the camera, and click **Enroll Current Face**.
3. Optionally enable **Require face authorization for actions**.
4. Open **Gesture Control** and enable Air Mouse if needed.
5. Click **Arm Controls** before using laptop-control gestures.
6. Keep shutdown/restart disabled unless you explicitly need them.

## Voice/text command examples

- `open Chrome`
- `open VS Code`
- `take screenshot`
- `volume up`
- `mute`
- `show desktop`
- `lock system`
- `brightness down`
- `network settings`

Microphone recognition uses the online Google speech recognition endpoint through the `SpeechRecognition` package. Typed commands remain fully available without it.

## Safety behavior

- Gesture actions are **disarmed by default**.
- Shutdown and restart are **disabled by default**.
- UI power buttons require confirmation.
- No power command is mapped to a gesture.
- PyAutoGUI fail-safe remains enabled: moving the pointer to the top-left corner stops pointer automation.
- Face embeddings remain local in `face_profile.npy`.

## Configuration

Default settings live in `config/default_config.json`. Runtime changes are stored in `config/user_config.json`.

Application launch commands can be edited under:

```json
"applications": {
  "VS Code": "code",
  "Chrome": "chrome",
  "Notepad": "notepad",
  "Calculator": "calc",
  "File Explorer": "explorer"
}
```

If Chrome or VS Code are not in the Windows PATH, replace the command with the full executable path.

## Troubleshooting

### Camera not opening

Change the camera index in **Settings** from `0` to `1`, save, and restart the app. Close other applications that may be using the webcam.

### MediaPipe installation fails

Use Python 3.11 or 3.12. Delete `.venv` and run `install_windows.bat` again.

### Face authorization never succeeds

Re-enroll in good lighting while facing the camera. The default cosine threshold is `0.42`; use a slightly lower value only after testing carefully.

### Brightness control fails

Some external displays and laptop drivers do not expose software brightness control. Windows media and keyboard controls still work.

### Voice command fails

Check the selected Windows microphone, internet connection, and microphone privacy permission. Typed commands do not need microphone access.

## Development checks

```powershell
pip install -r requirements-dev.txt
pytest
python -m compileall app.py ironvision
```

## Project structure

```text
iron_vision_control/
├── app.py
├── setup_models.py
├── install_windows.bat
├── run_windows.bat
├── config/
├── models/
├── screenshots/
├── tests/
└── ironvision/
    ├── core/
    ├── vision/
    ├── control/
    ├── monitoring/
    └── ui/
```

## Important limitation

This is a functional local prototype, not an operating-system security boundary. Face verification should not replace Windows Hello, a password, or enterprise endpoint security.
