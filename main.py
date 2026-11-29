"""Single-entry launcher and gesture-control runtime.

The launcher requires device-specific calibration before enabling gesture
control and returns after calibration or a live control session ends.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import cv2
import mediapipe as mp

from activation import ActivationState, PoseStabilizer, classify_pose
from cursor import CursorController
from clicks import ClickController
from scrolling import ScrollController
from workspace_swipe import WorkspaceSwipeController
from event_log import EventLog, LoggedMouse
from calibration import CalibrationSettings, calibration_is_valid, run_guided_calibration
from launcher_window import show_launcher
from preview_window import FloatingPreview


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


def run_gesture_control() -> int:
    """Run one gesture-control session, then return to the launcher."""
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
        # Older calibration files stored a slower 80 ms filter.  Cap it so
        # existing users receive the responsive runtime without recalibrating.
        smoothing_seconds=min(settings.smoothing_seconds, 0.05),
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
    pose_stabilizer = PoseStabilizer()

    camera = open_camera()

    if not camera.isOpened():
        print(
            "Unable to open the camera. Check macOS camera permissions under "
            "System Settings > Privacy & Security > Camera.",
            file=sys.stderr,
        )
        return 1

    # The preview is intentionally small.  Processing 720p frames only adds
    # latency, so use a detector-friendly resolution and discard stale frames.
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
    camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    try:
        preview = FloatingPreview()
    except RuntimeError as error:
        camera.release()
        print(str(error), file=sys.stderr)
        return 1

    vision = mp.tasks.vision
    drawing = vision.drawing_utils
    drawing_styles = vision.drawing_styles

    log = EventLog(Path(__file__).resolve().parent / "logs")
    mouse = LoggedMouse(pyautogui, log)
    cursor.backend = clicks.backend = scrolling.backend = workspace_swipe.backend = mouse
    exit_reason = "normal"
    next_preview_at = 0.0
    print(f"Event log: {log.path}" if log.enabled else "Event logging unavailable")

    try:
        options = vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL_PATH)),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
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

                now = time.monotonic()
                hand_detected = bool(results.hand_landmarks and results.hand_world_landmarks)
                raw_pose = (
                    classify_pose(results.hand_world_landmarks[0])
                    if hand_detected else None
                )
                pose = pose_stabilizer.update(raw_pose, hand_detected, now)
                was_active = activation.active
                activation.update(pose, hand_detected, now)
                if activation.active and not was_active:
                    workspace_swipe.require_release()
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
                        palm_center = results.hand_landmarks[0][9]
                        swipe_point = (palm_center.x, palm_center.y)
                    scrolled = scrolling.update(
                        activation.active and pose == "two_fingers"
                        and not clicks.blocks_movement,
                        scroll_point, now,
                    )
                    swiped = workspace_swipe.update(
                        activation.active and pose == "open_palm"
                        and not clicks.blocks_movement,
                        swipe_point, now,
                    )
                    if swiped:
                        click_feedback = f"Workspace {swiped}"
                        feedback_until = now + 0.7
                        preview.follow_active_workspace()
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
                status = "ACTIVE" if activation.active else "INACTIVE · Hold open palm 1 sec"
                if moving:
                    status += " · Moving cursor"
                elif scrolling.axis:
                    status += " · Vertical scroll"
                elif clicks.right_click_progress:
                    status += " · Hold for right-click"
                if activation.active and now < feedback_until:
                    status += f" · {click_feedback}"
                if not hand_detected:
                    status = "INACTIVE · Show one hand"
                elif activation.active and pose is None:
                    status = "ACTIVE · Gesture not recognized"
                progress = max(activation.progress, clicks.right_click_progress)
                # Gesture detection and cursor dispatch must not wait for PIL
                # resizing/Tk drawing.  Keep UI events responsive every loop,
                # but render the small preview at a stable 15 FPS.
                preview.process_events()
                if now >= next_preview_at:
                    preview.update_frame(
                        frame,
                        status=status,
                        active=activation.active,
                        pose=pose,
                        progress=progress,
                    )
                    next_preview_at = now + 1 / 15

                if preview.closed:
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
                preview.close()
                cv2.destroyAllWindows()

    return 0


def main(argv=None) -> int:
    """Open the single-entry launcher and coordinate application modes."""
    args = parse_args(argv)
    if not MODEL_PATH.is_file():
        print("Missing hand_landmarker.task. Follow the model download step in README.md.", file=sys.stderr)
        return 1

    if args.calibrate:
        run_guided_calibration(MODEL_PATH, CALIBRATION_PATH)

    while True:
        try:
            choice = show_launcher(calibration_is_valid(CALIBRATION_PATH))
        except RuntimeError as error:
            print(str(error), file=sys.stderr)
            return 1

        if choice == "exit":
            return 0
        if choice == "calibrate":
            run_guided_calibration(MODEL_PATH, CALIBRATION_PATH)
            continue
        if choice == "start":
            if not calibration_is_valid(CALIBRATION_PATH):
                continue
            run_gesture_control()


if __name__ == "__main__":
    raise SystemExit(main())

