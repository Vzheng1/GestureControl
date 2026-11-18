import unittest
from types import SimpleNamespace

from clicks import ClickController, pinch_distances


def landmarks(index=0.8, middle=0.8):
    points = [SimpleNamespace(x=0, y=0, z=0) for _ in range(21)]
    points[9] = SimpleNamespace(x=0, y=1, z=0)
    points[8] = SimpleNamespace(x=index, y=0, z=0)
    points[12] = SimpleNamespace(x=0, y=middle, z=0)
    return points


class Mouse:
    def __init__(self):
        self.clicks = []

    def click(self, button):
        self.clicks.append(button)


class ClickTests(unittest.TestCase):
    def setUp(self):
        self.mouse = Mouse()
        self.controller = ClickController(self.mouse)

    def update(self, now, index=0.8, middle=0.8, active=True, pose=None):
        return self.controller.update(active, pose, landmarks(index, middle), now)

    def arm(self, start=0):
        self.update(start)
        self.update(start + 0.09)

    def test_short_pinch_left_clicks_on_release(self):
        self.arm()
        self.update(0.10, index=0.1)
        self.assertEqual(self.update(0.30), "left")
        self.assertEqual(self.mouse.clicks, ["left"])

    def test_long_pinch_right_clicks_once_without_left_click(self):
        self.arm()
        self.update(0.10, index=0.1)
        self.update(0.30, index=0.1)
        self.update(0.50, index=0.1)
        self.update(0.70, index=0.1)
        self.assertEqual(self.update(0.81, index=0.1), "right")
        self.assertIsNone(self.update(0.90, index=0.1))
        self.assertIsNone(self.update(1.00))
        self.assertEqual(self.mouse.clicks, ["right"])

    def test_too_short_initial_and_middle_finger_pinches_do_not_click(self):
        self.arm()
        self.update(0.10, index=0.1)
        self.update(0.15)
        self.arm(0.3)
        self.update(0.40, index=0.1, middle=0.1)
        self.update(1.20, index=0.1, middle=0.1)
        self.update(1.30)
        self.assertEqual(self.mouse.clicks, [])

    def test_loss_stall_fist_and_inactive_cancel_pending_click(self):
        for reason in ("loss", "stall", "fist", "inactive"):
            with self.subTest(reason=reason):
                self.setUp()
                self.arm()
                self.update(0.10, index=0.1)
                if reason == "loss":
                    self.controller.update(True, None, None, 0.30)
                elif reason == "stall":
                    self.update(1.0, index=0.1)
                elif reason == "fist":
                    self.update(0.30, index=0.1, middle=0.1, pose="fist")
                else:
                    self.update(0.30, index=0.1, active=False)
                self.update(1.10)
                self.assertEqual(self.mouse.clicks, [])

    def test_release_hysteresis_and_rearming_prevent_repeats(self):
        self.arm()
        self.update(0.10, index=0.1)
        self.update(0.30)
        self.update(0.31, index=0.1)
        self.update(0.50)
        self.assertEqual(self.mouse.clicks, ["left"])
        self.update(0.60)
        self.update(0.70, index=0.1)
        self.update(0.90)
        self.assertEqual(self.mouse.clicks, ["left", "left"])

    def test_progress_and_movement_blocking(self):
        self.arm()
        self.update(0.10, index=0.1)
        self.update(0.30, index=0.1)
        self.update(0.45, index=0.1)
        self.assertAlmostEqual(self.controller.right_click_progress, 0.5)
        self.assertTrue(self.controller.blocks_movement)
        self.update(0.50)
        self.assertFalse(self.controller.blocks_movement)

    def test_geometry_scale_invariance_and_invalid_input(self):
        points = landmarks(0.2, 0.7)
        scaled = [SimpleNamespace(x=p.x * -3 + 2, y=p.y * 3 + 4, z=p.z * 3)
                  for p in points]
        for a, b in zip(pinch_distances(points), pinch_distances(scaled)):
            self.assertAlmostEqual(a, b)
        self.assertIsNone(pinch_distances([]))
        points[4].x = float("nan")
        self.assertIsNone(pinch_distances(points))

    def test_custom_thresholds_and_invalid_configuration(self):
        controller = ClickController(self.mouse, close=0.15, release=0.30)
        controller.update(True, None, landmarks(), 0)
        controller.update(True, None, landmarks(), 0.09)
        controller.update(True, None, landmarks(0.12, 0.5), 0.10)
        self.assertEqual(controller.update(True, None, landmarks(), 0.30), "left")
        with self.assertRaises(ValueError):
            ClickController(self.mouse, close=0.5, release=0.4)


if __name__ == "__main__":
    unittest.main()
