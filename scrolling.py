"""Two-finger vertical displacement scrolling with gesture debounce."""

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
            if abs(dy) < self.dead_zone or abs(dy) <= 1.3 * abs(dx):
                return None
            self.axis = "vertical"
            self._previous = point
            return None
        delta = point[1] - self._previous[1]
        self._previous = point
        self._remainder += delta * self.sensitivity * -1
        steps = max(-8, min(8, int(self._remainder)))
        if not steps:
            return None
        self._remainder -= int(self._remainder)
        self.backend.scroll(steps)
        return "vertical", steps
