from __future__ import annotations

import customtkinter as ctk

from ironvision.ui import theme


class MetricCard(ctk.CTkFrame):
    def __init__(self, master, title: str, suffix: str = "%", **kwargs):
        super().__init__(master, fg_color=theme.PANEL_ALT, corner_radius=12, border_width=1, border_color=theme.BORDER, **kwargs)
        self.grid_columnconfigure(0, weight=1)
        self.title = ctk.CTkLabel(
            self,
            text=title.upper(),
            text_color=theme.MUTED,
            font=(theme.FONT, 12, "bold"),
        )
        self.title.grid(row=0, column=0, padx=12, pady=(10, 0), sticky="w")
        self.value = ctk.CTkLabel(
            self,
            text=f"0{suffix}",
            text_color=theme.CYAN,
            font=(theme.FONT, 26, "bold"),
        )
        self.value.grid(row=1, column=0, padx=12, pady=(0, 4), sticky="w")
        self.bar = ctk.CTkProgressBar(self, height=8, progress_color=theme.CYAN, fg_color="#102B38")
        self.bar.grid(row=2, column=0, padx=12, pady=(0, 12), sticky="ew")
        self.bar.set(0)
        self.suffix = suffix

    def set_value(self, value: float | None, suffix: str | None = None) -> None:
        used_suffix = self.suffix if suffix is None else suffix
        if value is None:
            self.value.configure(text="N/A")
            self.bar.set(0)
            return
        self.value.configure(text=f"{value:.0f}{used_suffix}")
        self.bar.set(max(0.0, min(1.0, value / 100)))


class StatusPill(ctk.CTkFrame):
    def __init__(self, master, label: str, **kwargs):
        super().__init__(master, fg_color=theme.PANEL_ALT, corner_radius=18, border_width=1, border_color=theme.BORDER, **kwargs)
        self.dot = ctk.CTkLabel(self, text="●", text_color=theme.GREEN, width=18)
        self.dot.pack(side="left", padx=(10, 2), pady=5)
        self.label = ctk.CTkLabel(self, text=label, text_color=theme.TEXT, font=(theme.FONT, 12, "bold"))
        self.label.pack(side="left", padx=(0, 12), pady=5)

    def set(self, text: str, ok: bool = True) -> None:
        self.dot.configure(text_color=theme.GREEN if ok else theme.RED)
        self.label.configure(text=text)


class ActionButton(ctk.CTkButton):
    def __init__(self, master, text: str, command, danger: bool = False, **kwargs):
        super().__init__(
            master,
            text=text,
            command=command,
            height=44,
            corner_radius=9,
            fg_color="#3B1720" if danger else theme.PANEL_ALT,
            hover_color="#632330" if danger else "#10384A",
            border_width=1,
            border_color=theme.RED if danger else theme.BORDER,
            text_color=theme.TEXT,
            font=(theme.FONT, 13, "bold"),
            **kwargs,
        )
