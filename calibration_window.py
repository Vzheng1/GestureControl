"""Custom guided calibration window with instructions outside the video."""

from __future__ import annotations

import time
import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk

from PIL import Image, ImageOps, ImageTk


@dataclass(frozen=True)
class CalibrationStep:
    key: str
    title: str
    instruction: str
    hint: str


CALIBRATION_STEPS = (
    CalibrationStep(
        "cursor_top_left",
        "Set your top-left reach",
        "Point with one index finger toward the top-left edge of your comfortable movement area.",
        "Keep your hand relaxed. This becomes the top-left corner of the screen mapping.",
    ),
    CalibrationStep(
        "cursor_bottom_right",
        "Set your bottom-right reach",
        "Point with one index finger toward the bottom-right edge of your comfortable movement area.",
        "Use a position you can reach repeatedly without stretching.",
    ),
    CalibrationStep(
        "released",
        "Show a relaxed open hand",
        "Face your palm toward the camera and keep your thumb and fingers comfortably separated.",
        "This measures the open distance used to distinguish a released hand from a pinch.",
    ),
    CalibrationStep(
        "left_pinches",
        "Show your click pinch",
        "Touch your thumb and index finger together while keeping the middle finger away.",
        "Hold the pose steadily until the capture finishes.",
    ),
)


