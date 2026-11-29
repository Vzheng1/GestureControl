"""Open-palm horizontal swipes for switching macOS workspaces."""

from math import isfinite


class WorkspaceSwipeController:
    HOLD_SECONDS = 0.10
    MAX_GESTURE_SECONDS = 0.80
    MIN_HORIZONTAL_DISTANCE = 0.12
    RELEASE_SECONDS = 0.15

    def __init__(self, backend):
        self.backend = backend
        self.reset()

    def reset(self):
        self._armed = True
        self._start_time = None
        self._origin = None
        self._last_time = None
        self._release_started = None

    def require_release(self):
        """Prevent an activation palm from immediately becoming a swipe."""
        self._armed = False
        self._start_time = self._origin = self._last_time = None
        self._release_started = None

    def update(self, enabled, point, now):
        if not isfinite(now):
            self.reset()
            return None
        if not enabled or point is None or not all(isfinite(v) for v in point):
            self._start_time = self._origin = self._last_time = None
            if self._release_started is None:
                self._release_started = now
            elif now - self._release_started >= self.RELEASE_SECONDS:
                self._armed = True
            return None
        self._release_started = None
        if self._last_time is not None and not 0 <= now - self._last_time <= 0.25:
            self._start_time = self._origin = None
        self._last_time = now
        if not self._armed:
            return None
        if self._start_time is None:
            self._start_time, self._origin = now, point
            return None
        elapsed = now - self._start_time
        if elapsed < self.HOLD_SECONDS:
            self._origin = point
            return None
        if elapsed > self.MAX_GESTURE_SECONDS:
            self._start_time, self._origin = now, point
            return None
        dx = point[0] - self._origin[0]
        dy = point[1] - self._origin[1]
        if abs(dx) < self.MIN_HORIZONTAL_DISTANCE or abs(dx) <= 1.5 * abs(dy):
            return None
        direction = "right" if dx < 0 else "left"
        self.backend.hotkey("ctrl", direction)
        self._armed = False
        return direction
