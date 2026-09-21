# GestureControl

GestureControl is a CSE 518 prototype that uses a MacBook's built-in camera to translate discrete hand gestures into common macOS navigation actions. The goal is to evaluate whether webcam-based gestures can serve as an alternative when a trackpad or mouse is inconvenient or difficult to use.

## Planned interactions

| Interaction | Proposed gesture | macOS action |
| --- | --- | --- |
| Activate | Hold an open palm for one second | Enable gesture control |
| Deactivate | Hold a closed fist for one second | Disable gesture control |
| Move cursor | Extend and move the index finger | Move the pointer |
| Normal click | Briefly pinch the index finger and thumb | Left-click |
| Right-click | Briefly pinch the middle finger and thumb | Right-click |
| Vertical scroll | Extend two fingers and move up or down | Scroll vertically |
| Horizontal scroll | Extend two fingers and move left or right | Scroll horizontally |
| Click and select | Hold an index-thumb pinch while moving | Click and drag |
| Finish selection | Release the pinch | Release the left mouse button |

## Proposed stack

- Python
- OpenCV for webcam capture
- MediaPipe for hand-landmark detection
- NumPy for gesture calculations and smoothing
- PyAutoGUI or macOS Quartz events for cursor and mouse control

All processing is intended to run locally. The prototype does not require a paid API, cloud service, or external camera.

## Development plan

1. Capture and mirror the MacBook webcam feed.
2. Detect and display hand landmarks.
3. Add open-palm activation and fist deactivation.
4. Map the index fingertip to smoothed cursor movement.
5. Add left-click, right-click, and click-and-drag.
6. Add vertical and horizontal scrolling with axis locking.
7. Add confidence thresholds, cooldowns, and visible mode feedback.
8. Add calibration and interaction logging.
9. Evaluate task time, success rate, false activations, corrective actions, workload, and usability.

## macOS permissions

The application will require:

- Camera access for hand tracking.
- Accessibility access to generate system input events.

These permissions can be managed under **System Settings > Privacy & Security**.

## Safety requirements

- Gesture control starts inactive.
- Activation and deactivation poses must be held for approximately one second.
- Gestures must remain stable across multiple frames.
- A keyboard escape command must immediately deactivate control.
- Deactivation must release any held mouse button.
- The interface should always show the current mode.

## Status

Initial project planning and repository setup.
