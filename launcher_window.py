"""Single-entry home screen for calibration and gesture control."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox


GESTURE_SUMMARY = (
    ("Move cursor", "One index finger"),
    ("Normal click", "Quick thumb-index pinch"),
    ("Right-click", "Hold the pinch for 0.7 seconds"),
    ("Vertical scroll", "Two fingers move up or down"),
    ("Switch workspace", "Three-finger horizontal swipe"),
)


class LauncherWindow:
    """Home screen that gates gesture control on successful calibration."""

    def __init__(self, calibrated: bool) -> None:
        self.choice = "exit"
        self.calibrated = calibrated
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            raise RuntimeError(f"Unable to create the GestureControl menu: {error}") from error

        self.root.title("GestureControl")
        self.root.configure(background="#111827")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._confirm_exit)

        header = tk.Frame(self.root, background="#111827", padx=30, pady=24)
        header.pack(fill=tk.X)
        tk.Label(
            header, text="GestureControl", background="#111827", foreground="#F9FAFB",
            font=("Helvetica Neue", 24, "bold"), anchor="w",
        ).pack(fill=tk.X)
        tk.Label(
            header,
            text="Use five webcam gestures to navigate your Mac without touching the trackpad.",
            background="#111827", foreground="#CBD5E1", font=("Helvetica Neue", 12),
            anchor="w", justify=tk.LEFT, wraplength=650,
        ).pack(fill=tk.X, pady=(5, 0))

        content = tk.Frame(self.root, background="#F9FAFB", padx=28, pady=22)
        content.pack(fill=tk.BOTH, expand=True, padx=24, pady=(0, 24))

        status_color = "#047857" if calibrated else "#B45309"
        status_bg = "#D1FAE5" if calibrated else "#FEF3C7"
        status_text = (
            "✓ Calibration is ready on this device."
            if calibrated else
            "Calibration required: complete setup before starting gesture control."
        )
        tk.Label(
            content, text=status_text, background=status_bg, foreground=status_color,
            font=("Helvetica Neue", 11, "bold"), anchor="w", padx=12, pady=9,
        ).pack(fill=tk.X)

        tk.Label(
            content, text="Supported gestures", background="#F9FAFB", foreground="#111827",
            font=("Helvetica Neue", 15, "bold"), anchor="w",
        ).pack(fill=tk.X, pady=(18, 8))
        for index, (action, gesture) in enumerate(GESTURE_SUMMARY, start=1):
            row = tk.Frame(content, background="#F9FAFB", pady=3)
            row.pack(fill=tk.X)
            tk.Label(
                row, text=str(index), width=2, background="#E0E7FF", foreground="#4F46E5",
                font=("Helvetica Neue", 10, "bold"),
            ).pack(side=tk.LEFT)
            tk.Label(
                row, text=action, width=18, background="#F9FAFB", foreground="#111827",
                font=("Helvetica Neue", 11, "bold"), anchor="w", padx=9,
            ).pack(side=tk.LEFT)
            tk.Label(
                row, text=gesture, background="#F9FAFB", foreground="#4B5563",
                font=("Helvetica Neue", 11), anchor="w",
            ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        tk.Label(
            content,
            text="Camera processing stays local. Open palm activates control; a fist or lost tracking deactivates it.",
            background="#F9FAFB", foreground="#6B7280", font=("Helvetica Neue", 10),
            anchor="w", justify=tk.LEFT, wraplength=650,
        ).pack(fill=tk.X, pady=(15, 14))

        actions = tk.Frame(content, background="#F9FAFB")
        actions.pack(fill=tk.X)
        self.start_button = tk.Button(
            actions, text="Start gesture control", command=lambda: self._select("start"),
            default=tk.ACTIVE, padx=18, pady=9, relief=tk.RAISED,
            background="#E0E7FF", activebackground="#C7D2FE",
            foreground="#111827", activeforeground="#111827",
            disabledforeground="#9CA3AF", highlightbackground="#4F46E5",
            font=("Helvetica Neue", 11, "bold"),
            state=tk.NORMAL if calibrated else tk.DISABLED,
        )
        self.start_button.pack(side=tk.RIGHT)
        tk.Button(
            actions, text="Calibrate", command=lambda: self._select("calibrate"),
            padx=18, pady=9, relief=tk.RAISED, background="#F3F4F6",
            activebackground="#E5E7EB", foreground="#111827",
            font=("Helvetica Neue", 11, "bold"),
        ).pack(side=tk.RIGHT, padx=(0, 8))
        tk.Button(
            actions, text="Quit", command=self._confirm_exit, padx=14, pady=9,
            relief=tk.FLAT, background="#F9FAFB", activebackground="#E5E7EB",
            foreground="#4B5563", font=("Helvetica Neue", 11),
        ).pack(side=tk.RIGHT, padx=(0, 8))

        self.root.update_idletasks()
        width, height = 720, 585
        x = max(20, (self.root.winfo_screenwidth() - width) // 2)
        y = max(20, (self.root.winfo_screenheight() - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _select(self, choice: str) -> None:
        if choice == "start" and not self.calibrated:
            return
        self.choice = choice
        self.root.destroy()

    def _confirm_exit(self) -> None:
        if messagebox.askyesno(
            "Quit GestureControl?", "Close GestureControl?", parent=self.root,
            icon=messagebox.WARNING,
        ):
            self._select("exit")

    def run(self) -> str:
        self.root.mainloop()
        return self.choice


def show_launcher(calibrated: bool) -> str:
    return LauncherWindow(calibrated).run()
