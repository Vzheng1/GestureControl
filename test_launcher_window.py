"""Non-graphical checks for the single-entry launcher."""

import unittest

from launcher_window import GESTURE_SUMMARY


class LauncherContentTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
