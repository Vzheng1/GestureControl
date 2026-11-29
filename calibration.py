"""Per-user calibration settings and a guided webcam calibration flow."""

from __future__ import annotations

import json
import statistics
import time
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class CalibrationSettings:
    calibration_version: int = 2
    cursor_left: float = 0.15
    cursor_top: float = 0.15
    cursor_right: float = 0.85
    cursor_bottom: float = 0.85
    smoothing_seconds: float = 0.045
    pinch_close: float = 0.25
    pinch_release: float = 0.40
    scroll_dead_zone: float = 0.025
    scroll_sensitivity: float = 80.0

    def validate(self) -> "CalibrationSettings":
        if self.calibration_version != 2:
            raise ValueError("Calibration was created for an older gesture set")
        if not (0 <= self.cursor_left < self.cursor_right <= 1):
            raise ValueError("Cursor horizontal bounds must be ordered within [0, 1]")
        if not (0 <= self.cursor_top < self.cursor_bottom <= 1):
            raise ValueError("Cursor vertical bounds must be ordered within [0, 1]")
        if self.cursor_right - self.cursor_left < 0.20 or self.cursor_bottom - self.cursor_top < 0.20:
            raise ValueError("Cursor calibration area is too small")
        if not (0 < self.smoothing_seconds <= 1):
            raise ValueError("Smoothing must be between 0 and 1 second")
        if not (0 < self.pinch_close < self.pinch_release < 2):
            raise ValueError("Pinch thresholds must satisfy 0 < close < release < 2")
        if not (0 <= self.scroll_dead_zone < 0.25):
            raise ValueError("Scroll dead zone must be in [0, 0.25)")
        if not (1 <= self.scroll_sensitivity <= 500):
            raise ValueError("Scroll sensitivity must be in [1, 500]")
        return self

    def save(self, path: Path) -> None:
        self.validate()
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(asdict(self), indent=2) + "\n", encoding="utf-8")
        temporary.replace(path)

    @classmethod
    def load(cls, path: Path) -> "CalibrationSettings":
        path = Path(path)
        if not path.is_file():
            return cls()
        try:
            values = json.loads(path.read_text(encoding="utf-8"))
            known = {name: values[name] for name in cls.__dataclass_fields__ if name in values}
            return cls(**known).validate()
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            return cls()


def calibration_is_valid(path: Path) -> bool:
    """Return whether a complete, explicitly saved calibration is available."""
    path = Path(path)
    if not path.is_file():
        return False
    try:
        values = json.loads(path.read_text(encoding="utf-8"))
        required = set(CalibrationSettings.__dataclass_fields__)
        if not required.issubset(values):
            return False
        known = {name: values[name] for name in required}
        CalibrationSettings(**known).validate()
        return True
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return False


def _median_point(samples):
    if not samples:
        raise ValueError("Calibration step did not collect any samples")
    return tuple(statistics.median(values) for values in zip(*samples))


def derive_settings(cursor_top_left, cursor_bottom_right, released, left_pinches):
    """Derive robust settings from normalized landmark samples.

    Cursor samples are (x, y). Pinch samples are normalized
    (thumb-to-index, thumb-to-middle) distances.
    """
    left, top = _median_point(cursor_top_left)
    right, bottom = _median_point(cursor_bottom_right)
    release_index, release_middle = _median_point(released)
    left_index, left_middle = _median_point(left_pinches)
    closed = left_index
    open_distance = min(release_index, release_middle, left_middle)
    if open_distance - closed < 0.08:
        raise ValueError("Pinch and release samples are not distinct enough; recalibrate")

    settings = CalibrationSettings(
        cursor_left=max(0.0, min(left, right)),
        cursor_top=max(0.0, min(top, bottom)),
        cursor_right=min(1.0, max(left, right)),
        cursor_bottom=min(1.0, max(top, bottom)),
        pinch_close=closed + 0.35 * (open_distance - closed),
        pinch_release=closed + 0.70 * (open_distance - closed),
    )
    return settings.validate()


