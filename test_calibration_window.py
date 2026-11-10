"""Non-graphical tests for calibration wizard content."""

import unittest

from calibration_window import CALIBRATION_STEPS


class CalibrationWindowContentTests(unittest.TestCase):
    def test_wizard_has_the_four_required_stages_in_order(self):
        self.assertEqual(
            [step.key for step in CALIBRATION_STEPS],
            ["cursor_top_left", "cursor_bottom_right", "released", "left_pinches"],
        )

    def test_every_stage_has_separate_instruction_copy(self):
        for step in CALIBRATION_STEPS:
            self.assertTrue(step.title)
            self.assertTrue(step.instruction)
            self.assertTrue(step.hint)


if __name__ == "__main__":
    unittest.main()
