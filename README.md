# GestureControl

GestureControl is a CSE 518 prototype that uses a MacBook's built-in camera to translate discrete hand gestures into common macOS navigation actions. The goal is to evaluate whether webcam-based gestures can serve as an alternative when a trackpad or mouse is inconvenient or difficult to use.

## Planned interactions

| Interaction | Proposed gesture | macOS action |
| --- | --- | --- |
| Activate | Hold an open palm for one second | Enable gesture control |
| Deactivate | Hold a closed fist for one second | Disable gesture control |
| Move cursor | Extend and move the index finger | Move the pointer |
| Normal click | Briefly pinch the index finger and thumb | Left-click |
| Right-click | Briefly pinch the index and middle fingers together against the thumb | Right-click |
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

## Run hand tracking

Use Python 3.13 and run these commands from the project directory:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
curl -L --fail -o hand_landmarker.task https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task
python main.py
```

The model download is required only once. Tracking runs locally afterward.
For an existing installation, run `source .venv/bin/activate` before
`python main.py`, or use `.venv/bin/python main.py` directly. In your IDE,
select `.venv/bin/python` as the Python interpreter. Press Esc or Q to quit.

This implementation uses MediaPipe's Hand Landmarker Tasks API; the older
`mp.solutions.hands` API is unavailable in the installed MediaPipe version.
Install only `opencv-contrib-python`, as MediaPipe requires it and both OpenCV
packages provide the same `cv2` module.

## User calibration

Run the guided calibration before the first study session or whenever the camera
position, lighting, or user changes:

```sh
.venv/bin/python main.py --calibrate
```

The camera walks through five stages: comfortable cursor top-left, comfortable
cursor bottom-right, released hand, left-click pinch, and right-click pinch.
Press Space to collect 30 frames for each stage; Esc or Q cancels without
replacing the existing settings. Successful calibration creates a local
`calibration.json` containing cursor bounds and personalized pinch thresholds.
The file is excluded from Git because it is specific to the user and setup.

Normal runs load this file automatically. If it is missing, malformed, or unsafe,
the application falls back to validated defaults. Re-run calibration for every
study participant and keep the MacBook/camera position fixed during that person's
trial.

## Activation controls

The application starts **INACTIVE**. Hold an open palm with all fingers extended
and your thumb spread for one continuous second to switch to **ACTIVE**. Hold
a closed fist for one second to deactivate. The camera overlay shows the current
state, the next gesture, and hold progress. Changing pose resets the timer.

Losing hand tracking immediately deactivates control. A gap longer than 0.25
seconds between tracking updates also resets activation. Esc or Q deactivates
and quits while the camera window has focus.

Run the activation tests with `.venv/bin/python -m unittest -v test_activation`.

## Cursor movement

Install updated dependencies with `.venv/bin/python -m pip install -r requirements.txt`.
After activating, extend your index finger and curl your middle, ring, and little
fingers to move the cursor. Other poses pause movement immediately, including
the fist used for deactivation. The thumb position does not affect pointing.

The central 70% of the mirrored camera image maps to the primary display,
with a one-pixel screen inset. Exponential smoothing uses elapsed time with an
80 ms time constant to reduce jitter. Movement resumes from the current mouse
position after a pause. The overlay indicates when the cursor is moving.

Enable Accessibility permission for the terminal or IDE running the application
under **System Settings > Privacy & Security > Accessibility**. Camera permission
is also required. If permission is missing, tracking may work without cursor movement.
Moving the mouse manually to a primary-screen corner triggers PyAutoGUI's
fail-safe on the next movement attempt and exits the application.

Run all tests with `.venv/bin/python -m unittest discover -v`.

## Left and right clicks

While ACTIVE, briefly pinch your thumb and index fingertip for a left click,
or pinch both your index and middle fingertips against your thumb together for
a right click. For left-click, keep the middle fingertip away from the thumb.
A thumb–middle pinch alone does not click. Clicks occur at the current
cursor position; movement pauses while either fingertip is near the thumb.

Brief left pinches click on release after 100–500 ms; right pinches click after
100 ms. Separate both fingertips from the thumb
for at least 80 ms before the first click and between clicks. Holding a pinch
starts a drag for the left gesture and produces only one click for the right
gesture, with a 300 ms cooldown between clicks. A fist never
clicks. Tracking loss or a stalled frame clears pending clicks and requires
a fresh release. The overlay briefly shows which button clicked.

Pinch distances use palm length as the scale (close: 0.25, release: 0.40).
These thresholds may need adjustment for individual hands or camera angles.
The corner fail-safe also applies to clicks. Esc/Q requires camera-window focus;
clicking another application can move keyboard focus away from that window.

## Click and drag

While ACTIVE, position the pointer, then hold a thumb–index pinch with the
middle finger away from the thumb for 0.5 seconds. The overlay shows DRAGGING.
Move your pinched hand to drag using the same smoothed index-tip mapping.
Separate thumb and index to release the left mouse button and drop the item.
A brief pinch still left-clicks on release; starting a drag does not send an
extra click first. The thumb–index–middle right-click gesture is unchanged.

Tracking loss, a frame gap over 0.25 seconds, deactivation, a fist, adding the
middle finger to the pinch, or application exit releases the held button.
Release both fingertips before starting another gesture. The corner fail-safe
also releases the button before exiting. Esc/Q works when the camera window
has keyboard focus.

## Two-finger scrolling

While ACTIVE, extend index and middle fingers, curl ring and little fingers,
and keep the thumb away from both fingertips. Hold the pose for 120 ms, then
move vertically or horizontally. Up/down scrolls up/down; left/right scrolls
left/right. The first clear movement locks the axis until you lower your
fingers or change pose. The cursor stays stationary during scrolling.

A 2.5% camera-frame dead zone ignores small movement before axis selection.
Diagonal movement waits for a clear dominant axis. Scroll output follows hand
displacement, stops when your hand stops, and is limited to eight wheel units
per update. Pinches, dragging, tracking loss, and deactivation stop scrolling.
Actual scroll distance depends on the target application.

## Gesture feedback and event logs

The camera panel shows activation state, recognized pose, cursor movement,
dragging, locked scroll axis, recent clicks, and logging availability. The
progress bar shows the activation/deactivation hold or the pending drag hold.

Each run that opens the camera creates a local `logs/session-*.jsonl` file;
the terminal prints its path. Each line is a JSON event with a UTC timestamp
and elapsed session time. Events include activation, tracking and pose changes,
interaction mode, clicks, mouse-button presses/releases, scroll axis/steps,
sampled cursor positions (at most 10 per second), errors, and session exit reason.
Mouse records indicate successful API dispatch, not confirmation that the
target application acted on them. No camera frames or screenshots are recorded.

Logs are excluded from Git and remain local. Delete old files in `logs/` when
no longer needed. If writing fails, the terminal reports the error and the
panel shows logging OFF; mouse control and button-release cleanup continue.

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

Webcam capture, hand-landmark visualization, timed gesture activation,
smoothed cursor movement, left/right pinch clicks, click-and-drag,
vertical/horizontal scrolling, gesture feedback, local event logging, and a
guided per-user calibration flow are implemented. Unit tests cover gesture
controllers, logging, calibration persistence and derivation, invalid settings,
and calibrated controller behavior. Live-camera usability and participant
evaluation remain part of the study plan.