class CalibrationWindow:
    """Large calibration wizard with an unobstructed camera preview."""

    def __init__(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            raise RuntimeError(f"Unable to create the calibration window: {error}") from error

        self.closed = False
        self.cancelled = False
        self._begin_requested = False
        self._capture_requested = False
        self._phase = "intro"
        self._photo = None

        self.root.title("GestureControl Calibration")
        self.root.configure(background="#111827")
        self.root.resizable(True, True)
        self.root.minsize(640, 560)
        self.root.protocol("WM_DELETE_WINDOW", self.cancel)
        self.root.bind("<Escape>", lambda _event: self.cancel())
        self.root.bind("q", lambda _event: self.cancel())
        self.root.bind("Q", lambda _event: self.cancel())
        self.root.bind("<space>", self._primary_action)

        header = tk.Frame(self.root, background="#111827", padx=24, pady=14)
        header.pack(side=tk.TOP, fill=tk.X)
        tk.Label(
            header,
            text="GestureControl Calibration",
            background="#111827",
            foreground="#F9FAFB",
            font=("Helvetica Neue", 18, "bold"),
            anchor="w",
        ).pack(fill=tk.X)
        tk.Label(
            header,
            text="Follow four short steps to adapt movement and pinch detection to you.",
            background="#111827",
            foreground="#CBD5E1",
            font=("Helvetica Neue", 11),
            anchor="w",
        ).pack(fill=tk.X, pady=(3, 0))

        self.video_label = tk.Label(self.root, background="#05070B", borderwidth=0)
        self.video_label.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=24)

        panel = tk.Frame(self.root, background="#F9FAFB", padx=24, pady=16)
        panel.pack(side=tk.TOP, fill=tk.X, padx=24, pady=(0, 20))
        self.step_var = tk.StringVar(value="BEFORE YOU BEGIN")
        tk.Label(
            panel,
            textvariable=self.step_var,
            background="#F9FAFB",
            foreground="#4F46E5",
            font=("Helvetica Neue", 10, "bold"),
            anchor="w",
        ).pack(fill=tk.X)
        self.title_var = tk.StringVar(value="Keep your hand visible in the camera")
        tk.Label(
            panel,
            textvariable=self.title_var,
            background="#F9FAFB",
            foreground="#111827",
            font=("Helvetica Neue", 16, "bold"),
            anchor="w",
        ).pack(fill=tk.X, pady=(5, 2))
        self.instruction_var = tk.StringVar(
            value="The video stays clear while each instruction appears here underneath it."
        )
        tk.Label(
            panel,
            textvariable=self.instruction_var,
            background="#F9FAFB",
            foreground="#374151",
            font=("Helvetica Neue", 11),
            anchor="w",
            justify=tk.LEFT,
            wraplength=720,
        ).pack(fill=tk.X)
        self.hint_var = tk.StringVar(
            value="You will set two pointing positions, show an open hand, and show a pinch."
        )
        tk.Label(
            panel,
            textvariable=self.hint_var,
            background="#F9FAFB",
            foreground="#6B7280",
            font=("Helvetica Neue", 10),
            anchor="w",
            justify=tk.LEFT,
            wraplength=720,
        ).pack(fill=tk.X, pady=(5, 10))

        self.progress = ttk.Progressbar(panel, maximum=100, mode="determinate")
        self.progress.pack(fill=tk.X)
        self.status_var = tk.StringVar(value="This takes about one minute.")
        tk.Label(
            panel,
            textvariable=self.status_var,
            background="#F9FAFB",
            foreground="#4B5563",
            font=("Helvetica Neue", 10),
            anchor="w",
        ).pack(fill=tk.X, pady=(5, 12))

        actions = tk.Frame(panel, background="#F9FAFB")
        actions.pack(fill=tk.X)
        self.cancel_button = tk.Button(
            actions,
            text="Cancel",
            command=self.cancel,
            relief=tk.FLAT,
            padx=18,
            pady=8,
            background="#E5E7EB",
            activebackground="#D1D5DB",
            foreground="#111827",
            font=("Helvetica Neue", 11, "bold"),
        )
        self.cancel_button.pack(side=tk.LEFT)
        self.primary_button = tk.Button(
            actions,
            text="Begin calibration",
            command=self._primary_action,
            relief=tk.FLAT,
            padx=18,
            pady=8,
            background="#4F46E5",
            activebackground="#4338CA",
            foreground="#FFFFFF",
            activeforeground="#FFFFFF",
            font=("Helvetica Neue", 11, "bold"),
        )
        self.primary_button.pack(side=tk.RIGHT)

        self.root.update_idletasks()
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        width, height = 820, min(760, screen_height - 80)
        x = max(20, (screen_width - width) // 2)
        y = max(20, (screen_height - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.update()

    def _primary_action(self, _event=None) -> None:
        if self.closed:
            return
        if self._phase == "intro":
            self._begin_requested = True
        elif self._phase == "stage" and self.primary_button.cget("state") != tk.DISABLED:
            self._capture_requested = True
        elif self._phase == "result":
            self.close()

    def consume_begin_request(self) -> bool:
        requested = self._begin_requested
        self._begin_requested = False
        return requested

    def consume_capture_request(self) -> bool:
        requested = self._capture_requested
        self._capture_requested = False
        return requested

    def _set_video(self, frame) -> None:
        self.root.update_idletasks()
        width = max(1, self.video_label.winfo_width())
        height = max(1, self.video_label.winfo_height())
        if width <= 1 or height <= 1:
            width, height = 760, 428
        source = Image.fromarray(frame[:, :, ::-1].copy())
        fitted = ImageOps.contain(source, (width, height), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (width, height), "#05070B")
        offset = ((width - fitted.width) // 2, (height - fitted.height) // 2)
        canvas.paste(fitted, offset)
        self._photo = ImageTk.PhotoImage(canvas)
        self.video_label.configure(image=self._photo)

    def update_intro(self, frame) -> None:
        if self.closed:
            return
        try:
            self._phase = "intro"
            self._set_video(frame)
            self.root.update()
        except tk.TclError:
            self.closed = True
            self.cancelled = True

    def update_stage(
        self,
        frame,
        *,
        step_index: int,
        step: CalibrationStep,
        collecting: bool,
        progress: float,
        hand_ready: bool,
    ) -> None:
        if self.closed:
            return
        try:
            self._phase = "stage"
            self._set_video(frame)
            self.step_var.set(f"STEP {step_index + 1} OF {len(CALIBRATION_STEPS)}")
            self.title_var.set(step.title)
            self.instruction_var.set(step.instruction)
            self.hint_var.set(step.hint)
            self.progress["value"] = max(0, min(100, progress * 100))
            if collecting:
                self.status_var.set(f"Capturing samples… {progress:.0%}")
                self.primary_button.configure(text="Capturing…", state=tk.DISABLED)
            elif hand_ready:
                self.status_var.set("Hold the pose steady, then capture. Space also works.")
                self.primary_button.configure(text="Capture this pose", state=tk.NORMAL)
            else:
                self.status_var.set("Show one hand clearly in the camera to continue.")
                self.primary_button.configure(text="Waiting for hand…", state=tk.DISABLED)
            self.root.update()
        except tk.TclError:
            self.closed = True
            self.cancelled = True

    def show_result(self, success: bool, message: str) -> None:
        if self.closed:
            return
        self._phase = "result"
        self.step_var.set("CALIBRATION COMPLETE" if success else "CALIBRATION NOT SAVED")
        self.title_var.set("You are ready to use GestureControl" if success else "Please try again")
        self.instruction_var.set(message)
        self.hint_var.set(
            "Run python main.py to start gesture control."
            if success else "Check the camera view and repeat each pose more distinctly."
        )
        self.progress["value"] = 100 if success else 0
        self.status_var.set("Settings were saved locally." if success else "Existing settings were not replaced.")
        self.primary_button.configure(text="Done", state=tk.NORMAL)
        self.cancel_button.pack_forget()
        try:
            self.root.update()
        except tk.TclError:
            self.closed = True

    def wait_until_closed(self) -> None:
        while not self.closed:
            try:
                self.root.update()
                time.sleep(0.02)
            except tk.TclError:
                self.closed = True

    def cancel(self) -> None:
        self.cancelled = True
        self.close()

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        try:
            self.root.destroy()
        except tk.TclError:
            pass
