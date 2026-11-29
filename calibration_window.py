"""Custom guided calibration window with instructions outside the video."""

from __future__ import annotations

import time
import tkinter as tk
from dataclasses import dataclass
from tkinter import messagebox, ttk

from PIL import Image, ImageOps, ImageTk
from pose_drawings import draw_calibration_pose


@dataclass(frozen=True)
class CalibrationStep:
    key: str
    short_label: str
    title: str
    instruction: str
    hint: str
    expected_pose: str
    waiting_message: str
    capture_kind: str = "pose"


CALIBRATION_STEPS = (
    CalibrationStep(
        "cursor_top_left", "Top-left", "Set your top-left reach",
        "Point with one index finger toward the top-left edge of your comfortable movement area.",
        "Keep your hand relaxed. This becomes the top-left corner of the screen mapping.",
        "pointing", "Extend only your index finger to continue.",
    ),
    CalibrationStep(
        "cursor_bottom_right", "Bottom-right", "Set your bottom-right reach",
        "Point with one index finger toward the bottom-right edge of your comfortable movement area.",
        "Use a position you can reach repeatedly without stretching.",
        "pointing", "Extend only your index finger to continue.",
    ),
    CalibrationStep(
        "released", "Open hand", "Show a relaxed open hand",
        "Face your palm toward the camera and keep your thumb and fingers comfortably separated.",
        "This measures the open distance used to distinguish a released hand from a pinch.",
        "open_palm", "Show an open palm with all fingers extended.",
    ),
    CalibrationStep(
        "left_pinches", "Pinch", "Show your click pinch",
        "Touch your thumb and index finger together while keeping the middle finger away.",
        "Hold the pose steadily until the capture finishes.",
        "pinch", "Pinch thumb and index while keeping the middle finger away.",
    ),
    CalibrationStep(
        "left_click_test", "Left click", "Test a normal click",
        "Start with your fingers apart, then make one quick thumb–index pinch and release.",
        "A normal click is recognized when the pinch is brief and clearly released.",
        "pinch", "Keep one hand visible, then select Test this gesture.", "quick_pinch",
    ),
    CalibrationStep(
        "right_click_test", "Right click", "Test a right-click",
        "Start with your fingers apart, then hold a thumb–index pinch until the progress completes.",
        "Keep the middle finger away from the thumb while holding for about 0.7 seconds.",
        "pinch", "Keep one hand visible, then select Test this gesture.", "hold_pinch",
    ),
    CalibrationStep(
        "scroll_test", "Scroll", "Test vertical scrolling",
        "Extend your index and middle fingers, then move your hand clearly up or down.",
        "Keep the movement mostly vertical; diagonal movement will not pass the check.",
        "two_fingers", "Extend only your index and middle fingers.", "vertical_motion",
    ),
    CalibrationStep(
        "workspace_swipe_test", "Swipe", "Test workspace switching",
        "Show an open palm, then make one clear horizontal swipe left or right.",
        "Keep the movement mostly horizontal. This replaces the harder three-finger pose.",
        "open_palm", "Show an open palm before beginning the swipe.", "horizontal_motion",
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
        self._back_requested = False
        self._save_requested = False
        self._retry_requested = False
        self._phase = "intro"
        self._photo = None

        self.root.title("GestureControl Calibration")
        self.root.configure(background="#111827")
        self.root.resizable(True, True)
        self.root.minsize(700, 620)
        self.root.protocol("WM_DELETE_WINDOW", self.cancel)
        self.root.bind("<Escape>", lambda _event: self.cancel())
        self.root.bind("q", lambda _event: self.cancel())
        self.root.bind("Q", lambda _event: self.cancel())
        self.root.bind("<space>", self._primary_action)

        header = tk.Frame(self.root, background="#111827", padx=28, pady=14)
        header.pack(side=tk.TOP, fill=tk.X)
        tk.Label(
            header, text="GestureControl Calibration", background="#111827",
            foreground="#F9FAFB", font=("Helvetica Neue", 18, "bold"), anchor="w",
        ).pack(fill=tk.X)
        tk.Label(
            header, text="Eight guided checks calibrate and verify every navigation gesture.",
            background="#111827", foreground="#CBD5E1",
            font=("Helvetica Neue", 11), anchor="w",
        ).pack(fill=tk.X, pady=(3, 10))

        stepper = tk.Frame(header, background="#111827")
        stepper.pack(fill=tk.X)
        self.step_badges = []
        self.step_labels = []
        for index, step in enumerate(CALIBRATION_STEPS):
            item = tk.Frame(stepper, background="#111827")
            item.pack(side=tk.LEFT, fill=tk.X, expand=True)
            badge = tk.Label(
                item, text=str(index + 1), width=2, background="#374151",
                foreground="#D1D5DB", font=("Helvetica Neue", 10, "bold"),
            )
            badge.pack(side=tk.LEFT)
            label = tk.Label(
                item, text=step.short_label, background="#111827", foreground="#9CA3AF",
                font=("Helvetica Neue", 10, "bold"), padx=6,
            )
            label.pack(side=tk.LEFT)
            self.step_badges.append(badge)
            self.step_labels.append(label)

        self.video_label = tk.Label(self.root, background="#05070B", borderwidth=0)
        self.video_label.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=28)

        panel = tk.Frame(self.root, background="#F9FAFB", padx=26, pady=16)
        panel.pack(side=tk.TOP, fill=tk.X, padx=28, pady=(0, 20))
        meta = tk.Frame(panel, background="#F9FAFB")
        meta.pack(fill=tk.X)
        self.step_var = tk.StringVar(value="BEFORE YOU BEGIN")
        tk.Label(
            meta, textvariable=self.step_var, background="#F9FAFB", foreground="#4F46E5",
            font=("Helvetica Neue", 10, "bold"), anchor="w",
        ).pack(side=tk.LEFT)
        self.tracking_var = tk.StringVar(value="●  Waiting for camera")
        self.tracking_label = tk.Label(
            meta, textvariable=self.tracking_var, background="#F9FAFB", foreground="#6B7280",
            font=("Helvetica Neue", 10, "bold"), anchor="e",
        )
        self.tracking_label.pack(side=tk.RIGHT)

        details = tk.Frame(panel, background="#F9FAFB")
        details.pack(fill=tk.X)
        copy = tk.Frame(details, background="#F9FAFB")
        copy.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.title_var = tk.StringVar(value="See what will be calibrated")
        tk.Label(
            copy, textvariable=self.title_var, background="#F9FAFB", foreground="#111827",
            font=("Helvetica Neue", 16, "bold"), anchor="w",
        ).pack(fill=tk.X, pady=(5, 2))
        self.instruction_var = tk.StringVar(
            value="You will calibrate pointing and pinching, then test all five navigation actions."
        )
        tk.Label(
            copy, textvariable=self.instruction_var, background="#F9FAFB",
            foreground="#374151", font=("Helvetica Neue", 11), anchor="w",
            justify=tk.LEFT, wraplength=610,
        ).pack(fill=tk.X)
        self.hint_var = tk.StringVar(value="Camera frames remain on this Mac and are not saved.")
        tk.Label(
            copy, textvariable=self.hint_var, background="#F9FAFB", foreground="#6B7280",
            font=("Helvetica Neue", 10), anchor="w", justify=tk.LEFT, wraplength=610,
        ).pack(fill=tk.X, pady=(5, 10))
        self.pose_canvas = tk.Canvas(
            details, width=170, height=115, background="#EEF2FF", highlightthickness=0,
        )
        self.pose_canvas.pack(side=tk.RIGHT, padx=(18, 0), pady=(4, 8))
        draw_calibration_pose(self.pose_canvas, "overview")

        progress_meta = tk.Frame(panel, background="#F9FAFB")
        progress_meta.pack(fill=tk.X)
        self.progress_label_var = tk.StringVar(value="8 steps · About two minutes")
        tk.Label(
            progress_meta, textvariable=self.progress_label_var, background="#F9FAFB",
            foreground="#4B5563", font=("Helvetica Neue", 10, "bold"), anchor="w",
        ).pack(side=tk.LEFT)
        self.shortcut_var = tk.StringVar(value="Space: continue   Esc: cancel")
        tk.Label(
            progress_meta, textvariable=self.shortcut_var, background="#F9FAFB",
            foreground="#6B7280", font=("Helvetica Neue", 9), anchor="e",
        ).pack(side=tk.RIGHT)

        self.progress = ttk.Progressbar(panel, maximum=100, mode="determinate")
        self.progress.pack(fill=tk.X, pady=(5, 0))
        self.status_var = tk.StringVar(value="You can cancel without replacing existing settings.")
        tk.Label(
            panel, textvariable=self.status_var, background="#F9FAFB", foreground="#4B5563",
            font=("Helvetica Neue", 10), anchor="w",
        ).pack(fill=tk.X, pady=(5, 12))

        actions = tk.Frame(panel, background="#F9FAFB")
        actions.pack(fill=tk.X)
        self.primary_button = tk.Button(
            actions, text="Begin calibration", command=self._primary_action,
            default=tk.ACTIVE, relief=tk.RAISED, padx=20, pady=8,
            background="#E0E7FF", activebackground="#C7D2FE",
            foreground="#111827", activeforeground="#111827",
            disabledforeground="#9CA3AF", highlightbackground="#4F46E5",
            font=("Helvetica Neue", 11, "bold"), takefocus=True,
        )
        self.primary_button.pack(side=tk.RIGHT)
        self.back_button = tk.Button(
            actions, text="Back", command=self._back_action, relief=tk.RAISED,
            padx=16, pady=8, background="#F3F4F6", activebackground="#E5E7EB",
            foreground="#111827", disabledforeground="#9CA3AF",
            font=("Helvetica Neue", 11), takefocus=True, state=tk.DISABLED,
        )
        self.back_button.pack(side=tk.RIGHT, padx=(0, 8))
        self.cancel_button = tk.Button(
            actions, text="Cancel", command=self.cancel, relief=tk.FLAT,
            padx=16, pady=8, background="#F9FAFB", activebackground="#E5E7EB",
            foreground="#374151", font=("Helvetica Neue", 11), takefocus=True,
        )
        self.cancel_button.pack(side=tk.RIGHT, padx=(0, 8))

        self.root.update_idletasks()
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        width, height = min(920, screen_width - 80), min(780, screen_height - 80)
        x = max(20, (screen_width - width) // 2)
        y = max(20, (screen_height - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.update()

    def _set_stepper(self, active_index: int | None, completed_count: int) -> None:
        for index, (badge, label) in enumerate(zip(self.step_badges, self.step_labels)):
            if index < completed_count:
                badge.configure(background="#059669", foreground="#FFFFFF", text="✓")
                label.configure(foreground="#A7F3D0")
            elif index == active_index:
                badge.configure(background="#6366F1", foreground="#FFFFFF", text=str(index + 1))
                label.configure(foreground="#FFFFFF")
            else:
                badge.configure(background="#374151", foreground="#D1D5DB", text=str(index + 1))
                label.configure(foreground="#9CA3AF")

    def _set_tracking(self, hand_detected: bool, hand_ready: bool | None = None) -> None:
        if not hand_detected:
            self.tracking_var.set("●  No hand detected")
            self.tracking_label.configure(foreground="#DC2626")
        elif hand_ready is False:
            self.tracking_var.set("●  Adjust your pose")
            self.tracking_label.configure(foreground="#D97706")
        else:
            self.tracking_var.set("●  Hand ready")
            self.tracking_label.configure(foreground="#059669")

    def _set_primary(self, text: str, enabled: bool) -> None:
        self.primary_button.configure(
            text=text, state=tk.NORMAL if enabled else tk.DISABLED,
            foreground="#111827" if enabled else "#9CA3AF",
        )

    def _primary_action(self, _event=None) -> None:
        if self.closed or self.primary_button.cget("state") == tk.DISABLED:
            return
        if self._phase == "intro":
            self._begin_requested = True
        elif self._phase == "stage":
            self._capture_requested = True
        elif self._phase == "review":
            self._save_requested = True
        elif self._phase == "failure":
            self._retry_requested = True
        elif self._phase == "result":
            self.close()

    def _back_action(self) -> None:
        if not self.closed and self.back_button.cget("state") != tk.DISABLED:
            self._back_requested = True

    def consume_begin_request(self) -> bool:
        requested = self._begin_requested
        self._begin_requested = False
        return requested

    def consume_capture_request(self) -> bool:
        requested = self._capture_requested
        self._capture_requested = False
        return requested

    def consume_back_request(self) -> bool:
        requested = self._back_requested
        self._back_requested = False
        return requested

    def consume_save_request(self) -> bool:
        requested = self._save_requested
        self._save_requested = False
        return requested

    def consume_retry_request(self) -> bool:
        requested = self._retry_requested
        self._retry_requested = False
        return requested

    def _set_video(self, frame) -> None:
        self.root.update_idletasks()
        width = max(1, self.video_label.winfo_width())
        height = max(1, self.video_label.winfo_height())
        if width <= 1 or height <= 1:
            width, height = 860, 484
        source = Image.fromarray(frame[:, :, ::-1].copy())
        fitted = ImageOps.contain(source, (width, height), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (width, height), "#05070B")
        offset = ((width - fitted.width) // 2, (height - fitted.height) // 2)
        canvas.paste(fitted, offset)
        self._photo = ImageTk.PhotoImage(canvas)
        self.video_label.configure(image=self._photo)

    def update_intro(self, frame, hand_detected: bool) -> None:
        if self.closed:
            return
        try:
            self._phase = "intro"
            self._set_video(frame)
            draw_calibration_pose(self.pose_canvas, "overview")
            self._set_stepper(None, 0)
            self._set_tracking(hand_detected)
            self.step_var.set("BEFORE YOU BEGIN")
            self.title_var.set("See what will be calibrated")
            self.instruction_var.set(
                "You will calibrate pointing and pinching, then test all five navigation actions."
            )
            self.hint_var.set("Camera frames remain on this Mac and are not saved.")
            self.progress["value"] = 0
            self.progress_label_var.set("8 steps · About two minutes")
            self.shortcut_var.set("Space: continue   Esc: return to menu")
            self.status_var.set("You can return to the menu without replacing existing settings.")
            self.back_button.configure(state=tk.DISABLED, text="Back")
            self.cancel_button.configure(text="Back to menu", state=tk.NORMAL)
            self._set_primary("Begin calibration", True)
            self.root.update()
        except tk.TclError:
            self.closed = True
            self.cancelled = True

    def update_stage(
        self, frame, *, step_index: int, step: CalibrationStep, collecting: bool,
        progress: float, hand_detected: bool, hand_ready: bool, readiness_message: str,
    ) -> None:
        if self.closed:
            return
        try:
            self._phase = "stage"
            self._set_video(frame)
            draw_calibration_pose(self.pose_canvas, step.key)
            self._set_stepper(step_index, step_index)
            self._set_tracking(hand_detected, hand_ready)
            self.step_var.set(f"STEP {step_index + 1} OF {len(CALIBRATION_STEPS)}")
            self.title_var.set(step.title)
            self.instruction_var.set(step.instruction)
            self.hint_var.set(step.hint)
            self.progress["value"] = max(0, min(100, progress * 100))
            if step.capture_kind == "pose":
                self.progress_label_var.set(f"Sample capture: {round(progress * 30)} of 30")
            else:
                self.progress_label_var.set(f"Gesture test: {progress:.0%}")
            self.shortcut_var.set("Space: capture   Esc: return to menu")
            if collecting and hand_ready:
                if step.capture_kind == "pose":
                    self.status_var.set(f"Capturing… keep the pose steady ({progress:.0%})")
                else:
                    self.status_var.set(readiness_message)
                self._set_primary("Capturing…", False)
                self.back_button.configure(state=tk.DISABLED)
            elif collecting:
                self.status_var.set(f"Capture paused — {readiness_message}")
                self._set_primary("Capture paused", False)
                self.back_button.configure(state=tk.DISABLED)
            elif hand_ready:
                self.status_var.set("Pose recognized. Hold steady, then capture.")
                self._set_primary("Capture this pose", True)
                self.back_button.configure(state=tk.NORMAL)
            else:
                self.status_var.set(readiness_message)
                self._set_primary("Waiting for correct pose…", False)
                self.back_button.configure(state=tk.NORMAL)
            self.root.update()
        except tk.TclError:
            self.closed = True
            self.cancelled = True

    def update_review(self, frame) -> None:
        if self.closed:
            return
        try:
            self._phase = "review"
            self._set_video(frame)
            draw_calibration_pose(self.pose_canvas, "review")
            self._set_stepper(None, len(CALIBRATION_STEPS))
            self.tracking_var.set("✓  All gestures verified")
            self.tracking_label.configure(foreground="#059669")
            self.step_var.set("REVIEW")
            self.title_var.set("Save these calibration settings?")
            self.instruction_var.set(
                "All calibration samples and five navigation checks passed. Save them now or repeat the last check."
            )
            self.hint_var.set("Existing settings are not replaced until you choose Save calibration.")
            self.progress["value"] = 100
            self.progress_label_var.set(f"{len(CALIBRATION_STEPS)} of {len(CALIBRATION_STEPS)} steps complete")
            self.shortcut_var.set("Space: save   Esc: return to menu")
            self.status_var.set("Review your choice before saving.")
            self.back_button.configure(text="Redo last step", state=tk.NORMAL)
            self._set_primary("Save calibration", True)
            self.root.update()
        except tk.TclError:
            self.closed = True
            self.cancelled = True

    def show_result(self, success: bool, message: str) -> None:
        if self.closed:
            return
        if not success:
            self.show_failure(message)
            return
        self._phase = "result"
        draw_calibration_pose(self.pose_canvas, "success")
        self._set_stepper(None, len(CALIBRATION_STEPS) if success else 0)
        self.step_var.set("CALIBRATION COMPLETE" if success else "CALIBRATION NOT SAVED")
        self.title_var.set("You are ready to use GestureControl" if success else "Please try again")
        self.instruction_var.set(message)
        self.hint_var.set(
            "Run python main.py to start gesture control."
            if success else "Check the camera view and repeat each pose more distinctly."
        )
        self.progress["value"] = 100 if success else 0
        self.progress_label_var.set("Settings saved" if success else "No settings changed")
        self.shortcut_var.set("Esc: close")
        self.status_var.set("Settings were saved locally." if success else "Existing settings were not replaced.")
        self.tracking_var.set("✓  Saved locally" if success else "●  Try calibration again")
        self.tracking_label.configure(foreground="#059669" if success else "#DC2626")
        self.back_button.configure(state=tk.DISABLED, text="Back")
        self._set_primary("Return to menu", True)
        self.cancel_button.configure(state=tk.DISABLED)
        try:
            self.root.update()
        except tk.TclError:
            self.closed = True

    def show_failure(self, message: str) -> None:
        """Explain a failed attempt and let the user retry without relaunching."""
        if self.closed:
            return
        self._phase = "failure"
        draw_calibration_pose(self.pose_canvas, "failure")
        self._set_stepper(None, 0)
        self.step_var.set("CALIBRATION NOT SAVED")
        self.title_var.set("Calibration needs another attempt")
        self.instruction_var.set(message)
        self.hint_var.set(
            "Choose Try again to restart at step 1. Follow each pose and movement diagram distinctly."
        )
        self.progress["value"] = 0
        self.progress_label_var.set("No settings changed")
        self.shortcut_var.set("Space: try again   Esc: return to menu")
        self.status_var.set("Your previous calibration, if any, is still available.")
        self.tracking_var.set("●  Ready to retry")
        self.tracking_label.configure(foreground="#D97706")
        self.back_button.configure(state=tk.DISABLED, text="Back")
        self.cancel_button.configure(text="Back to menu", state=tk.NORMAL)
        self._set_primary("Try calibration again", True)
        try:
            self.root.update()
        except tk.TclError:
            self.closed = True

    def wait_for_retry_or_close(self) -> bool:
        while not self.closed:
            try:
                self.root.update()
                if self.consume_retry_request():
                    return True
                time.sleep(0.02)
            except tk.TclError:
                self.closed = True
        return False

    def wait_until_closed(self) -> None:
        while not self.closed:
            try:
                self.root.update()
                time.sleep(0.02)
            except tk.TclError:
                self.closed = True

    def cancel(self) -> None:
        if self.closed:
            return
        if self._phase == "result":
            self.close()
            return
        if messagebox.askyesno(
            "Return to GestureControl menu?",
            "End calibration and return to the menu? Unsaved calibration progress will be lost.",
            parent=self.root,
            icon=messagebox.WARNING,
        ):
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
