"""Non-graphical checks for the single-entry launcher."""

import inspect
import unittest

from launcher_window import GESTURE_SUMMARY, LauncherWindow, show_launcher


class LauncherContentTests(unittest.TestCase):
    def test_launcher_does_not_require_calibration_state(self):
        self.assertEqual(list(inspect.signature(LauncherWindow).parameters), [])
        self.assertEqual(list(inspect.signature(show_launcher).parameters), [])

    def test_launcher_lists_the_five_supported_actions(self):
        self.assertEqual(
            [action for action, _gesture in GESTURE_SUMMARY],
            [
                "Move cursor",
                "Normal click",
                "Right-click",
                "Vertical scroll",
                "Switch workspace",
            ],
        )

    def test_launcher_describes_click_timing(self):
        summary = dict(GESTURE_SUMMARY)
        self.assertIn("release", summary["Normal click"])
        self.assertIn("0.7 seconds", summary["Right-click"])


if __name__ == "__main__":
    unittest.main()
