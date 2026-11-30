"""Thumb-index pinch clicks with release/hold timing and hysteresis."""

from math import dist, isfinite


def _thumb_distances(landmarks, tips):
    """Return normalized thumb-to-fingertip distances for ``tips``."""
    if landmarks is None or len(landmarks) != 21:
        return None
    points = [(p.x, p.y, p.z) for p in landmarks]
    if not all(isfinite(v) for point in points for v in point):
        return None
    palm = dist(points[0], points[9])
    if palm < 1e-6:
        return None
    return tuple(dist(points[4], points[tip]) / palm for tip in tips)


def pinch_distances(landmarks):
    """Return thumb-to-index/middle distances in palm-length units."""
    return _thumb_distances(landmarks, (8, 12))


def click_distances(landmarks):
    """Return thumb-to-index/middle/ring distances for diagnostics."""
    return _thumb_distances(landmarks, (8, 12, 16))


class ClickController:
    """Release a thumb-index pinch for left click or hold it for right-click."""

    MIN_CLICK_SECONDS = 0.10
    RIGHT_CLICK_SECONDS = 0.70
    RELEASE_SECONDS = 0.08
    COOLDOWN_SECONDS = 0.30

    def __init__(self, backend, close=0.25, release=0.40):
        if not 0 < close < release:
            raise ValueError("Pinch thresholds must satisfy 0 < close < release")
        self.backend = backend
        self.close = close
        self.release = release
        self.separation = (close + release) / 2
        self.reset()

    def reset(self):
        self.blocks_movement = False
        self._armed = False
        self._pinch_started = None
        self._right_fired = False
        self._release_started = None
        self._last_time = None
        self._last_click = float("-inf")

    @property
    def pinching(self):
        return self._pinch_started is not None

    @property
    def click_progress(self):
        if self._pinch_started is None or self._last_time is None or self._right_fired:
            return 0.0
        return min(1.0, max(
            0.0, (self._last_time - self._pinch_started) / self.RIGHT_CLICK_SECONDS
        ))

    @property
    def right_click_progress(self):
        """Compatibility alias for older integrations."""
        return self.click_progress

    def update(self, active, pose, landmarks, now):
        distances = pinch_distances(landmarks)
        if not active or distances is None or not isfinite(now):
            self.reset()
            return None
        if self._last_time is not None and not 0 <= now - self._last_time <= 0.25:
            self.reset()
        self._last_time = now

        index_distance, middle_distance = distances
        fully_released = index_distance >= self.release
        self.blocks_movement = not fully_released

        if fully_released:
            result = None
            duration = (
                now - self._pinch_started
                if self._pinch_started is not None else 0.0
            )
            if (
                self._pinch_started is not None
                and not self._right_fired
                and self.MIN_CLICK_SECONDS <= duration < self.RIGHT_CLICK_SECONDS
                and now - self._last_click >= self.COOLDOWN_SECONDS
            ):
                self.backend.click(button="left")
                self._last_click = now
                result = "left"
            self._pinch_started = None
            self._right_fired = False
            if self._release_started is None:
                self._release_started = now
            if now - self._release_started >= self.RELEASE_SECONDS:
                self._armed = True
            return result

        self._release_started = None
        valid_pinch = (
            index_distance <= self.close
            and middle_distance >= self.separation
        )
        transitioning = (
            index_distance < self.release
            and middle_distance >= self.separation
        )

        # Preserve the armed state while the index finger travels through the
        # hysteresis band on its way to the thumb.
        if not valid_pinch:
            if transitioning:
                return None
            self._pinch_started = None
            self._right_fired = False
            self._armed = False
            return None
        if not self._armed:
            return None
        if self._pinch_started is None:
            self._pinch_started = now
            return None
        if self._right_fired:
            return None
        if (
            now - self._pinch_started >= self.RIGHT_CLICK_SECONDS
            and now - self._last_click >= self.COOLDOWN_SECONDS
        ):
            self.backend.click(button="right")
            self._last_click = now
            self._right_fired = True
            return "right"
        return None
