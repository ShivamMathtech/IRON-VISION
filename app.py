from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> int:
    if sys.version_info >= (3, 13):
        print("Python 3.13 detected. Use Python 3.11 or 3.12 for MediaPipe compatibility.")
        return 2

    from ironvision.ui.main_window import IronVisionApp

    app = IronVisionApp()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
