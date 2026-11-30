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
| Horizontal workspace swipe | Show an open palm and swipe horizontally | Switch macOS Spaces with Control+Left/Right |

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

### Update an existing local copy

From the existing `GestureControl` folder:

```sh
git pull origin main
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

The dependency command is safe to rerun and installs anything added since the
previous version. Keep the existing `hand_landmarker.task`; it does not need to
be downloaded again unless it is missing.

## Run the application

One command opens the GestureControl home screen:

```sh
source .venv/bin/activate
python main.py
```

The home screen explains the project and lists all five supported gestures. It
has two main choices:

- **Calibrate** opens the guided setup process.
- **Start gesture control** opens the floating camera preview and enables the
  gesture controls.

On a device without a valid `calibration.json`, **Start gesture control** is
disabled. The home screen recommends calibration, and the user must complete
it successfully before control can begin. This prevents the application from
using generic thresholds that may not match the user's hand or camera setup.
Calibration files created for the former three-finger workspace gesture are
treated as outdated, so this version requires one new eight-step calibration.

Only `python main.py` is needed for normal use. The legacy
`python main.py --calibrate` option remains available for directly opening the
calibration wizard.

## User calibration

Calibration opens a dedicated, resizable wizard rather than the compact
picture-in-picture preview. The camera image remains unobstructed; the current
step, instructions, capture button, and progress bar appear in a separate panel
underneath the video. Hand landmarks remain visible so the user can confirm
that their hand is being tracked. Each step also includes a programmatically
drawn pose diagram showing the expected hand position; no generated images are
used.

The wizard guides the user through eight stages:

1. Point at a comfortable top-left position.
2. Point at a comfortable bottom-right position.
3. Hold a relaxed open hand.
4. Hold a thumb–index pinch while keeping the middle finger away.
5. Perform a quick pinch and release to verify normal clicking.
6. Hold the pinch for 0.7 seconds to verify right-clicking.
7. Show two fingers and move vertically to verify scrolling.
8. Show an open palm and move horizontally to verify workspace switching.

Select **Capture this pose** or press Space to collect the static calibration
samples. The final four stages actively check the timing or direction of each
gesture and advance only after it is recognized. The capture button remains
disabled until the required starting pose is visible. An eight-step tracker,
progress indicator, and hand-status message show progress. **Back** repeats an
earlier stage, and the review screen allows the last check to be repeated before
**Save calibration** replaces existing settings. **Back to menu**, Esc, Q, or
closing the window asks for confirmation before ending calibration.

If the collected positions or pinch distances fail validation, the wizard stays
open and explains the problem. **Try calibration again** restarts at the first
step without requiring another terminal command. Existing settings are not
replaced by a failed or cancelled attempt. Medians reduce landmark jitter.
Pinch distances are normalized by palm length, and separate close/release
thresholds provide hysteresis.

After a successful save, **Return to menu** closes calibration and restores the
home screen. The Start button is then enabled.

The interface was inspected using Nielsen's usability heuristics. Findings,
severity ratings, and the resulting design changes are documented in
[`HEURISTIC_EVALUATION.md`](HEURISTIC_EVALUATION.md).

Successful calibration creates local `calibration.json`. The file is excluded
from Git because it is specific to the user and physical setup. Missing,
incomplete, malformed, or unsafe settings keep the Start button disabled.

## Gesture control session

### Floating preview and gesture guide

GestureControl opens a small picture-in-picture camera window instead of a
full-size instruction screen. The preview:

- Stays above the browser and other normal application windows.
- Can be dragged to another part of the screen and resized from its edges.
- Shows the mirrored camera feed and hand landmarks without a large text panel
  covering the image.
- Includes a **Hide gestures / Show gestures** control beneath the video.
- Includes **Back to menu** at all times.
- Keeps the five supported gestures in a collapsible reference list.
- Follows the user across macOS Spaces and full-screen applications through
  the installed Cocoa window integration.

The preview uses macOS's floating picture-in-picture window level and joins all
Spaces. Switching desktops—whether with GestureControl, the keyboard, or the
trackpad—therefore keeps the live camera view and gesture feedback visible. It
does not need to be reopened or manually dragged to the destination Space.
The small PiP status beside **Hide gestures** reports whether native all-app and
all-Spaces attachment succeeded. **PiP: all apps & Spaces** is the expected
state before entering full-screen Chrome, VS Code, or another application.

Choosing **Back to menu**, closing the preview, or pressing Esc/Q while it has
keyboard focus opens a confirmation dialog. Confirming deactivates all gesture
controllers, stops the camera session, and returns to the home screen. Keep the
preview away from the area being targeted so it does not cover browser controls.

### Safety activation

- Hold an open palm for one continuous second to activate.
- Hold a fist for one second to deactivate.
- Losing hand tracking immediately deactivates control.
- Esc or Q requests confirmation before deactivating and returning to the menu.
- Moving the physical pointer into a primary-screen corner triggers PyAutoGUI's
  fail-safe on the next generated action.

The session intentionally begins inactive. The preview displays **INACTIVE ·
Hold open palm 1 sec** and repeats that instruction above the gesture list so
the required activation step is visible without opening this README.

### Cursor movement

Extend only the index finger. The calibrated camera region maps to the primary
display with time-based smoothing. Other poses pause movement. The runtime uses
a low-latency filter and bridges very short landmark dropouts so normal tracking
jitter does not repeatedly stop and restart the pointer.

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

Show an open palm and, after activation, swipe clearly left or right. The
activation palm must first be lowered or changed before a swipe can begin, which
prevents activation from accidentally switching workspaces. One swipe sends one
Control+Left/Right command. Lower or change the hand before another swipe.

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
- Open-palm workspace swipes, direction, activation separation, and rearming
- Calibration derivation, persistence, validation, and controller settings
- Calibration step content and expected-pose requirements
- Saved-calibration gating for the launcher
- Launcher gesture content and calibration illustration coverage
- Event logging and logging failure isolation

Camera quality, macOS permissions, and real operating-system behavior require
manual testing on a MacBook.

## Runtime troubleshooting

If the hand landmarks appear but actions do not occur, first check the status
at the top of the preview. GestureControl starts inactive; hold an open palm
until the status changes to **ACTIVE**, then perform a navigation gesture. The
pose label identifies what the detector currently recognizes.

If landmarks do not appear, improve front lighting, keep the complete hand in
frame, and confirm Camera permission. If landmarks appear and the status is
active but macOS ignores cursor, click, or keyboard actions, confirm
Accessibility permission for the exact Terminal or IDE that launched Python.
After changing a privacy permission, fully quit and reopen that application.

The runtime processes a 640-pixel camera feed and renders the picture-in-picture
preview at 15 FPS independently from gesture dispatch. This prevents preview
resizing from delaying cursor updates. Cocoa support keeps the preview above
normal windows and visible across Spaces; rerun `python -m pip install -r
requirements.txt` after updating so that macOS dependency is present.

If the Python process exits with a native segmentation fault while opening the
preview, first update to the latest version. As a diagnostic fallback, run
`GESTURECONTROL_SAFE_PREVIEW=1 python main.py`. Safe preview mode keeps the Tk
window above ordinary windows but disables the optional Cocoa all-Spaces
integration. It does not disable gesture recognition or camera processing.

If the preview remains visible over ordinary windows but disappears only in a
full-screen application, check the PiP status in the preview. Pull the latest
version and reinstall requirements if it does not say **all apps & Spaces**.
The native configuration uses macOS's status-window level plus the collection
behaviors for joining every Space and other applications' full-screen Spaces.

## Planned evaluation

The primary evaluation is a task-based heuristic inspection of calibration and
normal operation. Reviewers complete cursor, click, right-click, scroll, and
workspace-switch tasks; identify violations of visibility, user control,
consistency, recognition, error prevention, and recovery; and assign each issue
a 0–4 severity rating. A short think-aloud pilot can supplement the inspection,
but should not be presented as statistically significant user-study evidence.

## Current status

The reduced five-function gesture set, single-entry home screen, first-time
calibration gate, eight-step gesture-verification wizard, confirmation
dialogs, resizable floating preview, collapsible gesture guide, local event
logging, low-latency preview processing, stabilized pose recognition, and 50
unit tests are implemented. Live MacBook verification, pilot
heuristic inspection, and the final research report remain.
