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
| Normal click | Brief thumb–index pinch and release | Left-click |
| Right-click | Hold the thumb–index pinch for 0.7 seconds | Open the context menu |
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

## System design

GestureControl separates camera tracking, gesture interpretation, operating-system
actions, and interface feedback so that each part can be changed and tested
independently.

```mermaid
flowchart TD
    A[MacBook camera] --> B[OpenCV frame capture]
    B --> C[MediaPipe Hand Landmarker]
    C --> D[Pose stabilization and activation]
    D --> E{Active gesture mode}
    E --> F[Cursor controller]
    E --> G[Click controller]
    E --> H[Scroll controller]
    E --> I[Workspace swipe controller]
    F --> J[Logged PyAutoGUI backend]
    G --> J
    H --> J
    I --> J
    J --> K[macOS input events]
    J --> L[Local JSONL event log]
    C --> M[Floating preview]
    D --> M
```

The application has two interface states:

1. `launcher_window.py` displays the home screen and starts or quits the
   application.
2. `main.py` opens the camera and floating preview, runs gesture recognition,
   and returns to the launcher when the session ends.

During a gesture-control session, each camera frame follows this path:

1. OpenCV reads and mirrors a 640×360 camera frame. Buffering is limited so an
   older frame does not delay the current gesture.
2. MediaPipe detects one hand and returns image landmarks for screen movement
   plus world landmarks for pose and pinch measurements.
3. `activation.py` classifies the hand pose, bridges very short recognition
   gaps, and decides whether control is active.
4. `main.py` sends the current landmarks, pose, and timestamp to the independent
   cursor, click, scroll, and workspace controllers.
5. A controller emits an action only when its pose, timing, direction, release,
   and cooldown rules are satisfied.
6. `LoggedMouse` sends the action through PyAutoGUI and records the dispatched
   event without saving the camera image.
7. `preview_window.py` displays the latest frame and recognition state at up to
   15 FPS. Gesture processing continues on every camera loop and does not wait
   for a preview redraw.

### Intent and error prevention

The controllers are deliberately stateful rather than simple pose-to-command
mappings. An open palm must be held before the system becomes active. Losing
tracking immediately deactivates control, and the activation palm must be
released before it can begin a workspace swipe. Clicks use separate close and
release distances, a stable-release period, and a cooldown. Scroll and workspace
gestures require movement primarily along the intended axis. These layers reduce
incidental activation and repeated commands without requiring calibration.

The floating preview is part of the interaction architecture rather than a
separate debug display. It communicates whether tracking and control are active,
which pose is recognized, and whether a timed action is in progress. On macOS,
the optional Cocoa integration keeps the preview above other applications and
attached to all Spaces, including full-screen Spaces.

## Code structure

| File | Responsibility |
| --- | --- |
| `main.py` | Application entry point and runtime coordinator. Opens the camera, creates MediaPipe and controller objects, processes frames, routes gestures, updates feedback, and returns to the launcher. |
| `launcher_window.py` | Calibration-free home screen containing the gesture summary and Start/Quit actions. |
| `preview_window.py` | Resizable picture-in-picture camera preview, status feedback, collapsible help, confirmation flow, and macOS all-Spaces integration. |
| `activation.py` | Hand-pose classification, short-gap pose stabilization, and timed open-palm activation/fist deactivation. |
| `cursor.py` | Maps the index fingertip from camera coordinates to screen coordinates and applies time-based smoothing. |
| `clicks.py` | Measures normalized thumb–index pinch distance and distinguishes a released short pinch from a held right-click pinch. |
| `scrolling.py` | Recognizes two-finger vertical movement, rejects jitter and diagonal movement, and converts displacement into scroll steps. |
| `workspace_swipe.py` | Recognizes one open-palm horizontal swipe, reverses the mirrored camera direction, and rearms only after release. |
| `event_log.py` | Writes local JSONL session events and wraps PyAutoGUI so successful commands can be logged without recording video. |
| `pose_drawings.py` | Programmatic hand-pose illustrations retained for the older calibration interface. It is not used by the current runtime. |
| `calibration.py` | Legacy calibration settings and gesture-verification logic. `main.py` uses its validated default values but does not load saved user calibration. |
| `calibration_window.py` | Legacy guided-calibration interface retained for design history and regression tests; it is not opened by the current launcher. |
| `test_*.py` | Unit tests for pose and activation logic, controllers, interfaces, logging, default settings, and retained calibration behavior. |
| `requirements.txt` | Pinned Python dependencies for camera tracking, automation, image display, and the macOS floating-window integration. |

The controller modules accept an injected backend instead of importing
PyAutoGUI directly. The live application supplies `LoggedMouse`, while tests can
supply a fake backend and verify generated actions without moving the real
pointer. This keeps recognition rules independent from macOS side effects.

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

The home screen explains the project, lists all five supported gestures, and
offers **Start gesture control** or **Quit**. Start is immediately available;
there is no calibration step or first-time setup gate.

GestureControl uses tolerant built-in cursor, pinch, and scrolling thresholds
so gestures do not have to reproduce narrowly recorded poses. Pose stabilization,
pinch hysteresis, and action cooldowns still reduce accidental activations. Any
`calibration.json` left by an older version is ignored and does not need to be
deleted.

The interface changes were reviewed using Nielsen's usability heuristics.
Findings and the resulting decision to remove calibration are documented in
[`HEURISTIC_EVALUATION.md`](HEURISTIC_EVALUATION.md).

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

Extend only the index finger. A forgiving built-in camera region maps to the
primary display with time-based smoothing. Other poses pause movement. The runtime uses
a low-latency filter and bridges very short landmark dropouts so normal tracking
jitter does not repeatedly stop and restart the pointer.

### Left- and right-click

Keep the middle finger away from the thumb and pinch the thumb and index:

- Release after at least 0.1 seconds but before 0.7 seconds for a left-click.
- Continue holding the same pinch for 0.7 seconds for a right-click.

The preview shows progress while the pinch is held. A right-click fires as soon
as the hold finishes; releasing afterward does not also generate a left-click.
A stable release and cooldown are required before the next click.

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
current interaction mode, activation or click recognition progress, and recent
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
- Short thumb–index pinch left-click and held thumb–index pinch right-click
- Click hysteresis, cooldowns, and cancellation
- Vertical-only scrolling
- Open-palm workspace swipes, direction, activation separation, and rearming
- Built-in controller defaults and threshold validation
- Launcher gesture content and calibration-free startup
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

The primary evaluation is a task-based heuristic inspection of setup and normal
operation. Reviewers complete cursor, click, right-click, scroll, and
workspace-switch tasks; identify violations of visibility, user control,
consistency, recognition, error prevention, and recovery; and assign each issue
a 0–4 severity rating. A short think-aloud pilot can supplement the inspection,
but should not be presented as statistically significant user-study evidence.

## Current status

The reduced five-function gesture set, calibration-free home screen, tolerant
built-in thresholds, confirmation dialogs, resizable floating preview,
collapsible gesture guide, local event logging, low-latency preview processing,
and stabilized pose recognition are implemented. The heuristic evaluation and
final research report are complete; a small formative pilot can still supplement
the evaluation.