class GestureVerifier:
    """Verify temporal click and directional motion gestures during calibration."""

    def __init__(self, kind, *, pinch_close=0.25, pinch_release=0.40):
        if kind not in {"quick_pinch", "hold_pinch", "vertical_motion", "horizontal_motion"}:
            raise ValueError(f"Unknown gesture verification kind: {kind}")
        self.kind = kind
        self.pinch_close = pinch_close
        self.pinch_release = pinch_release
        self._armed_at = None
        self._armed = False
        self._pinch_started = None
        self._origin = None

    def update(self, *, pose, distances, point, now):
        """Return (passed, progress, instruction) for the current camera frame."""
        if self.kind in {"quick_pinch", "hold_pinch"}:
            if distances is None:
                return False, 0.0, "Keep one complete hand visible."
            index_distance, middle_distance = distances
            released = min(distances) >= self.pinch_release
            pinched = (
                index_distance <= self.pinch_close
                and middle_distance >= self.pinch_release
            )
            if released:
                if self._pinch_started is not None:
                    duration = now - self._pinch_started
                    self._pinch_started = None
                    if self.kind == "quick_pinch" and 0.10 <= duration < 0.70:
                        return True, 1.0, "Normal click recognized."
                if self._armed_at is None:
                    self._armed_at = now
                    self._armed = False
                if now - self._armed_at >= 0.08:
                    self._armed = True
                    return False, 0.15, "Ready — pinch thumb and index now."
                return False, 0.05, "Hold your fingers apart briefly."
            self._armed_at = None
            if not pinched:
                self._pinch_started = None
                return False, 0.0, "Pinch thumb and index; keep the middle finger away."
            if not self._armed:
                return False, 0.0, "Release your fingers first, then begin the pinch."
            if self._pinch_started is None:
                self._pinch_started = now
            duration = now - self._pinch_started
            if self.kind == "hold_pinch":
                progress = min(1.0, duration / 0.70)
                if duration >= 0.70:
                    return True, 1.0, "Right-click hold recognized."
                return False, progress, "Keep holding the pinch."
            return False, 0.65, "Release now to complete the normal click."

        expected_pose = "two_fingers" if self.kind == "vertical_motion" else "open_palm"
        direction = "vertical" if self.kind == "vertical_motion" else "horizontal"
        if pose != expected_pose or point is None:
            self._origin = None
            return False, 0.0, (
                "Show two fingers, then move up or down."
                if direction == "vertical"
                else "Show an open palm, then swipe left or right."
            )
        if self._origin is None:
            self._origin = point
            return False, 0.05, f"Ready — begin the {direction} movement."
        dx = point[0] - self._origin[0]
        dy = point[1] - self._origin[1]
        primary, cross = (abs(dy), abs(dx)) if direction == "vertical" else (abs(dx), abs(dy))
        threshold = 0.10 if direction == "vertical" else 0.12
        progress = min(1.0, primary / threshold)
        if primary >= threshold and primary > 1.3 * cross:
            return True, 1.0, f"{direction.capitalize()} gesture recognized."
        if cross >= threshold and cross > primary:
            self._origin = point
            return False, 0.0, f"Move mostly {direction}; start again from here."
        return False, progress, f"Continue moving {direction}."


