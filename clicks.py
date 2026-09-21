"""Debounced pinch clicks with release hysteresis and no OS dependencies."""

from math import dist, isfinite


def pinch_distances(landmarks):
    """Return thumb-to-index/middle distances in palm-length units."""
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
    CLOSE = 0.25
    RELEASE = 0.40
    HOLD_SECONDS = 0.10
    RELEASE_SECONDS = 0.08
    COOLDOWN_SECONDS = 0.30

    def __init__(self, backend):
        self.backend = backend
        self.reset()

    def reset(self):
        self.blocks_movement = False
        self._armed = False
        self._candidate = None
        self._started = None
        self._release_started = None
        self._last_time = None
        self._last_click = float("-inf")

    def update(self, active, pose, landmarks, now):
        distances = pinch_distances(landmarks)
        if not active or distances is None or not isfinite(now):
            self.reset()
            return None
        if self._last_time is not None and not 0 <= now - self._last_time <= 0.25:
            self.reset()
        self._last_time = now
        index_distance, middle_distance = distances
        released = min(distances) >= self.RELEASE
        self.blocks_movement = not released

        # A stable release is required after activation, tracking loss, and
        # every click. Hysteresis prevents noisy pinches from repeating.
        if released:
            self._candidate = self._started = None
            if self._release_started is None:
                self._release_started = now
            if now - self._release_started >= self.RELEASE_SECONDS:
                self._armed = True
            return None
        self._release_started = None
        candidate = None
        if pose != "fist":
            if index_distance <= self.CLOSE and middle_distance <= self.CLOSE:
                candidate = "right"
            elif index_distance <= self.CLOSE and middle_distance >= self.RELEASE:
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
        self._armed = False
        self._candidate = self._started = None
        if now - self._last_click < self.COOLDOWN_SECONDS:
            return None
        self.backend.click(button=candidate)
        self._last_click = now
        return candidate
