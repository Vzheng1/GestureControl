"""Distinct thumb-index and thumb-ring click gestures with hysteresis."""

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
    """Return thumb-to-index/middle distances for legacy threshold helpers."""
    return _thumb_distances(landmarks, (8, 12))


def click_distances(landmarks):
    """Return thumb-to-index/middle/ring distances in palm-length units."""
    return _thumb_distances(landmarks, (8, 12, 16))


class ClickController:
    """Dispatch left and right clicks from two visually distinct pinches."""

    MIN_CLICK_SECONDS = 0.10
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
        self._pinch_button = None
        self._fired = False
        self._release_started = None
        self._last_time = None
        self._last_click = float("-inf")

    @property
    def click_progress(self):
        if self._pinch_started is None or self._last_time is None or self._fired:
            return 0.0
        return min(1.0, max(
            0.0, (self._last_time - self._pinch_started) / self.MIN_CLICK_SECONDS
        ))

    @property
    def right_click_progress(self):
        """Compatibility alias for older preview code and integrations."""
        return self.click_progress

    @property
    def pending_button(self):
        """Return the click pose currently being stabilized, if any."""
        return self._pinch_button

    def update(self, active, pose, landmarks, now):
        distances = click_distances(landmarks)
        if not active or distances is None or not isfinite(now):
            self.reset()
            return None
        if self._last_time is not None and not 0 <= now - self._last_time <= 0.25:
            self.reset()
        self._last_time = now

        index_distance, middle_distance, ring_distance = distances
        fully_released = min(index_distance, ring_distance) >= self.release
        self.blocks_movement = not fully_released

        if fully_released:
            self._pinch_started = None
            self._pinch_button = None
            self._fired = False
            if self._release_started is None:
                self._release_started = now
            if now - self._release_started >= self.RELEASE_SECONDS:
                self._armed = True
            return None

        self._release_started = None
        # The unused click finger and middle finger must be visibly separate,
        # but need not reach the full release threshold.  This tolerates
        # natural finger curl while keeping the two gestures exclusive.
        left_pinch = (
            index_distance <= self.close
            and middle_distance >= self.separation
            and ring_distance >= self.separation
        )
        right_pinch = (
            ring_distance <= self.close
            and index_distance >= self.separation
            and middle_distance >= self.separation
        )
        button = "left" if left_pinch else "right" if right_pinch else None

        if button is None:
            left_transition = (
                index_distance < self.release
                and middle_distance >= self.separation
                and ring_distance >= self.separation
            )
            right_transition = (
                ring_distance < self.release
                and index_distance >= self.separation
                and middle_distance >= self.separation
            )
            # A fingertip naturally passes through the hysteresis band between
            # release and close. Waiting here preserves the armed state instead
            # of cancelling every real pinch before it reaches the thumb.
            if self._pinch_button == "left" and left_transition:
                button = "left"
            elif self._pinch_button == "right" and right_transition:
                button = "right"
            elif left_transition or right_transition:
                return None
            else:
                self._pinch_started = None
                self._pinch_button = None
                self._fired = False
                self._armed = False
                return None
        if not self._armed:
            return None
        if self._pinch_button != button:
            self._pinch_button = button
            self._pinch_started = now
            self._fired = False
            return None
        if self._fired or self._pinch_started is None:
            return None
        if (now - self._pinch_started >= self.MIN_CLICK_SECONDS
                and now - self._last_click >= self.COOLDOWN_SECONDS):
            self.backend.click(button=button)
            self._last_click = now
            self._fired = True
            return button
        return None
