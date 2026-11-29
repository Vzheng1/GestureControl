import unittest

from workspace_swipe import WorkspaceSwipeController


class Keyboard:
    def __init__(self):
        self.events = []

    def hotkey(self, *keys):
        self.events.append(keys)


class WorkspaceSwipeTests(unittest.TestCase):
    def setUp(self):
        self.keyboard = Keyboard()
        self.swipe = WorkspaceSwipeController(self.keyboard)

    def perform(self, end_x):
        self.swipe.update(True, (0.5, 0.5), 0)
        self.swipe.update(True, (0.5, 0.5), 0.11)
        return self.swipe.update(True, (end_x, 0.5), 0.20)

    def test_left_and_right_hand_swipes_map_to_mac_workspaces(self):
        self.assertEqual(self.perform(0.35), "right")
        self.assertEqual(self.keyboard.events, [("ctrl", "right")])
        self.setUp()
        self.assertEqual(self.perform(0.65), "left")
        self.assertEqual(self.keyboard.events, [("ctrl", "left")])

    def test_one_action_per_swipe_requires_neutral_rearm(self):
        self.perform(0.35)
        self.swipe.update(True, (0.20, 0.5), 0.30)
        self.assertEqual(len(self.keyboard.events), 1)
        self.swipe.update(False, None, 0.31)
        self.swipe.update(False, None, 0.47)
        self.swipe.update(True, (0.5, 0.5), 0.50)
        self.swipe.update(True, (0.5, 0.5), 0.61)
        self.swipe.update(True, (0.65, 0.5), 0.70)
        self.assertEqual(len(self.keyboard.events), 2)

    def test_activation_palm_must_be_released_before_swiping(self):
        self.swipe.require_release()
        self.assertIsNone(self.swipe.update(True, (0.5, 0.5), 0.0))
        self.assertIsNone(self.swipe.update(True, (0.3, 0.5), 0.2))
        self.assertEqual(self.keyboard.events, [])
        self.swipe.update(False, None, 0.21)
        self.swipe.update(False, None, 0.37)
        self.swipe.update(True, (0.5, 0.5), 0.40)
        self.swipe.update(True, (0.5, 0.5), 0.51)
        self.assertEqual(self.swipe.update(True, (0.35, 0.5), 0.60), "right")

    def test_short_slow_diagonal_disabled_and_invalid_swipes_are_ignored(self):
        self.swipe.update(True, (0.5, 0.5), 0)
        self.swipe.update(True, (0.40, 0.5), 0.05)
        self.swipe.update(True, (0.35, 0.65), 0.20)
        self.swipe.update(True, (0.5, 0.5), 1.20)
        self.swipe.update(False, None, 1.30)
        self.swipe.update(True, (float("nan"), 0.5), 1.40)
        self.assertEqual(self.keyboard.events, [])


if __name__ == "__main__":
    unittest.main()
