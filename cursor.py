"""Screen mapping and time-based cursor smoothing with an injectable backend."""

from math import exp, isfinite


class CursorController:
    def __init__(self, backend, margin=0.15, smoothing_seconds=0.08, bounds=None):
        if bounds is None:
            bounds = (margin, margin, 1 - margin, 1 - margin)
        left, top, right, bottom = bounds
        if (not 0 <= left < right <= 1 or not 0 <= top < bottom <= 1
                or smoothing_seconds <= 0):
            raise ValueError("Invalid cursor mapping or smoothing settings")
        self.backend = backend
        self.bounds = bounds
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
        left, top, right, bottom = self.bounds

        def map_axis(value, low, high, size):
            fraction = min(1.0, max(0.0, (value - low) / (high - low)))
            return 1 + fraction * max(0, size - 3)

        target = (
            map_axis(fingertip.x, left, right, width),
            map_axis(fingertip.y, top, bottom, height),
        )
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
