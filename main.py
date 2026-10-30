"""Display webcam hand landmarks for the GestureControl prototype.

An active pointing gesture moves the cursor with time-based smoothing.
A short thumb + index pinch left-clicks; holding the same pinch right-clicks.
Two fingers scroll vertically; three fingers swipe between macOS workspaces.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import cv2
import mediapipe as mp

from activation import ActivationState, classify_pose
from cursor import CursorController
from clicks import ClickController
from scrolling import ScrollController
from workspace_swipe import WorkspaceSwipeController
from event_log import EventLog, LoggedMouse
from calibration import CalibrationSettings, run_guided_calibration


WINDOW_NAME = "GestureControl - Hand Tracking"
MODEL_PATH = Path(__file__).resolve().with_name("hand_landmarker.task")
CALIBRATION_PATH = Path(__file__).resolve().with_name("calibration.json")


def open_camera() -> cv2.VideoCapture:
    """Open the built-in Mac camera, with a generic fallback."""
    camera = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)

    if not camera.isOpened():
        camera.release()
        camera = cv2.VideoCapture(0)

    return camera


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Webcam gesture control for macOS")
    parser.add_argument(
        "--calibrate", action="store_true",
        help="run guided per-user calibration and save calibration.json",
    )
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    if not MODEL_PATH.is_file():
        print("Missing hand_landmarker.task. Follow the model download step in README.md.", file=sys.stderr)
        return 1
    if args.calibrate:
        return 0 if run_guided_calibration(MODEL_PATH, CALIBRATION_PATH) else 1

    settings = CalibrationSettings.load(CALIBRATION_PATH)
    try:
        import pyautogui
    except ImportError:
        print("Install cursor dependencies: .venv/bin/python -m pip install -r requirements.txt", file=sys.stderr)
        return 1
    pyautogui.PAUSE = 0
    pyautogui.FAILSAFE = True
    cursor = CursorController(
        pyautogui,
        bounds=(settings.cursor_left, settings.cursor_top,
                settings.cursor_right, settings.cursor_bottom),
        smoothing_seconds=settings.smoothing_seconds,
    )
    clicks = ClickController(
        pyautogui, close=settings.pinch_close, release=settings.pinch_release
    )
    scrolling = ScrollController(
        pyautogui, dead_zone=settings.scroll_dead_zone,
        sensitivity=settings.scroll_sensitivity,
    )
    workspace_swipe = WorkspaceSwipeController(pyautogui)
    click_feedback = ""
    feedback_until = 0.0
    activation = ActivationState()

    camera = open_camera()

    if not camera.isOpened():
        print(
            "Unable to open the camera. Check macOS camera permissions under "
            "System Settings > Privacy & Security > Camera.",
            file=sys.stderr,
        )
        return 1

    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    vision = mp.tasks.vision
    drawing = vision.drawing_utils
    drawing_styles = vision.drawing_styles

    log = EventLog(Path(__file__).resolve().parent / "logs")
    mouse = LoggedMouse(pyautogui, log)
    cursor.backend = clicks.backend = scrolling.backend = workspace_swipe.backend = mouse
    exit_reason = "normal"
    print(f"Event log: {log.path}" if log.enabled else "Event logging unavailable")

    try:
        options = vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL_PATH)),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=0.6,
            min_hand_presence_confidence=0.6,
            min_tracking_confidence=0.6,
        )
        last_timestamp_ms = -1
        with vision.HandLandmarker.create_from_options(options) as hands:
            while True:
                success, frame = camera.read()
                if not success:
                    exit_reason = "camera_read_failed"
                    log.emit("error", reason=exit_reason)
                    print("Camera frame could not be read.", file=sys.stderr)
                    break

                # Mirror the feed so hand movement feels natural to the user.
                frame = cv2.flip(frame, 1)
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                rgb_frame.flags.writeable = False
                timestamp_ms = max(time.monotonic_ns() // 1_000_000, last_timestamp_ms + 1)
                last_timestamp_ms = timestamp_ms
                results = hands.detect_for_video(
                    mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame),
                    timestamp_ms,
                )

                hand_detected = bool(results.hand_landmarks)
                pose = (
                    classify_pose(results.hand_world_landmarks[0])
                    if hand_detected else None
                )
                now = time.monotonic()
                activation.update(pose, hand_detected, now)
                log.changed("tracking", hand_detected)
                log.changed("pose", pose)
                log.changed("activation", activation.active)
                try:
                    clicked = clicks.update(
                        activation.active, pose,
                        results.hand_world_landmarks[0] if hand_detected else None, now,
                    )
                    if clicked:
                        click_feedback = f"{clicked.capitalize()} click"
                        feedback_until = now + 0.7
                    moving = cursor.update(
                        activation.active and not clicks.blocks_movement, pose,
                        results.hand_landmarks[0][8] if hand_detected else None,
                        now,
                    )
                    scroll_point = None
                    swipe_point = None
                    if hand_detected:
                        index, middle = results.hand_landmarks[0][8], results.hand_landmarks[0][12]
                        scroll_point = ((index.x + middle.x) / 2, (index.y + middle.y) / 2)
                        ring = results.hand_landmarks[0][16]
                        swipe_point = (
                            (index.x + middle.x + ring.x) / 3,
                            (index.y + middle.y + ring.y) / 3,
                        )
                    scrolled = scrolling.update(
                        activation.active and pose == "two_fingers"
                        and not clicks.blocks_movement,
                        scroll_point, now,
                    )
                    swiped = workspace_swipe.update(
                        activation.active and pose == "three_fingers"
                        and not clicks.blocks_movement,
                        swipe_point, now,
                    )
                    if swiped:
                        click_feedback = f"Workspace {swiped}"
                        feedback_until = now + 0.7
                except pyautogui.FailSafeException:
                    exit_reason = "failsafe"
                    log.emit("failsafe")
                    activation.deactivate()
                    cursor.reset()
                    clicks.reset()
                    scrolling.reset()
                    workspace_swipe.reset()
                    print("Mouse fail-safe triggered. Deactivated and exiting.", file=sys.stderr)
                    break

                if results.hand_landmarks:
                    for landmarks in results.hand_landmarks:
                        drawing.draw_landmarks(
                            frame,
                            landmarks,
                            vision.HandLandmarksConnections.HAND_CONNECTIONS,
                            drawing_styles.get_default_hand_landmarks_style(),
                            drawing_styles.get_default_hand_connections_style(),
                        )

                mode = ("moving" if moving else "scroll_vertical" if scrolling.axis
                        else f"workspace_{swiped}" if swiped else "idle")
                log.changed("mode", mode)
                # A solid panel keeps state and instructions readable over video.
                cv2.rectangle(frame, (10, 10), (min(frame.shape[1] - 10, 1050), 278), (25, 25, 25), -1)
                status = "ACTIVE" if activation.active else "INACTIVE"
                if moving:
                    status += " - Moving cursor"
                elif scrolling.axis:
                    status += " - Vertical scroll"
                elif clicks.right_click_progress:
                    status += f" - Hold for right-click {clicks.right_click_progress:.0%}"
                if activation.active and now < feedback_until:
                    status += f" - {click_feedback}"
                color = (80, 200, 120) if activation.active else (80, 80, 230)
                instruction = (
                    "Point to move; hold a fist for 1 second to deactivate"
                    if activation.active else "Hold an open palm for 1 second to activate"
                )
                if not hand_detected:
                    instruction = "Show one hand - control inactive"
                elif activation.progress > 0:
                    instruction += f" ({activation.progress:.0%})"

                cv2.putText(
                    frame,
                    status,
                    (24, 42),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1,
                    color,
                    2,
                    cv2.LINE_AA,
                )
                cv2.putText(
                    frame,
                    instruction,
                    (24, 78),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (230, 230, 230),
                    2,
                    cv2.LINE_AA,
                )

                cv2.putText(
                    frame, "Esc / Q: deactivate and quit", (24, 110),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (230, 230, 230), 2, cv2.LINE_AA,
                )

                cv2.putText(
                    frame, "Short thumb + index pinch: left-click; hold 0.7s: right-click", (24, 142),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (230, 230, 230), 2, cv2.LINE_AA,
                )
                cv2.putText(
                    frame, "Extend index + middle and move vertically: scroll", (24, 172),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (230, 230, 230), 2, cv2.LINE_AA,
                )
                cv2.putText(
                    frame, "Extend three fingers and swipe horizontally: switch workspace", (24, 202),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (230, 230, 230), 2, cv2.LINE_AA,
                )
                feedback = f"Pose: {(pose or 'unrecognized').replace('_', ' ')} | Logging: {'ON' if log.enabled else 'OFF'}"
                cv2.putText(frame, feedback, (24, 232), cv2.FONT_HERSHEY_SIMPLEX,
                            0.6, (230, 230, 230), 2, cv2.LINE_AA)
                cv2.rectangle(frame, (24, 249), (324, 261), (70, 70, 70), -1)
                progress = max(activation.progress, clicks.right_click_progress)
                cv2.rectangle(frame, (24, 249), (24 + int(300 * progress), 261), color, -1)
                cv2.imshow(WINDOW_NAME, frame)
                key = cv2.waitKey(1) & 0xFF

                if key in (27, ord("q")):
                    exit_reason = "keyboard_exit"
                    activation.deactivate()
                    break
    except BaseException as error:
        exit_reason = type(error).__name__
        log.emit("error", reason=exit_reason, message=str(error))
        raise
    finally:
        activation.deactivate()
        cursor.reset()
        scrolling.reset()
        workspace_swipe.reset()
        try:
            clicks.reset()
        finally:
            log.changed("activation", False)
            log.close(exit_reason)
            try:
                camera.release()
            finally:
                cv2.destroyAllWindows()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

