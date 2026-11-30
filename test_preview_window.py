"""Tests for preview text that do not require a graphical display."""

import unittest

from preview_window import GESTURE_GUIDE, format_pose


class PreviewWindowTests(unittest.TestCase):
    def test_guide_lists_only_supported_navigation_gestures(self):
        self.assertEqual(
            [action for action, _gesture in GESTURE_GUIDE],
            [
                "Move cursor",
                "Normal click",
                "Right-click",
                "Vertical scroll",
                "Switch workspace",
            ],
        )

    def test_guide_describes_distinct_click_fingers(self):
        guide = dict(GESTURE_GUIDE)
        self.assertIn("index finger", guide["Normal click"])
        self.assertIn("ring finger", guide["Right-click"])

    def test_format_pose_handles_missing_and_machine_labels(self):
        self.assertEqual(format_pose(None), "No hand detected")
        self.assertEqual(format_pose("two_fingers"), "Two fingers")


if __name__ == "__main__":
    unittest.main()
