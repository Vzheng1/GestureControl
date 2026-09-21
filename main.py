"""Display webcam hand landmarks for the GestureControl prototype.

This milestone verifies camera access and MediaPipe tracking only. It does not
send mouse or keyboard events.
"""

from __future__ import annotations

import sys

import cv2
import mediapipe as mp


WINDOW_NAME = "GestureControl - Hand Tracking"


def open_camera() -> cv2.VideoCapture:
    """Open the built-in Mac camera, with a generic fallback."""
    camera = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)

    if not camera.isOpened():
        camera.release()
        camera = cv2.VideoCapture(0)

    return camera


def main() -> int:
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

    mp_hands = mp.solutions.hands
    drawing = mp.solutions.drawing_utils
    drawing_styles = mp.solutions.drawing_styles

    try:
        with mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            model_complexity=1,
            min_detection_confidence=0.6,
            min_tracking_confidence=0.6,
        ) as hands:
            while True:
                success, frame = camera.read()
                if not success:
                    print("Camera frame could not be read.", file=sys.stderr)
                    break

                # Mirror the feed so hand movement feels natural to the user.
                frame = cv2.flip(frame, 1)
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                rgb_frame.flags.writeable = False
                results = hands.process(rgb_frame)

                hand_detected = bool(results.multi_hand_landmarks)

                if results.multi_hand_landmarks:
                    for landmarks in results.multi_hand_landmarks:
                        drawing.draw_landmarks(
                            frame,
                            landmarks,
                            mp_hands.HAND_CONNECTIONS,
                            drawing_styles.get_default_hand_landmarks_style(),
                            drawing_styles.get_default_hand_connections_style(),
                        )

                status = "Hand detected" if hand_detected else "Show one hand"
                color = (80, 200, 120) if hand_detected else (80, 80, 230)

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
                    "Press Esc or Q to quit",
                    (24, 78),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (230, 230, 230),
                    2,
                    cv2.LINE_AA,
                )

                cv2.imshow(WINDOW_NAME, frame)
                key = cv2.waitKey(1) & 0xFF

                if key in (27, ord("q")):
                    break
    finally:
        camera.release()
        cv2.destroyAllWindows()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
