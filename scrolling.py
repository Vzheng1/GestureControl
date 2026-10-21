"""Two-finger displacement scrolling with gesture debounce and axis locking."""

from math import isfinite


class ScrollController:
    HOLD_SECONDS = 0.12

    def __init__(self, backend, dead_zone=0.025, sensitivity=80):
        if not 0 <= dead_zone < 0.25 or sensitivity <= 0:
            raise ValueError("Invalid scroll calibration")
        self.backend = backend
        self.dead_zone = dead_zone
        self.sensitivity = sensitivity
        self.reset()

    def reset(self):
        self.axis = None
        self._start = self._last_time = self._origin = self._previous = None
        self._remainder = 0.0

    def update(self, enabled, point, now):
        if not enabled or point is None or not all(isfinite(v) for v in (*point, now)):
            self.reset()
            return None
        if self._last_time is not None and not 0 <= now - self._last_time <= 0.25:
            self.reset()
        self._last_time = now
        if self._start is None:
            self._start, self._origin, self._previous = now, point, point
            return None
        if now - self._start < self.HOLD_SECONDS:
            self._origin = self._previous = point
            return None
        if self.axis is None:
            dx, dy = (point[i] - self._origin[i] for i in (0, 1))
            if max(abs(dx), abs(dy)) < self.dead_zone:
                return None
            if abs(dx) > 1.3 * abs(dy):
                self.axis = "horizontal"
            elif abs(dy) > 1.3 * abs(dx):
                self.axis = "vertical"
            else:
                return None
            self._previous = point
            return None
        axis = 0 if self.axis == "horizontal" else 1
        delta = point[axis] - self._previous[axis]
        self._previous = point
        self._remainder += delta * self.sensitivity * (1 if axis == 0 else -1)
        steps = max(-8, min(8, int(self._remainder)))
        if not steps:
            return None
        self._remainder -= int(self._remainder)
        (self.backend.hscroll if axis == 0 else self.backend.scroll)(steps)
        return self.axis, steps
