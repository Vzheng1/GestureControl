"""Non-graphical tests for calibration wizard content."""

import unittest

from calibration_window import CALIBRATION_STEPS
from pose_drawings import CALIBRATION_ILLUSTRATIONS


class CalibrationWindowContentTests(unittest.TestCase):
    def test_wizard_has_all_calibration_and_gesture_checks_in_order(self):
        self.assertEqual(
            [step.key for step in CALIBRATION_STEPS],
            [
                "cursor_top_left", "cursor_bottom_right", "released", "left_pinches",
                "left_click_test", "right_click_test", "scroll_test",
                "workspace_swipe_test",
            ],
        )

    def test_every_stage_has_separate_instruction_copy(self):
        for step in CALIBRATION_STEPS:
            self.assertTrue(step.short_label)
            self.assertTrue(step.title)
            self.assertTrue(step.instruction)
            self.assertTrue(step.hint)
            self.assertTrue(step.expected_pose)
            self.assertTrue(step.waiting_message)

    def test_steps_require_the_expected_pose_before_capture(self):
        self.assertEqual(
            [step.expected_pose for step in CALIBRATION_STEPS],
            [
                "pointing", "pointing", "open_palm", "pinch", "pinch", "pinch",
                "two_fingers", "open_palm",
            ],
        )

    def test_every_calibration_state_has_a_programmatic_illustration(self):
        expected = {step.key for step in CALIBRATION_STEPS}
        expected.update({"overview", "review", "success", "failure"})
        self.assertTrue(expected.issubset(CALIBRATION_ILLUSTRATIONS))


if __name__ == "__main__":
    unittest.main()
