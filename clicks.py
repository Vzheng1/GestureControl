"""Debounced pinch clicks with release hysteresis and no OS dependencies."""

from math import dist, isfinite


def pinch_distances(landmarks):
    if landmarks is None or len(landmarks) != 21:
        return None
    points = [(p.x, p.y, p.z) for p in landmarks]
    if not all(isfinite(v) for point in points for v in point):
        return None
    palm = dist(points[0], points[9])
    if palm < 1e-6:
        return None
    return tuple(dist(points[4], points[tip]) / palm for tip in (8, 12))


class ClickController:
    HOLD_SECONDS = 0.10
    RELEASE_SECONDS = 0.08
    COOLDOWN_SECONDS = 0.30
    DRAG_SECONDS = 0.50

    def __init__(self, backend, close=0.25, release=0.40):
        if not 0 < close < release:
            raise ValueError("Pinch thresholds must satisfy 0 < close < release")
        self.backend = backend
        self.close = close
        self.release = release
        self.dragging = False
        self.reset()

    def reset(self):
        self.release_drag()
        self.blocks_movement = False
        self._armed = False
        self._candidate = self._started = self._release_started = self._last_time = None
        self._last_click = float("-inf")

    def release_drag(self):
        if self.dragging:
            failsafe = getattr(self.backend, "FAILSAFE", True)
            try:
                self.backend.FAILSAFE = False
                self.backend.mouseUp(button="left")
                self.dragging = False
            finally:
                self.backend.FAILSAFE = failsafe

    @property
    def drag_progress(self):
        if self._candidate != "left" or self._started is None or self._last_time is None:
            return 0.0
        return min(1.0, max(0.0, (self._last_time - self._started) / self.DRAG_SECONDS))

    def update(self, active, pose, landmarks, now):
        distances = pinch_distances(landmarks)
        if not active or distances is None or not isfinite(now):
            self.reset()
            return None
        if self._last_time is not None and not 0 <= now - self._last_time <= 0.25:
            self.reset()
        self._last_time = now
        index_distance, middle_distance = distances
        released = min(distances) >= self.release
        self.blocks_movement = not released
        if self.dragging:
            if index_distance >= self.release or middle_distance <= self.close or pose == "fist":
                self.release_drag()
                self._last_click = now
                return "drag_end"
            return None
        if released:
            clicked = None
            if (self._candidate == "left" and self._started is not None
                    and self.HOLD_SECONDS <= now - self._started < self.DRAG_SECONDS
                    and now - self._last_click >= self.COOLDOWN_SECONDS):
                self.backend.click(button="left")
                self._last_click = now
                self._armed = False
                clicked = "left"
            self._candidate = self._started = None
            if self._release_started is None:
                self._release_started = now
            if now - self._release_started >= self.RELEASE_SECONDS:
                self._armed = True
            return clicked
        self._release_started = None
        candidate = None
        if pose != "fist":
            if index_distance <= self.close and middle_distance <= self.close:
                candidate = "right"
            elif index_distance <= self.close and middle_distance >= self.release:
                candidate = "left"
        if candidate is None or not self._armed:
            self._candidate = self._started = None
            return None
        if candidate != self._candidate:
            self._candidate = candidate
            self._started = now
            return None
        if now - self._started < self.HOLD_SECONDS:
            return None
        if candidate == "left" and now - self._started < self.DRAG_SECONDS:
            return None
        self._armed = False
        self._candidate = self._started = None
        if now - self._last_click < self.COOLDOWN_SECONDS:
            return None
        if candidate == "left":
            self.dragging = True
            self.backend.mouseDown(button="left")
            return "drag_start"
        self.backend.click(button=candidate)
        self._last_click = now
        return candidate
