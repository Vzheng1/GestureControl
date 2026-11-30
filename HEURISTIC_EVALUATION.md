# Setup Interface Heuristic Evaluation

This inspection evaluates the setup flow against Nielsen's usability heuristics.
Severity uses a 0–4 scale: 0 is not a problem, 1 is cosmetic, 2 is minor, 3 is
major, and 4 is a usability catastrophe.

The most important later finding was that calibration itself imposed an
unnecessary precision burden: users had to reproduce narrowly captured poses,
and a failed check blocked access to the application. This was rated severity 3
for flexibility and efficiency of use. The final design removes the calibration
option and start gate, uses tolerant built-in thresholds, and ignores old saved
calibration values.

The table below retains earlier findings as design history; calibration-specific
improvements were superseded by removing that workflow from the application.

| Heuristic | Observed issue | Severity | Implemented improvement |
| --- | --- | ---: | --- |
| Visibility of system status | The interface showed only the current step and an empty progress bar, so overall progress was unclear. | 2 | Added a persistent eight-step tracker, sample or gesture-test progress, and a hand-status indicator. |
| Error prevention | Capture became available for any detected hand, even when the requested pointing, open-hand, or pinch pose was incorrect. | 3 | Added pose-specific validation and pauses capture when the required pose is lost. |
| User control and freedom | Completed steps advanced immediately and the final capture was saved without a review point. | 3 | Added Back, Redo last step, a review screen, and explicit Save calibration confirmation. |
| Consistency and standards | The white primary-button text became difficult to read because macOS rendered a native light button instead of the requested background color. | 3 | Uses dark text, a visible focus border, native-compatible states, and grouped actions. |
| Recognition rather than recall | Users had to remember how many steps remained and which poses were required. | 2 | Added labeled step markers and pose-specific correction messages. |
| Match with the real world | Generic “show one hand” feedback did not explain why a detected pose was rejected. | 2 | Feedback now names the needed correction, such as extending only the index finger. |
| Help users recover from errors | A poor capture could only be corrected by cancelling and restarting the entire wizard. | 3 | Users can return to earlier steps or redo the final step without losing all progress. |
| Help users recover from errors | A failed final validation closed the workflow and required another terminal command. | 3 | Failure now remains in the wizard with an explanation and a Try calibration again action that restarts at step 1. |
| Flexibility and efficiency of use | Mandatory calibration required gestures to be more exact than normal use and delayed access to the application. | 3 | Removed calibration and its start gate; Start is always available with tolerant built-in defaults. |
| User control and freedom | Closing calibration or the live preview immediately ended the current activity. | 3 | Back-to-menu and window-close actions now ask for confirmation before discarding progress or deactivating control. |
| Recognition rather than recall | Text described the expected calibration poses, but users had no visual reference. | 2 | Added custom programmatic pose diagrams for every step, review, success, and failure state. |
| Aesthetic and minimalist design | The maximized layout separated related actions across a very wide panel and left substantial unused space. | 2 | Related actions are grouped together, copy is shortened, and status information is organized into a compact hierarchy. |
| Help and documentation | Keyboard controls and local camera-data handling were not prominent. | 1 | Added persistent Space/Esc hints and a clear statement that frames remain local and are not saved. |

## Evaluation scope

This is an expert heuristic inspection, not a participant usability study. It
identifies likely usability problems and supports iterative redesign, but it
does not measure task performance or prove that all users will understand the
interface. A short think-aloud pilot remains useful for detecting issues that
the evaluator may miss.
