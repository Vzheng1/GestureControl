"""Pose recognition and timed activation, independent of camera and UI code."""

from dataclasses import dataclass
from math import dist


def classify_pose(landmarks) -> str | None:
    """Recognize an open palm, fist, or pointing pose from 21 world landmarks.

    Relative distances avoid assumptions about handedness or image orientation.
    Ambiguous and partially extended hands intentionally produce no pose.
    """
    if len(landmarks) != 21:
        return None
    points = [(p.x, p.y, p.z) for p in landmarks]
    palm = dist(points[0], points[9])
    if palm < 1e-6:
        return None

    extended = []
    curled = []
    for base, joint, tip in ((5, 6, 8), (9, 10, 12), (13, 14, 16), (17, 18, 20)):
        reach = dist(points[base], points[tip])
        chain = sum(dist(points[i], points[i + 1]) for i in range(base, tip))
        extended.append(
            chain > 0 and reach / chain > 0.85
            and dist(points[0], points[tip]) > dist(points[0], points[joint]) + 0.15 * palm
        )
        curled.append(dist(points[0], points[tip]) < dist(points[0], points[joint]))

    # Require the thumb to be spread for activation. Fists may tuck it over
    # or under the fingers, so deactivation only considers the four fingers.
    thumb_spread = dist(points[4], points[5]) > 0.6 * palm
    if all(extended) and thumb_spread:
        return "open_palm"
    if all(curled):
        return "fist"
    if extended[0] and all(curled[1:]):
        return "pointing"
    if all(extended[:2]) and all(curled[2:]):
        return "two_fingers"
    if all(extended[:3]) and curled[3]:
        return "three_fingers"
    return None


@dataclass
class ActivationState:
    active: bool = False
    hold_seconds: float = 1.0
    max_frame_gap: float = 0.25
    progress: float = 0.0
    _hold_started: float | None = None
    _last_seen: float | None = None

    def deactivate(self) -> None:
        self.active = False
        self._hold_started = None
        self._last_seen = None
        self.progress = 0.0

    def update(self, pose: str | None, hand_present: bool, now: float) -> None:
        """Require a continuous hold; lost tracking immediately deactivates."""
        if not hand_present:
            self.deactivate()
            return
        if self._last_seen is not None and now - self._last_seen > self.max_frame_gap:
            self.deactivate()
        self._last_seen = now
        target = "fist" if self.active else "open_palm"
        if pose != target:
            self._hold_started = None
            self.progress = 0.0
            return
        if self._hold_started is None:
            self._hold_started = now
        self.progress = min((now - self._hold_started) / self.hold_seconds, 1.0)
        if self.progress >= 1.0:
            self.active = not self.active
            self._hold_started = None
            self.progress = 0.0

