from __future__ import annotations

import queue
import threading
from datetime import datetime
from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk
import cv2
from PIL import Image

from ironvision.control.action_dispatcher import ActionDispatcher
from ironvision.control.command_parser import CommandParser
from ironvision.control.system_controller import SystemController
from ironvision.control.voice_controller import VoiceController
from ironvision.core.config import ConfigManager
from ironvision.core.models import FaceStatus, GestureDetection
from ironvision.monitoring.system_monitor import SystemMonitor
from ironvision.ui import theme
from ironvision.ui.widgets import ActionButton, MetricCard, StatusPill
from ironvision.vision.camera import CameraEngine

ROOT = Path(__file__).resolve().parents[2]


class IronVisionApp(ctk.CTk):
    def __init__(self) -> None:
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        super().__init__()

        self.config = ConfigManager()
        self.title("IRON VISION - Computer Vision Laptop Control")
        self.geometry("1500x930")
        self.minsize(1280, 780)
        self.configure(fg_color=theme.BG)
        try:
            self.iconbitmap(str(ROOT / "assets" / "iron_vision_icon.ico"))
        except Exception:
            pass
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.controller = SystemController(ROOT / "screenshots")
        self.monitor = SystemMonitor()
        self.parser = CommandParser()
        self.voice = VoiceController()
        self.dispatcher = ActionDispatcher(self.config, self.controller, self._status_from_worker)

        self._latest_frame = None
        self._frame_lock = threading.RLock()
        self._ui_events: queue.Queue[tuple[str, object]] = queue.Queue(maxsize=100)
        self._camera_image = None
        self._last_detection = GestureDetection()
        self._last_face = FaceStatus()

        self._build_layout()
        self._start_camera()
        self.after(30, self._process_ui_events)
        self.after(500, self._update_clock)
        self.after(1000, self._update_metrics)

    def _build_layout(self) -> None:
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._build_header()
        self._build_tabs()
        self._build_footer()

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, height=72, fg_color="#05111A", corner_radius=0)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(1, weight=1)

        brand = ctk.CTkFrame(header, fg_color="transparent")
        brand.grid(row=0, column=0, padx=22, pady=12, sticky="w")
        ctk.CTkLabel(
            brand,
            text="IRON VISION",
            text_color=theme.CYAN,
            font=(theme.FONT, 25, "bold"),
        ).pack(anchor="w")
        ctk.CTkLabel(
            brand,
            text="COMPUTER VISION LAPTOP CONTROL SYSTEM",
            text_color=theme.MUTED,
            font=(theme.FONT, 10, "bold"),
        ).pack(anchor="w")

        center = ctk.CTkFrame(header, fg_color="transparent")
        center.grid(row=0, column=1)
        ctk.CTkLabel(
            center,
            text="J.A.R.V.I.S. LOCAL CONTROL CORE",
            text_color=theme.TEXT,
            font=(theme.FONT_MONO, 16, "bold"),
        ).pack()
        ctk.CTkLabel(
            center,
            text="CAMERA • GESTURES • FACE AUTH • SYSTEM AUTOMATION",
            text_color=theme.CYAN_DIM,
            font=(theme.FONT, 10),
        ).pack()

        clock_frame = ctk.CTkFrame(header, fg_color="transparent")
        clock_frame.grid(row=0, column=2, padx=22, pady=12, sticky="e")
        self.clock_label = ctk.CTkLabel(
            clock_frame,
            text="--:--:--",
            text_color=theme.TEXT,
            font=(theme.FONT_MONO, 16, "bold"),
        )
        self.clock_label.pack(anchor="e")
        self.date_label = ctk.CTkLabel(clock_frame, text="", text_color=theme.MUTED, font=(theme.FONT, 11))
        self.date_label.pack(anchor="e")

    def _build_tabs(self) -> None:
        self.tabs = ctk.CTkTabview(
            self,
            fg_color=theme.BG,
            segmented_button_fg_color="#061721",
            segmented_button_selected_color=theme.CYAN_DIM,
            segmented_button_selected_hover_color=theme.CYAN_DIM,
            segmented_button_unselected_color="#061721",
            segmented_button_unselected_hover_color="#0B2A38",
            text_color=theme.TEXT,
            corner_radius=0,
        )
        self.tabs.grid(row=1, column=0, padx=12, pady=(8, 6), sticky="nsew")
        for name in ("Dashboard", "Gesture Control", "Face Control", "System Control", "AI Assistant", "Settings"):
            self.tabs.add(name)

        self._build_dashboard(self.tabs.tab("Dashboard"))
        self._build_gesture_tab(self.tabs.tab("Gesture Control"))
        self._build_face_tab(self.tabs.tab("Face Control"))
        self._build_system_tab(self.tabs.tab("System Control"))
        self._build_assistant_tab(self.tabs.tab("AI Assistant"))
        self._build_settings_tab(self.tabs.tab("Settings"))

    def _panel(self, master, title: str) -> ctk.CTkFrame:
        panel = ctk.CTkFrame(
            master,
            fg_color=theme.PANEL,
            corner_radius=12,
            border_width=1,
            border_color=theme.BORDER,
        )
        panel.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            panel,
            text=title.upper(),
            text_color=theme.CYAN,
            font=(theme.FONT, 14, "bold"),
        ).grid(row=0, column=0, padx=15, pady=(12, 8), sticky="w")
        return panel

    def _build_dashboard(self, tab) -> None:
        tab.grid_columnconfigure(0, weight=3)
        tab.grid_columnconfigure(1, weight=2)
        tab.grid_rowconfigure(0, weight=1)

        left = ctk.CTkFrame(tab, fg_color="transparent")
        left.grid(row=0, column=0, padx=(6, 6), pady=6, sticky="nsew")
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(0, weight=1)

        camera_panel = self._panel(left, "Live Vision Feed")
        camera_panel.grid(row=0, column=0, sticky="nsew")
        camera_panel.grid_rowconfigure(1, weight=1)
        self.camera_label = ctk.CTkLabel(
            camera_panel,
            text="Starting camera...",
            text_color=theme.MUTED,
            fg_color="#02070B",
            corner_radius=8,
        )
        self.camera_label.grid(row=1, column=0, padx=12, pady=(0, 10), sticky="nsew")

        feed_status = ctk.CTkFrame(camera_panel, fg_color="transparent")
        feed_status.grid(row=2, column=0, padx=12, pady=(0, 12), sticky="ew")
        feed_status.grid_columnconfigure(1, weight=1)
        self.camera_pill = StatusPill(feed_status, "CAMERA CONNECTING")
        self.camera_pill.grid(row=0, column=0, sticky="w")
        self.gesture_label = ctk.CTkLabel(
            feed_status,
            text="GESTURE: NONE",
            text_color=theme.CYAN,
            font=(theme.FONT_MONO, 13, "bold"),
        )
        self.gesture_label.grid(row=0, column=1, padx=12, sticky="e")
        self.face_label = ctk.CTkLabel(
            feed_status,
            text="FACE: NOT ENROLLED",
            text_color=theme.AMBER,
            font=(theme.FONT_MONO, 13, "bold"),
        )
        self.face_label.grid(row=0, column=2, padx=(12, 0), sticky="e")

        mappings = self._panel(left, "Active Gesture Shortcuts")
        mappings.grid(row=1, column=0, pady=(10, 0), sticky="ew")
        mapping_text = (
            "Open Palm → Play/Pause     Closed Fist → Mute     Thumb Up/Down → Volume\n"
            "Victory → Screenshot       I Love You → Desktop    Swipe → Previous/Next"
        )
        ctk.CTkLabel(
            mappings,
            text=mapping_text,
            justify="left",
            text_color=theme.TEXT,
            font=(theme.FONT_MONO, 12),
        ).grid(row=1, column=0, padx=15, pady=(0, 13), sticky="w")

        right = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        right.grid(row=0, column=1, padx=(6, 6), pady=6, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)

        status_panel = self._panel(right, "System Monitor")
        status_panel.grid(row=0, column=0, sticky="ew")
        metrics = ctk.CTkFrame(status_panel, fg_color="transparent")
        metrics.grid(row=1, column=0, padx=10, pady=(0, 12), sticky="ew")
        for column in range(2):
            metrics.grid_columnconfigure(column, weight=1)
        self.cpu_card = MetricCard(metrics, "CPU")
        self.cpu_card.grid(row=0, column=0, padx=5, pady=5, sticky="ew")
        self.ram_card = MetricCard(metrics, "RAM")
        self.ram_card.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        self.disk_card = MetricCard(metrics, "Disk")
        self.disk_card.grid(row=1, column=0, padx=5, pady=5, sticky="ew")
        self.battery_card = MetricCard(metrics, "Battery")
        self.battery_card.grid(row=1, column=1, padx=5, pady=5, sticky="ew")
        self.network_label = ctk.CTkLabel(
            status_panel,
            text="NETWORK: --",
            text_color=theme.MUTED,
            font=(theme.FONT_MONO, 11),
        )
        self.network_label.grid(row=2, column=0, padx=15, pady=(0, 12), sticky="w")

        control_panel = self._panel(right, "Control Core")
        control_panel.grid(row=1, column=0, pady=(10, 0), sticky="ew")
        control_grid = ctk.CTkFrame(control_panel, fg_color="transparent")
        control_grid.grid(row=1, column=0, padx=12, pady=(0, 12), sticky="ew")
        for column in (0, 1):
            control_grid.grid_columnconfigure(column, weight=1)
        self.arm_button = ActionButton(control_grid, "ARM CONTROLS", self._toggle_arm)
        self.arm_button.grid(row=0, column=0, padx=5, pady=5, sticky="ew")
        if self.config.get("controls_armed", False):
            self.arm_button.configure(
                text="DISARM CONTROLS",
                fg_color="#0D4B37",
                border_color=theme.GREEN,
            )
        ActionButton(control_grid, "TAKE SCREENSHOT", lambda: self._run_action("screenshot")).grid(
            row=0, column=1, padx=5, pady=5, sticky="ew"
        )
        ActionButton(control_grid, "LOCK SYSTEM", lambda: self._run_action("lock")).grid(
            row=1, column=0, padx=5, pady=5, sticky="ew"
        )
        ActionButton(control_grid, "SHOW DESKTOP", lambda: self._run_action("show_desktop")).grid(
            row=1, column=1, padx=5, pady=5, sticky="ew"
        )
        ActionButton(control_grid, "NETWORK SETTINGS", lambda: self._run_action("open_network")).grid(
            row=2, column=0, padx=5, pady=5, sticky="ew"
        )
        ActionButton(control_grid, "BLUETOOTH SETTINGS", lambda: self._run_action("open_bluetooth")).grid(
            row=2, column=1, padx=5, pady=5, sticky="ew"
        )

        apps_panel = self._panel(right, "Application Launcher")
        apps_panel.grid(row=2, column=0, pady=(10, 0), sticky="ew")
        apps_frame = ctk.CTkFrame(apps_panel, fg_color="transparent")
        apps_frame.grid(row=1, column=0, padx=12, pady=(0, 12), sticky="ew")
        for column in (0, 1):
            apps_frame.grid_columnconfigure(column, weight=1)
        for index, app_name in enumerate(self.config.get("applications", {}).keys()):
            ActionButton(apps_frame, app_name, lambda name=app_name: self._launch_named_app(name)).grid(
                row=index // 2, column=index % 2, padx=5, pady=5, sticky="ew"
            )

    def _build_gesture_tab(self, tab) -> None:
        tab.grid_columnconfigure(0, weight=2)
        tab.grid_columnconfigure(1, weight=1)
        tab.grid_rowconfigure(0, weight=1)

        map_panel = self._panel(tab, "Gesture Action Matrix")
        map_panel.grid(row=0, column=0, padx=(6, 6), pady=6, sticky="nsew")
        mappings = self.config.get("gesture_actions", {})
        for row, (gesture, action) in enumerate(mappings.items(), start=1):
            item = ctk.CTkFrame(map_panel, fg_color=theme.PANEL_ALT, corner_radius=8)
            item.grid(row=row, column=0, padx=14, pady=5, sticky="ew")
            item.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(item, text=gesture, text_color=theme.CYAN, font=(theme.FONT_MONO, 13, "bold")).grid(
                row=0, column=0, padx=12, pady=10, sticky="w"
            )
            ctk.CTkLabel(item, text=action.replace("_", " ").title(), text_color=theme.TEXT).grid(
                row=0, column=1, padx=12, pady=10, sticky="e"
            )

        option_panel = self._panel(tab, "Gesture Safety & Air Mouse")
        option_panel.grid(row=0, column=1, padx=(6, 6), pady=6, sticky="nsew")
        self.gesture_enabled_switch = ctk.CTkSwitch(
            option_panel,
            text="Enable gesture recognition actions",
            command=self._sync_switches,
            progress_color=theme.CYAN_DIM,
        )
        self.gesture_enabled_switch.grid(row=1, column=0, padx=16, pady=12, sticky="w")
        self.air_mouse_switch = ctk.CTkSwitch(
            option_panel,
            text="Enable air mouse",
            command=self._sync_switches,
            progress_color=theme.CYAN_DIM,
        )
        self.air_mouse_switch.grid(row=2, column=0, padx=16, pady=12, sticky="w")
        ctk.CTkLabel(
            option_panel,
            text=(
                "Air mouse: hold one pointing finger to move the pointer.\n"
                "Pinch thumb and index finger to click.\n\n"
                "Controls must be armed before any gesture can operate the laptop."
            ),
            justify="left",
            wraplength=360,
            text_color=theme.MUTED,
        ).grid(row=3, column=0, padx=16, pady=15, sticky="nw")
        ActionButton(option_panel, "ARM / DISARM", self._toggle_arm).grid(
            row=4, column=0, padx=16, pady=10, sticky="ew"
        )
        if self.config.get("gesture_control_enabled", True):
            self.gesture_enabled_switch.select()
        if self.config.get("air_mouse_enabled", False):
            self.air_mouse_switch.select()

    def _build_face_tab(self, tab) -> None:
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_columnconfigure(1, weight=1)
        tab.grid_rowconfigure(0, weight=1)

        enroll = self._panel(tab, "Face Enrollment")
        enroll.grid(row=0, column=0, padx=6, pady=6, sticky="nsew")
        ctk.CTkLabel(
            enroll,
            text="Create a local biometric profile from the current webcam frame.",
            text_color=theme.TEXT,
            wraplength=520,
            justify="left",
        ).grid(row=1, column=0, padx=18, pady=(8, 10), sticky="w")
        self.face_name_entry = ctk.CTkEntry(
            enroll,
            placeholder_text="Profile name",
            height=42,
            fg_color=theme.PANEL_ALT,
            border_color=theme.BORDER,
        )
        self.face_name_entry.grid(row=2, column=0, padx=18, pady=8, sticky="ew")
        self.face_name_entry.insert(0, self.config.get("user_name", "Authorized User"))
        ActionButton(enroll, "ENROLL CURRENT FACE", self._enroll_face).grid(
            row=3, column=0, padx=18, pady=10, sticky="ew"
        )
        ctk.CTkLabel(
            enroll,
            text=(
                "Privacy: the profile is saved only as a local numerical embedding in face_profile.npy. "
                "No cloud upload is performed by the face module."
            ),
            text_color=theme.MUTED,
            wraplength=520,
            justify="left",
        ).grid(row=4, column=0, padx=18, pady=18, sticky="w")

        verification = self._panel(tab, "Live Authorization")
        verification.grid(row=0, column=1, padx=6, pady=6, sticky="nsew")
        self.face_status_large = ctk.CTkLabel(
            verification,
            text="WAITING FOR CAMERA",
            text_color=theme.AMBER,
            font=(theme.FONT_MONO, 24, "bold"),
        )
        self.face_status_large.grid(row=1, column=0, padx=20, pady=(45, 8))
        self.face_similarity_label = ctk.CTkLabel(
            verification,
            text="Similarity: --",
            text_color=theme.TEXT,
            font=(theme.FONT, 15),
        )
        self.face_similarity_label.grid(row=2, column=0, padx=20, pady=8)
        self.face_required_switch = ctk.CTkSwitch(
            verification,
            text="Require face authorization for actions",
            command=self._sync_switches,
            progress_color=theme.CYAN_DIM,
        )
        self.face_required_switch.grid(row=3, column=0, padx=20, pady=20)
        if self.config.get("require_face_authorization", False):
            self.face_required_switch.select()

    def _build_system_tab(self, tab) -> None:
        for column in (0, 1, 2):
            tab.grid_columnconfigure(column, weight=1)
        tab.grid_rowconfigure(0, weight=1)

        media = self._panel(tab, "Media & Display")
        media.grid(row=0, column=0, padx=6, pady=6, sticky="nsew")
        actions = [
            ("PLAY / PAUSE", "play_pause"),
            ("PREVIOUS TRACK", "previous_track"),
            ("NEXT TRACK", "next_track"),
            ("MUTE / UNMUTE", "mute"),
            ("VOLUME UP", "volume_up"),
            ("VOLUME DOWN", "volume_down"),
            ("BRIGHTNESS UP", "brightness_up"),
            ("BRIGHTNESS DOWN", "brightness_down"),
        ]
        for row, (label, action) in enumerate(actions, start=1):
            ActionButton(media, label, lambda a=action: self._run_action(a)).grid(
                row=row, column=0, padx=16, pady=5, sticky="ew"
            )

        system = self._panel(tab, "Operating System")
        system.grid(row=0, column=1, padx=6, pady=6, sticky="nsew")
        ActionButton(system, "TAKE SCREENSHOT", lambda: self._run_action("screenshot")).grid(
            row=1, column=0, padx=16, pady=6, sticky="ew"
        )
        ActionButton(system, "SHOW DESKTOP", lambda: self._run_action("show_desktop")).grid(
            row=2, column=0, padx=16, pady=6, sticky="ew"
        )
        ActionButton(system, "LOCK SYSTEM", lambda: self._run_action("lock")).grid(
            row=3, column=0, padx=16, pady=6, sticky="ew"
        )
        ActionButton(system, "SLEEP", lambda: self._run_action("sleep", confirm=True)).grid(
            row=4, column=0, padx=16, pady=6, sticky="ew"
        )
        ActionButton(system, "RESTART", lambda: self._run_action("restart", confirm=True), danger=True).grid(
            row=5, column=0, padx=16, pady=6, sticky="ew"
        )
        ActionButton(system, "SHUTDOWN", lambda: self._run_action("shutdown", confirm=True), danger=True).grid(
            row=6, column=0, padx=16, pady=6, sticky="ew"
        )

        launcher = self._panel(tab, "Configured Applications")
        launcher.grid(row=0, column=2, padx=6, pady=6, sticky="nsew")
        for row, app_name in enumerate(self.config.get("applications", {}).keys(), start=1):
            ActionButton(launcher, f"OPEN {app_name.upper()}", lambda name=app_name: self._launch_named_app(name)).grid(
                row=row, column=0, padx=16, pady=6, sticky="ew"
            )

    def _build_assistant_tab(self, tab) -> None:
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(1, weight=1)

        console = self._panel(tab, "J.A.R.V.I.S. Command Console")
        console.grid(row=0, column=0, padx=6, pady=6, sticky="ew")
        input_frame = ctk.CTkFrame(console, fg_color="transparent")
        input_frame.grid(row=1, column=0, padx=15, pady=(0, 14), sticky="ew")
        input_frame.grid_columnconfigure(0, weight=1)
        self.command_entry = ctk.CTkEntry(
            input_frame,
            placeholder_text="Try: open Chrome, take screenshot, volume up, lock system...",
            height=46,
            fg_color=theme.PANEL_ALT,
            border_color=theme.BORDER,
        )
        self.command_entry.grid(row=0, column=0, padx=(0, 8), sticky="ew")
        self.command_entry.bind("<Return>", lambda _event: self._execute_command())
        ActionButton(input_frame, "EXECUTE", self._execute_command, width=120).grid(row=0, column=1, padx=4)
        ActionButton(input_frame, "MICROPHONE", self._listen_voice, width=130).grid(row=0, column=2, padx=(4, 0))

        log_panel = self._panel(tab, "Command Activity")
        log_panel.grid(row=1, column=0, padx=6, pady=6, sticky="nsew")
        log_panel.grid_rowconfigure(1, weight=1)
        self.command_log = ctk.CTkTextbox(
            log_panel,
            fg_color="#02080D",
            border_width=1,
            border_color=theme.BORDER,
            text_color=theme.TEXT,
            font=(theme.FONT_MONO, 12),
        )
        self.command_log.grid(row=1, column=0, padx=14, pady=(0, 14), sticky="nsew")
        self._append_log("IRON VISION command core initialized.")

    def _build_settings_tab(self, tab) -> None:
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_columnconfigure(1, weight=1)

        safety = self._panel(tab, "Safety Configuration")
        safety.grid(row=0, column=0, padx=6, pady=6, sticky="nsew")
        self.power_switch = ctk.CTkSwitch(
            safety,
            text="Enable shutdown and restart actions",
            command=self._sync_switches,
            progress_color=theme.RED,
        )
        self.power_switch.grid(row=1, column=0, padx=18, pady=14, sticky="w")
        if self.config.get("power_actions_enabled", False):
            self.power_switch.select()
        ctk.CTkLabel(
            safety,
            text=(
                "Power actions are disabled by default. Even when enabled, the UI asks for confirmation. "
                "No power action is assigned to a gesture in the default profile."
            ),
            text_color=theme.MUTED,
            wraplength=560,
            justify="left",
        ).grid(row=2, column=0, padx=18, pady=12, sticky="w")

        camera = self._panel(tab, "Camera & Recognition")
        camera.grid(row=0, column=1, padx=6, pady=6, sticky="nsew")
        ctk.CTkLabel(camera, text="Camera index", text_color=theme.TEXT).grid(
            row=1, column=0, padx=18, pady=(15, 4), sticky="w"
        )
        self.camera_index_entry = ctk.CTkEntry(camera, fg_color=theme.PANEL_ALT, border_color=theme.BORDER)
        self.camera_index_entry.grid(row=2, column=0, padx=18, pady=4, sticky="ew")
        self.camera_index_entry.insert(0, str(self.config.get("camera_index", 0)))
        ctk.CTkLabel(camera, text="Face similarity threshold", text_color=theme.TEXT).grid(
            row=3, column=0, padx=18, pady=(15, 4), sticky="w"
        )
        self.face_threshold_entry = ctk.CTkEntry(camera, fg_color=theme.PANEL_ALT, border_color=theme.BORDER)
        self.face_threshold_entry.grid(row=4, column=0, padx=18, pady=4, sticky="ew")
        self.face_threshold_entry.insert(0, str(self.config.get("face_similarity_threshold", 0.42)))
        ActionButton(camera, "SAVE SETTINGS", self._save_settings).grid(
            row=5, column=0, padx=18, pady=18, sticky="ew"
        )
        ctk.CTkLabel(
            camera,
            text="Restart the application after changing camera index or face threshold.",
            text_color=theme.MUTED,
            wraplength=520,
        ).grid(row=6, column=0, padx=18, pady=8, sticky="w")

    def _build_footer(self) -> None:
        footer = ctk.CTkFrame(self, height=42, fg_color="#05111A", corner_radius=0)
        footer.grid(row=2, column=0, sticky="ew")
        footer.grid_columnconfigure(1, weight=1)
        self.status_pill = StatusPill(footer, "SYSTEM INITIALIZING")
        self.status_pill.grid(row=0, column=0, padx=15, pady=7, sticky="w")
        self.footer_text = ctk.CTkLabel(
            footer,
            text="LOCAL-FIRST COMPUTER VISION CONTROL",
            text_color=theme.MUTED,
            font=(theme.FONT_MONO, 11),
        )
        self.footer_text.grid(row=0, column=1, padx=15, sticky="e")

    def _start_camera(self) -> None:
        self.camera = CameraEngine(
            camera_index=self.config.get("camera_index", 0),
            width=self.config.get("camera_width", 960),
            height=self.config.get("camera_height", 540),
            fps=self.config.get("camera_fps", 30),
            model_dir=ROOT / "models",
            face_threshold=self.config.get("face_similarity_threshold", 0.42),
        )
        self.camera.on_frame = self._on_camera_frame
        self.camera.on_gesture = self._on_gesture
        self.camera.on_face = self._on_face
        self.camera.on_error = lambda message: self._queue_event("error", message)
        self.camera.start()

    def _on_camera_frame(self, frame) -> None:
        with self._frame_lock:
            self._latest_frame = frame.copy()

    def _on_gesture(self, detection: GestureDetection) -> None:
        self.dispatcher.handle_gesture(detection)
        self._queue_event("gesture", detection)

    def _on_face(self, status: FaceStatus) -> None:
        self.dispatcher.update_face(status)
        self._queue_event("face", status)

    def _queue_event(self, event_type: str, payload: object) -> None:
        try:
            self._ui_events.put_nowait((event_type, payload))
        except queue.Full:
            try:
                self._ui_events.get_nowait()
                self._ui_events.put_nowait((event_type, payload))
            except queue.Empty:
                pass

    def _process_ui_events(self) -> None:
        with self._frame_lock:
            frame = None if self._latest_frame is None else self._latest_frame.copy()
        if frame is not None:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image = Image.fromarray(rgb)
            target_w = max(640, self.camera_label.winfo_width() - 12)
            target_h = max(360, self.camera_label.winfo_height() - 12)
            image.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)
            self._camera_image = ctk.CTkImage(light_image=image, dark_image=image, size=image.size)
            self.camera_label.configure(image=self._camera_image, text="")
            self.camera_pill.set("CAMERA LIVE", True)

        for _ in range(20):
            try:
                event_type, payload = self._ui_events.get_nowait()
            except queue.Empty:
                break
            if event_type == "gesture":
                self._update_gesture_ui(payload)
            elif event_type == "face":
                self._update_face_ui(payload)
            elif event_type == "status":
                message, ok = payload
                self._set_status(str(message), bool(ok))
            elif event_type == "voice_text":
                self.command_entry.delete(0, "end")
                self.command_entry.insert(0, str(payload))
                self._execute_command()
            elif event_type == "error":
                self.camera_pill.set("CAMERA ERROR", False)
                self._set_status(str(payload), False)

        self.after(35, self._process_ui_events)

    def _update_gesture_ui(self, payload: object) -> None:
        if not isinstance(payload, GestureDetection):
            return
        self._last_detection = payload
        confidence = f" {payload.confidence * 100:.0f}%" if payload.confidence else ""
        self.gesture_label.configure(text=f"GESTURE: {payload.label.upper()}{confidence}")

    def _update_face_ui(self, payload: object) -> None:
        if not isinstance(payload, FaceStatus):
            return
        self._last_face = payload
        if not self.camera.face.enrolled:
            self.face_label.configure(text="FACE: NOT ENROLLED", text_color=theme.AMBER)
            self.face_status_large.configure(text="NOT ENROLLED", text_color=theme.AMBER)
            self.face_similarity_label.configure(text="Enroll a profile to enable verification")
            return
        if payload.authorized:
            self.face_label.configure(text="FACE: AUTHORIZED", text_color=theme.GREEN)
            self.face_status_large.configure(text="AUTHORIZED", text_color=theme.GREEN)
        elif payload.face_found:
            self.face_label.configure(text="FACE: UNAUTHORIZED", text_color=theme.RED)
            self.face_status_large.configure(text="UNAUTHORIZED", text_color=theme.RED)
        else:
            self.face_label.configure(text="FACE: SEARCHING", text_color=theme.AMBER)
            self.face_status_large.configure(text="SEARCHING", text_color=theme.AMBER)
        self.face_similarity_label.configure(text=f"Similarity: {payload.similarity:.3f}")

    def _update_clock(self) -> None:
        now = datetime.now()
        self.clock_label.configure(text=now.strftime("%I:%M:%S %p"))
        self.date_label.configure(text=now.strftime("%A, %d %B %Y"))
        self.after(500, self._update_clock)

    def _update_metrics(self) -> None:
        try:
            metrics = self.monitor.sample()
            self.cpu_card.set_value(metrics.cpu)
            self.ram_card.set_value(metrics.memory)
            self.disk_card.set_value(metrics.disk)
            self.battery_card.set_value(metrics.battery)
            charge = "CHARGING" if metrics.charging else "BATTERY"
            self.network_label.configure(
                text=(
                    f"HOST: {metrics.hostname}   {charge}   "
                    f"DOWN {metrics.network_recv_mbps:.2f} Mbps   UP {metrics.network_sent_mbps:.2f} Mbps"
                )
            )
        except Exception as exc:  # noqa: BLE001
            self._set_status(f"System monitor error: {exc}", False)
        self.after(1000, self._update_metrics)

    def _status_from_worker(self, message: str, success: bool) -> None:
        self._queue_event("status", (message, success))

    def _set_status(self, message: str, success: bool = True) -> None:
        self.status_pill.set(message.upper(), success)
        self._append_log(message, success)

    def _append_log(self, message: str, success: bool = True) -> None:
        if not hasattr(self, "command_log"):
            return
        timestamp = datetime.now().strftime("%H:%M:%S")
        prefix = "OK" if success else "WARN"
        self.command_log.insert("end", f"[{timestamp}] [{prefix}] {message}\n")
        self.command_log.see("end")

    def _toggle_arm(self) -> None:
        armed = not bool(self.config.get("controls_armed", False))
        self.config.set("controls_armed", armed)
        self.arm_button.configure(
            text="DISARM CONTROLS" if armed else "ARM CONTROLS",
            fg_color="#0D4B37" if armed else theme.PANEL_ALT,
            border_color=theme.GREEN if armed else theme.BORDER,
        )
        self._set_status("Gesture controls armed" if armed else "Gesture controls disarmed", armed)

    def _sync_switches(self) -> None:
        if hasattr(self, "gesture_enabled_switch"):
            self.config.set("gesture_control_enabled", bool(self.gesture_enabled_switch.get()))
        if hasattr(self, "air_mouse_switch"):
            self.config.set("air_mouse_enabled", bool(self.air_mouse_switch.get()))
        if hasattr(self, "face_required_switch"):
            self.config.set("require_face_authorization", bool(self.face_required_switch.get()))
        if hasattr(self, "power_switch"):
            self.config.set("power_actions_enabled", bool(self.power_switch.get()))
        self._set_status("Settings updated", True)

    def _run_action(self, action: str, value=None, confirm: bool = False) -> None:
        if confirm:
            if not messagebox.askyesno("Confirm system action", f"Execute {action.replace('_', ' ')} now?"):
                self._set_status("Action cancelled", False)
                return
        self.dispatcher.dispatch(action, value=value, source="ui", force=True)

    def _launch_named_app(self, app_name: str) -> None:
        command = self.config.get("applications", {}).get(app_name)
        if command is None:
            self._set_status(f"Application not configured: {app_name}", False)
            return
        self._run_action("launch_app", command)

    def _enroll_face(self) -> None:
        name = self.face_name_entry.get().strip() or self.config.get("user_name", "Authorized User")
        success, message = self.camera.enroll_face(name)
        self._set_status(message, success)
        if success:
            self.face_status_large.configure(text="PROFILE ENROLLED", text_color=theme.GREEN)

    def _execute_command(self) -> None:
        text = self.command_entry.get().strip()
        if not text:
            self._set_status("Enter a command", False)
            return
        self._append_log(f"USER: {text}")
        parsed = self.parser.parse(text)
        if parsed.action is None:
            self._set_status(parsed.message, False)
            return
        if parsed.action == "launch_app":
            command = self.config.get("applications", {}).get(parsed.value or "")
            if not command:
                self._set_status(f"No launcher configured for {parsed.value}", False)
                return
            self._run_action("launch_app", command)
        else:
            self._run_action(parsed.action, confirm=parsed.requires_confirmation)
        self.command_entry.delete(0, "end")

    def _listen_voice(self) -> None:
        self.voice.listen_once(
            on_text=lambda text: self._queue_event("voice_text", text),
            on_status=lambda message, ok: self._queue_event("status", (message, ok)),
        )

    def _save_settings(self) -> None:
        try:
            camera_index = int(self.camera_index_entry.get())
            threshold = float(self.face_threshold_entry.get())
            if not 0 <= camera_index <= 20:
                raise ValueError("Camera index must be between 0 and 20")
            if not 0.1 <= threshold <= 0.95:
                raise ValueError("Face threshold must be between 0.1 and 0.95")
            self.config.set("camera_index", camera_index, persist=False)
            self.config.set("face_similarity_threshold", threshold, persist=False)
            self.config.save()
            self._set_status("Settings saved. Restart Iron Vision to apply camera changes.", True)
        except ValueError as exc:
            self._set_status(str(exc), False)

    def _on_close(self) -> None:
        try:
            self.camera.stop()
        finally:
            self.destroy()
