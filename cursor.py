"""Screen mapping and time-based cursor smoothing with an injectable backend."""

from math import exp, isfinite


class CursorController:
    def __init__(self, backend, margin=0.15, smoothing_seconds=0.08):
        if not 0 <= margin < 0.5 or smoothing_seconds <= 0:
            raise ValueError("Invalid cursor mapping or smoothing settings")
        self.backend = backend
        self.margin = margin
        self.smoothing_seconds = smoothing_seconds
        self.reset()

    def reset(self):
        self._position = None
        self._last_time = None

    def update(self, active, pose, fingertip, now, dragging=False):
        """Move only for an active pointing pose; reanchor after any pause."""
        if not active or (pose != "pointing" and not dragging) or fingertip is None:
            self.reset()
            return False
        if not all(isfinite(value) for value in (fingertip.x, fingertip.y, now)):
            self.reset()
            return False
        width, height = self.backend.size()
        def map_axis(value, size):
            fraction = min(1.0, max(0.0, (value - self.margin) / (1 - 2 * self.margin)))
            # Stay one pixel inside the display so tracking cannot trigger
            # PyAutoGUI's corner fail-safe by itself.
            return 1 + fraction * max(0, size - 3)
        target = (map_axis(fingertip.x, width), map_axis(fingertip.y, height))
        if self._last_time is None or now - self._last_time > 0.25:
            self._position = tuple(self.backend.position())
            self._last_time = now
            return False
        elapsed = max(0.0, now - self._last_time)
        self._last_time = now
        alpha = 1 - exp(-elapsed / self.smoothing_seconds)
        self._position = tuple(current + alpha * (goal - current)
                               for current, goal in zip(self._position, target))
        x = min(width - 2, max(1, round(self._position[0])))
        y = min(height - 2, max(1, round(self._position[1])))
        if dragging:
            self.backend.dragTo(x, y, duration=0, button="left", mouseDownUp=False)
        else:
            self.backend.moveTo(x, y, duration=0)
        return True
