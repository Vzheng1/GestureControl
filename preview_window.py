"""Native floating camera preview for GestureControl.

The window stays above normal application windows, can be resized and moved,
and keeps the gesture reference outside the camera image.
"""

from __future__ import annotations

import os
import sys
import time
import tkinter as tk
from tkinter import font as tkfont, messagebox

from PIL import Image, ImageOps, ImageTk


WINDOW_TITLE = "GestureControl Preview"
GESTURE_GUIDE = (
    ("Move cursor", "One index finger"),
    ("Normal click", "Quick thumb-index pinch and release"),
    ("Right-click", "Hold thumb-index pinch for 0.7 seconds"),
    ("Vertical scroll", "Two fingers, move up or down"),
    ("Switch workspace", "Open palm, swipe left or right"),
)


def format_pose(pose: str | None) -> str:
    """Return a short, user-facing pose label."""
    if not pose:
        return "No hand detected"
    return pose.replace("_", " ").capitalize()


class FloatingPreview:
    """Always-on-top, resizable camera preview with a collapsible guide."""

    def __init__(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            raise RuntimeError(f"Unable to create the preview window: {error}") from error

        self._closed = False
        self._guide_visible = True
        self._photo = None
        self._mac_window_configured = False
        self._native_window = None
        self._next_visibility_check = 0.0
        self.root.title(WINDOW_TITLE)
        self.root.configure(background="#111827")
        self.root.resizable(True, True)
        self.root.minsize(320, 280)
        self.root.attributes("-topmost", True)
        self.root.protocol("WM_DELETE_WINDOW", self.request_return_to_menu)
        self.root.bind("<Escape>", lambda _event: self.request_return_to_menu())
        self.root.bind("q", lambda _event: self.request_return_to_menu())
        self.root.bind("Q", lambda _event: self.request_return_to_menu())

        base_font = tkfont.nametofont("TkDefaultFont")
        base_font.configure(family="Helvetica Neue", size=12)

        self.status_bar = tk.Frame(self.root, background="#111827", padx=12, pady=8)
        self.status_bar.pack(side=tk.TOP, fill=tk.X)
        self.status_var = tk.StringVar(value="INACTIVE")
        self.status_label = tk.Label(
            self.status_bar,
            textvariable=self.status_var,
            background="#111827",
            foreground="#F87171",
            anchor="w",
            font=("Helvetica Neue", 12, "bold"),
        )
        self.status_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.progress_var = tk.StringVar(value="")
        tk.Label(
            self.status_bar,
            textvariable=self.progress_var,
            background="#111827",
            foreground="#D1D5DB",
            anchor="e",
            font=("Helvetica Neue", 11),
        ).pack(side=tk.RIGHT)

        self.video_label = tk.Label(self.root, background="#05070B", borderwidth=0)
        self.video_label.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.control_bar = tk.Frame(self.root, background="#1F2937", padx=10, pady=7)
        self.control_bar.pack(side=tk.TOP, fill=tk.X)
        self.toggle_button = tk.Button(
            self.control_bar,
            text="Hide gestures  ▴",
            command=self.toggle_guide,
            relief=tk.RAISED,
            borderwidth=1,
            background="#E5E7EB",
            activebackground="#D1D5DB",
            foreground="#111111",
            activeforeground="#111111",
            cursor="hand2",
            font=("Helvetica Neue", 11, "bold"),
        )
        self.toggle_button.pack(side=tk.LEFT)
        self.pip_var = tk.StringVar(value="PiP: configuring…")
        tk.Label(
            self.control_bar,
            textvariable=self.pip_var,
            background="#1F2937",
            foreground="#9CA3AF",
            font=("Helvetica Neue", 9),
            padx=8,
        ).pack(side=tk.LEFT)
        self.menu_button = tk.Button(
            self.control_bar,
            text="Back to menu",
            command=self.request_return_to_menu,
            relief=tk.RAISED,
            padx=8,
            background="#E5E7EB",
            activebackground="#D1D5DB",
            foreground="#111827",
            font=("Helvetica Neue", 10, "bold"),
        )
        self.menu_button.pack(side=tk.RIGHT)
        self.pose_var = tk.StringVar(value="No hand detected")
        tk.Label(
            self.control_bar,
            textvariable=self.pose_var,
            background="#1F2937",
            foreground="#D1D5DB",
            anchor="e",
            font=("Helvetica Neue", 10),
        ).pack(side=tk.RIGHT, fill=tk.X, expand=True)

        self.guide_frame = tk.Frame(self.root, background="#F9FAFB", padx=12, pady=8)
        self.guide_frame.pack(side=tk.TOP, fill=tk.X)
        tk.Label(
            self.guide_frame,
            text="START: Hold an open palm for 1 second to activate",
            anchor="w",
            background="#EEF2FF",
            foreground="#3730A3",
            font=("Helvetica Neue", 10, "bold"),
            padx=8,
            pady=5,
        ).pack(fill=tk.X, pady=(0, 5))
        for action, gesture in GESTURE_GUIDE:
            row = tk.Frame(self.guide_frame, background="#F9FAFB", pady=2)
            row.pack(fill=tk.X)
            tk.Label(
                row,
                text=action,
                width=17,
                anchor="w",
                background="#F9FAFB",
                foreground="#111827",
                font=("Helvetica Neue", 10, "bold"),
            ).pack(side=tk.LEFT)
            tk.Label(
                row,
                text=gesture,
                anchor="w",
                background="#F9FAFB",
                foreground="#4B5563",
                font=("Helvetica Neue", 10),
            ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.root.update_idletasks()
        screen_width = self.root.winfo_screenwidth()
        x = max(20, screen_width - 460)
        self.root.geometry(f"420x520+{x}+55")
        self.root.update()
        self._configure_macos_window()
        self.root.after(400, self._configure_macos_window)

    @property
    def closed(self) -> bool:
        return self._closed

    def _find_macos_window(self):
        """Find the Tk-owned Cocoa window through the application window list.

        Tk's ``winfo_id`` is not guaranteed to be an Objective-C object pointer
        on every macOS/Tk build.  Casting it through PyObjC can therefore crash
        the interpreter instead of raising a Python exception.
        """
        from AppKit import NSApplication

        for window in NSApplication.sharedApplication().windows():
            if str(window.title()) == WINDOW_TITLE:
                return window
        return None

    def _configure_macos_window(self) -> None:
        """Make the preview a persistent picture-in-picture window on macOS."""
        if sys.platform != "darwin":
            self.pip_var.set("PiP: always on top")
            return
        if os.environ.get("GESTURECONTROL_SAFE_PREVIEW") == "1":
            self.pip_var.set("PiP: safe mode")
            return
        try:
            import AppKit

            window = self._native_window or self._find_macos_window()
            if window is None:
                self.pip_var.set("PiP: locating window…")
                return
            behavior = (
                window.collectionBehavior()
                | AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
                | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary
                | AppKit.NSWindowCollectionBehaviorIgnoresCycle
            )
            # Newer macOS releases expose an explicit behavior for floating
            # overlays that must join full-screen spaces owned by other apps
            # (for example Chrome or VS Code).  Retain the older combination
            # above as a compatibility fallback.
            behavior |= getattr(
                AppKit, "NSWindowCollectionBehaviorCanJoinAllApplications", 0
            )
            window.setCollectionBehavior_(behavior)
            window.setLevel_(AppKit.NSStatusWindowLevel)
            window.setHidesOnDeactivate_(False)
            window.orderFrontRegardless()
            self._native_window = window
            self._mac_window_configured = True
            self.pip_var.set("PiP: all apps & Spaces")
        except (ImportError, AttributeError, RuntimeError, TypeError, ValueError):
            # Tk's topmost setting still works when optional Cocoa access is absent.
            self.pip_var.set("PiP: current Space only")

    def follow_active_workspace(self) -> None:
        """Keep the PiP visible after a macOS Space transition."""
        if self._closed:
            return
        self._configure_macos_window()
        try:
            self.root.after(350, self._configure_macos_window)
        except tk.TclError:
            self._closed = True

    def process_events(self) -> None:
        """Process controls without paying the cost of redrawing a frame."""
        if self._closed:
            return
        try:
            self.root.update_idletasks()
            self.root.update()
            now = time.monotonic()
            if now >= self._next_visibility_check:
                self._configure_macos_window()
                self._next_visibility_check = now + 0.75
        except tk.TclError:
            self._closed = True

    def toggle_guide(self) -> None:
        """Show or hide the gesture reference and adjust the window height."""
        if self._closed:
            return
        self.root.update_idletasks()
        guide_height = max(120, self.guide_frame.winfo_reqheight())
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        if self._guide_visible:
            self.guide_frame.pack_forget()
            self.toggle_button.configure(text="Show gestures  ▾")
            height = max(280, height - guide_height)
        else:
            self.guide_frame.pack(side=tk.TOP, fill=tk.X)
            self.toggle_button.configure(text="Hide gestures  ▴")
            height += guide_height
        self._guide_visible = not self._guide_visible
        self.root.geometry(f"{width}x{height}")

    def update_frame(
        self,
        frame,
        *,
        status: str,
        active: bool,
        pose: str | None,
        progress: float = 0.0,
    ) -> None:
        """Display a BGR OpenCV frame and compact interaction state."""
        if self._closed:
            return
        try:
            self.root.update_idletasks()
            width = max(1, self.video_label.winfo_width())
            height = max(1, self.video_label.winfo_height())
            if width <= 1 or height <= 1:
                width, height = 420, 236

            source = Image.fromarray(frame[:, :, ::-1].copy())
            # Bilinear scaling is visually sufficient for a small diagnostic
            # preview and much cheaper than a full Lanczos resize every frame.
            fitted = ImageOps.contain(source, (width, height), Image.Resampling.BILINEAR)
            canvas = Image.new("RGB", (width, height), "#05070B")
            offset = ((width - fitted.width) // 2, (height - fitted.height) // 2)
            canvas.paste(fitted, offset)
            self._photo = ImageTk.PhotoImage(canvas)
            self.video_label.configure(image=self._photo)
            self.status_var.set(status)
            self.status_label.configure(foreground="#34D399" if active else "#F87171")
            self.pose_var.set(format_pose(pose))
            self.progress_var.set(f"{progress:.0%}" if progress > 0 else "")
            self.process_events()
        except tk.TclError:
            self._closed = True

    def request_return_to_menu(self) -> None:
        """Confirm ending control before returning to the launcher."""
        if self._closed:
            return
        if messagebox.askyesno(
            "Stop gesture control?",
            "Deactivate gesture control and return to the GestureControl menu?",
            parent=self.root,
            icon=messagebox.WARNING,
        ):
            self.close()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.root.destroy()
        except tk.TclError:
            pass
