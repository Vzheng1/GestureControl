"""Per-user calibration settings and a guided webcam calibration flow."""

from __future__ import annotations

import json
import statistics
import time
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class CalibrationSettings:
    cursor_left: float = 0.15
    cursor_top: float = 0.15
    cursor_right: float = 0.85
    cursor_bottom: float = 0.85
    smoothing_seconds: float = 0.08
    pinch_close: float = 0.25
    pinch_release: float = 0.40
    scroll_dead_zone: float = 0.025
    scroll_sensitivity: float = 80.0

    def validate(self) -> "CalibrationSettings":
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


def _median_point(samples):
    if not samples:
        raise ValueError("Calibration step did not collect any samples")
    return tuple(statistics.median(values) for values in zip(*samples))


def derive_settings(cursor_top_left, cursor_bottom_right, released, left_pinches, right_pinches):
    """Derive robust settings from normalized landmark samples.

    Cursor samples are (x, y). Pinch samples are normalized
    (thumb-to-index, thumb-to-middle) distances.
    """
    left, top = _median_point(cursor_top_left)
    right, bottom = _median_point(cursor_bottom_right)
    release_index, release_middle = _median_point(released)
    left_index, left_middle = _median_point(left_pinches)
    right_index, right_middle = _median_point(right_pinches)

    closed = max(left_index, right_index, right_middle)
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


def run_guided_calibration(model_path: Path, output_path: Path) -> bool:
    """Collect calibration samples through the webcam and save them locally."""
    import cv2
    import mediapipe as mp

    from clicks import pinch_distances

    stages = [
        ("cursor_top_left", "Point at your comfortable TOP-LEFT, then press Space"),
        ("cursor_bottom_right", "Point at your comfortable BOTTOM-RIGHT, then press Space"),
        ("released", "Hold a relaxed OPEN hand, then press Space"),
        ("left_pinches", "Hold a THUMB + INDEX pinch, middle finger away; press Space"),
        ("right_pinches", "Hold THUMB + INDEX + MIDDLE together; press Space"),
    ]
    samples = {name: [] for name, _ in stages}
    frames_per_stage = 30
    collecting = False
    stage_index = 0
    camera = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)
    if not camera.isOpened():
        camera.release()
        camera = cv2.VideoCapture(0)
    if not camera.isOpened():
        print("Unable to open camera for calibration.")
        return False

    vision = mp.tasks.vision
    options = vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=1,
        min_hand_detection_confidence=0.6,
        min_hand_presence_confidence=0.6,
        min_tracking_confidence=0.6,
    )
    last_timestamp_ms = -1
    try:
        with vision.HandLandmarker.create_from_options(options) as detector:
            while stage_index < len(stages):
                ok, frame = camera.read()
                if not ok:
                    return False
                frame = cv2.flip(frame, 1)
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                timestamp_ms = max(time.monotonic_ns() // 1_000_000, last_timestamp_ms + 1)
                last_timestamp_ms = timestamp_ms
                result = detector.detect_for_video(
                    mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), timestamp_ms
                )
                name, instruction = stages[stage_index]
                valid_sample = None
                if result.hand_landmarks:
                    if name.startswith("cursor_"):
                        tip = result.hand_landmarks[0][8]
                        valid_sample = (tip.x, tip.y)
                    elif result.hand_world_landmarks:
                        valid_sample = pinch_distances(result.hand_world_landmarks[0])
                if collecting and valid_sample is not None:
                    samples[name].append(valid_sample)
                    if len(samples[name]) >= frames_per_stage:
                        collecting = False
                        stage_index += 1

                cv2.rectangle(frame, (10, 10), (min(frame.shape[1] - 10, 1050), 125), (25, 25, 25), -1)
                cv2.putText(frame, f"Calibration {stage_index + 1}/{len(stages)}", (24, 42),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.9, (80, 200, 120), 2, cv2.LINE_AA)
                cv2.putText(frame, instruction, (24, 78), cv2.FONT_HERSHEY_SIMPLEX,
                            0.65, (230, 230, 230), 2, cv2.LINE_AA)
                progress = len(samples[name]) / frames_per_stage
                state = f"Collecting {progress:.0%}" if collecting else "Space: start | Esc/Q: cancel"
                cv2.putText(frame, state, (24, 110), cv2.FONT_HERSHEY_SIMPLEX,
                            0.6, (230, 230, 230), 2, cv2.LINE_AA)
                cv2.imshow("GestureControl - Calibration", frame)
                key = cv2.waitKey(1) & 0xFF
                if key in (27, ord("q")):
                    return False
                if key == 32 and valid_sample is not None and not collecting:
                    samples[name].clear()
                    collecting = True
        settings = derive_settings(**samples)
        settings.save(output_path)
        print(f"Calibration saved to {output_path}")
        return True
    except ValueError as error:
        print(f"Calibration failed: {error}")
        return False
    finally:
        camera.release()
        cv2.destroyAllWindows()