def run_guided_calibration(model_path: Path, output_path: Path) -> bool:
    """Collect calibration samples through the webcam and save them locally."""
    import cv2
    import mediapipe as mp

    from activation import classify_pose
    from calibration_window import CALIBRATION_STEPS, CalibrationWindow
    from clicks import pinch_distances

    frames_per_stage = 30
    window = None
    try:
        window = CalibrationWindow()
    except RuntimeError as error:
        print(str(error))
        return False

    camera = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)
    if not camera.isOpened():
        camera.release()
        camera = cv2.VideoCapture(0)
    while not camera.isOpened():
        print("Unable to open camera for calibration.")
        window.show_failure(
            "The camera could not be opened. Check System Settings > Privacy & Security > Camera."
        )
        if not window.wait_for_retry_or_close():
            window.close()
            return False
        camera.release()
        camera = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)
        if not camera.isOpened():
            camera.release()
            camera = cv2.VideoCapture(0)

    vision = mp.tasks.vision
    drawing = vision.drawing_utils
    drawing_styles = vision.drawing_styles
    options = vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=1,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    last_timestamp_ms = -1
    try:
        with vision.HandLandmarker.create_from_options(options) as detector:
            while True:
                samples = {step.key: [] for step in CALIBRATION_STEPS}
                collecting = False
                verifier = None
                stage_index = -1

                while True:
                    ok, frame = camera.read()
                    if not ok:
                        window.show_failure("The camera stopped providing frames.")
                        if window.wait_for_retry_or_close():
                            camera.release()
                            camera = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)
                            if not camera.isOpened():
                                camera.release()
                                camera = cv2.VideoCapture(0)
                            samples = {step.key: [] for step in CALIBRATION_STEPS}
                            collecting = False
                            verifier = None
                            stage_index = -1
                            continue
                        return False
                    frame = cv2.flip(frame, 1)
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    timestamp_ms = max(time.monotonic_ns() // 1_000_000, last_timestamp_ms + 1)
                    last_timestamp_ms = timestamp_ms
                    result = detector.detect_for_video(
                        mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), timestamp_ms
                    )

                    hand_detected = bool(result.hand_landmarks)
                    pose = (
                        classify_pose(result.hand_world_landmarks[0])
                        if result.hand_world_landmarks else None
                    )

                    if result.hand_landmarks:
                        for landmarks in result.hand_landmarks:
                            drawing.draw_landmarks(
                                frame,
                                landmarks,
                                vision.HandLandmarksConnections.HAND_CONNECTIONS,
                                drawing_styles.get_default_hand_landmarks_style(),
                                drawing_styles.get_default_hand_connections_style(),
                            )

                    if stage_index < 0:
                        window.update_intro(frame, hand_detected)
                        if window.cancelled:
                            return False
                        if window.consume_begin_request():
                            stage_index = 0
                        continue

                    if stage_index >= len(CALIBRATION_STEPS):
                        window.update_review(frame)
                        if window.cancelled:
                            return False
                        if window.consume_back_request():
                            stage_index = len(CALIBRATION_STEPS) - 1
                            samples[CALIBRATION_STEPS[stage_index].key].clear()
                            collecting = False
                            verifier = None
                        elif window.consume_save_request():
                            break
                        continue

                    step = CALIBRATION_STEPS[stage_index]
                    name = step.key
                    valid_sample = None
                    readiness_message = "Show one hand clearly in the camera."
                    distances = None
                    scroll_point = None
                    palm_point = None
                    if hand_detected and result.hand_world_landmarks:
                        distances = pinch_distances(result.hand_world_landmarks[0])
                        index = result.hand_landmarks[0][8]
                        middle = result.hand_landmarks[0][12]
                        palm = result.hand_landmarks[0][9]
                        scroll_point = ((index.x + middle.x) / 2, (index.y + middle.y) / 2)
                        palm_point = (palm.x, palm.y)
                        if step.capture_kind == "pose":
                            if step.expected_pose == "pointing" and pose == "pointing":
                                valid_sample = (index.x, index.y)
                            elif step.expected_pose == "open_palm" and pose == "open_palm":
                                valid_sample = distances
                            elif step.expected_pose == "pinch":
                                index_distance, middle_distance = distances
                                if index_distance < 0.45 and middle_distance - index_distance > 0.08:
                                    valid_sample = distances
                        elif step.capture_kind in {"quick_pinch", "hold_pinch"}:
                            valid_sample = (0.0, 0.0)
                        elif step.capture_kind == "vertical_motion" and pose == "two_fingers":
                            valid_sample = scroll_point
                        elif step.capture_kind == "horizontal_motion" and pose == "open_palm":
                            valid_sample = palm_point
                        if valid_sample is None:
                            readiness_message = step.waiting_message
                    progress = len(samples[name]) / frames_per_stage
                    if collecting:
                        if step.capture_kind == "pose":
                            if valid_sample is not None:
                                samples[name].append(valid_sample)
                                if len(samples[name]) >= frames_per_stage:
                                    collecting = False
                                    verifier = None
                                    stage_index += 1
                                    continue
                            progress = len(samples[name]) / frames_per_stage
                        else:
                            point = scroll_point if step.capture_kind == "vertical_motion" else palm_point
                            passed, progress, readiness_message = verifier.update(
                                pose=pose, distances=distances, point=point, now=time.monotonic()
                            )
                            if passed:
                                samples[name].append((1.0,))
                                collecting = False
                                verifier = None
                                stage_index += 1
                                continue
                    window.update_stage(
                        frame,
                        step_index=stage_index,
                        step=step,
                        collecting=collecting,
                        progress=progress,
                        hand_detected=hand_detected,
                        hand_ready=valid_sample is not None,
                        readiness_message=readiness_message,
                    )
                    if window.cancelled:
                        return False
                    if window.consume_back_request() and not collecting:
                        if stage_index == 0:
                            stage_index = -1
                        else:
                            stage_index -= 1
                            samples[CALIBRATION_STEPS[stage_index].key].clear()
                        verifier = None
                        continue
                    if window.consume_capture_request() and valid_sample is not None and not collecting:
                        samples[name].clear()
                        collecting = True
                        if step.capture_kind != "pose":
                            try:
                                interim = derive_settings(
                                    samples["cursor_top_left"], samples["cursor_bottom_right"],
                                    samples["released"], samples["left_pinches"],
                                )
                                close, release = interim.pinch_close, interim.pinch_release
                            except ValueError:
                                close, release = 0.25, 0.40
                            verifier = GestureVerifier(
                                step.capture_kind, pinch_close=close, pinch_release=release
                            )

                try:
                    settings = derive_settings(
                        samples["cursor_top_left"], samples["cursor_bottom_right"],
                        samples["released"], samples["left_pinches"],
                    )
                except ValueError as error:
                    print(f"Calibration failed: {error}")
                    window.show_failure(str(error))
                    if window.wait_for_retry_or_close():
                        continue
                    return False

                settings.save(output_path)
                print(f"Calibration saved to {output_path}")
                window.show_result(
                    True,
                    "Your movement, clicks, vertical scroll, and open-palm workspace swipe were verified.",
                )
                window.wait_until_closed()
                return True
    finally:
        camera.release()
        if window is not None:
            window.close()
        cv2.destroyAllWindows()

