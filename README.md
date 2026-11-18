# GestureControl

GestureControl is a CSE 518 research prototype that uses a MacBook's built-in
camera for a small set of touchless laptop navigation actions. The project asks
whether webcam gestures can serve as a situational alternative to trackpad input
when contact with the laptop is inconvenient.

The system runs locally and does not record or upload camera frames.

## Interaction set

| Function | Gesture | macOS action |
| --- | --- | --- |
| Move cursor | Extend and move the index finger | Move the pointer |
| Normal click | Brief thumb–index pinch | Left-click on release |
| Right-click | Hold the same thumb–index pinch for 0.7 seconds | Open the context menu |
| Vertical scroll | Extend index and middle fingers and move vertically | Scroll up or down |
| Horizontal workspace swipe | Extend index, middle, and ring fingers and swipe horizontally | Switch macOS Spaces with Control+Left/Right |

Open-palm activation, fist deactivation, tracking-loss deactivation, Esc/Q, and
PyAutoGUI's corner fail-safe are safety controls rather than evaluated
navigation functions.

The horizontal gesture switches macOS workspaces, desktops, or full-screen
applications. It does not select individual application windows.

## Technology

- Python
- OpenCV for webcam capture
- MediaPipe Hand Landmarker for 21-point hand tracking
- NumPy for MediaPipe compatibility
- PyAutoGUI for macOS pointer, scrolling, click, and keyboard events

No paid API, server, cloud service, or external camera is required.

## Setup

Python 3.13 is supported by the pinned MediaPipe version.

```sh
git clone https://github.com/Vzheng1/GestureControl.git
cd GestureControl
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
curl -L --fail -o hand_landmarker.task \
  https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task
```

Grant the terminal or IDE access under:

- **System Settings > Privacy & Security > Camera**
- **System Settings > Privacy & Security > Accessibility**

The model is downloaded once. Gesture recognition runs locally afterward.

## User calibration

Run calibration before a study session or when the user, camera position, or
lighting changes:

```sh
.venv/bin/python main.py --calibrate
```

Calibration opens a dedicated, resizable wizard rather than the compact
picture-in-picture preview. The camera image remains unobstructed; the current
step, instructions, capture button, and progress bar appear in a separate panel
underneath the video. Hand landmarks remain visible so the user can confirm
that their hand is being tracked.

The wizard guides the user through four stages:

1. Point at a comfortable top-left position.
2. Point at a comfortable bottom-right position.
3. Hold a relaxed open hand.
4. Hold a thumb–index pinch while keeping the middle finger away.

Select **Capture this pose** or press Space to collect 30 valid frames for each
stage. The capture button remains disabled until the requested pointing,
open-hand, or pinch pose is recognized. A four-step tracker, sample counter, and
hand-status message show progress. **Back** repeats an earlier stage, and a
review screen allows the final pinch to be repeated before **Save calibration**
replaces existing settings. Esc, Q, or **Cancel** exits without saving. Medians
reduce landmark jitter. Pinch distances are normalized by palm length, and
separate close/release thresholds provide hysteresis.

The interface was inspected using Nielsen's usability heuristics. Findings,
severity ratings, and the resulting design changes are documented in
[`HEURISTIC_EVALUATION.md`](HEURISTIC_EVALUATION.md).

Successful calibration creates local `calibration.json`. The file is excluded
from Git because it is specific to the user and physical setup. Missing,
malformed, or unsafe settings fall back to validated defaults.

## Run

```sh
source .venv/bin/activate
python main.py
```

### Floating preview and gesture guide

GestureControl opens a small picture-in-picture camera window instead of a
full-size instruction screen. The preview:

- Stays above the browser and other normal application windows.
- Can be dragged to another part of the screen and resized from its edges.
- Shows the mirrored camera feed and hand landmarks without a large text panel
  covering the image.
- Includes a **Hide gestures / Show gestures** control beneath the video.
- Keeps the five supported gestures in a collapsible reference list.
- Follows the user across macOS Spaces when the Cocoa window integration is
  available.

Closing the preview or pressing Esc/Q while it has keyboard focus deactivates
gesture control and exits. Keep the preview away from the area being targeted
so it does not cover browser controls.

### Safety activation

- Hold an open palm for one continuous second to activate.
- Hold a fist for one second to deactivate.
- Losing hand tracking immediately deactivates control.
- Esc or Q deactivates and exits while the camera window has focus.
- Moving the physical pointer into a primary-screen corner triggers PyAutoGUI's
  fail-safe on the next generated action.

### Cursor movement

Extend only the index finger. The calibrated camera region maps to the primary
display with time-based smoothing. Other poses pause movement.

### Left- and right-click

Keep the middle fingertip away from the thumb and pinch the thumb and index:

- Release after 0.10–0.70 seconds for a left-click.
- Continue holding to 0.70 seconds for one right-click.

The feedback bar shows long-pinch progress. Releasing after a right-click does
not also generate a left-click. A stable release and cooldown are required
before the next click.

### Vertical scrolling

Extend the index and middle fingers, curl the ring and little fingers, and move
vertically. A dead zone ignores jitter, and horizontal or diagonal movement does
not create scrolling.

### Workspace swiping

Extend the index, middle, and ring fingers while curling the little finger.
After a brief hold, swipe clearly left or right. One swipe sends one
Control+Left/Right command. Lower or change the fingers before another swipe.

Because the camera image is mirrored, a hand swipe left sends Control+Right so
the visible workspace follows the hand movement.

## Feedback and event logs

The floating preview displays the active/inactive state, recognized pose,
current interaction mode, activation or right-click hold progress, and recent
click or workspace feedback. Detailed instructions are kept in the collapsible
guide below the video instead of being drawn over the camera feed.

Each camera session creates `logs/session-*.jsonl`. Logs include timestamps,
activation and pose changes, cursor samples, clicks, vertical scroll steps,
workspace commands, errors, and exit reason. Logs confirm that an operating
system command was dispatched; they do not independently prove task success.
No images, video, or screenshots are recorded.

## Tests

```sh
.venv/bin/python -m unittest discover -v
```

Tests cover:

- Pose recognition and activation timing
- Cursor mapping, bounds, and smoothing
- Short-pinch left-click and long-pinch right-click
- Click hysteresis, cooldowns, and cancellation
- Vertical-only scrolling
- Three-finger workspace swipes, direction, and rearming
- Calibration derivation, persistence, validation, and controller settings
- Calibration step content and expected-pose requirements
- Event logging and logging failure isolation

Camera quality, macOS permissions, and real operating-system behavior require
manual testing on a MacBook.

## Planned evaluation

The primary evaluation is a task-based heuristic inspection of calibration and
normal operation. Reviewers complete cursor, click, right-click, scroll, and
workspace-switch tasks; identify violations of visibility, user control,
consistency, recognition, error prevention, and recovery; and assign each issue
a 0–4 severity rating. A short think-aloud pilot can supplement the inspection,
but should not be presented as statistically significant user-study evidence.

## Current status

The reduced five-function gesture set, safety controls, per-user calibration,
resizable floating preview, collapsible gesture guide, local event logging, and
unit tests are implemented. Live MacBook verification, pilot testing,
participant evaluation, statistical analysis, and the final research report
remain.
