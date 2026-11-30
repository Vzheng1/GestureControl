import unittest
from types import SimpleNamespace

from clicks import ClickController, click_distances, pinch_distances


def landmarks(index=0.8, middle=0.8, ring=0.8):
    points = [SimpleNamespace(x=0, y=0, z=0) for _ in range(21)]
    points[9] = SimpleNamespace(x=0, y=1, z=0)
    points[8] = SimpleNamespace(x=index, y=0, z=0)
    points[12] = SimpleNamespace(x=0, y=middle, z=0)
    points[16] = SimpleNamespace(x=ring, y=0, z=0)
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

    def update(
        self, now, index=0.8, middle=0.8, ring=0.8,
        active=True, pose=None,
    ):
        return self.controller.update(
            active, pose, landmarks(index, middle, ring), now
        )

    def arm(self, start=0):
        self.update(start)
        self.update(start + 0.09)

    def test_thumb_index_pinch_left_clicks_after_stability_check(self):
        self.arm()
        self.update(0.10, index=0.1)
        self.assertEqual(self.update(0.21, index=0.1), "left")
        self.assertEqual(self.mouse.clicks, ["left"])

    def test_thumb_ring_pinch_right_clicks_after_stability_check(self):
        self.arm()
        self.update(0.10, ring=0.1)
        self.assertEqual(self.update(0.21, ring=0.1), "right")
        self.assertEqual(self.mouse.clicks, ["right"])

    def test_natural_hysteresis_transition_does_not_disarm_click(self):
        self.arm()
        self.update(0.10, index=0.36)
        self.update(0.15, index=0.30)
        self.update(0.20, index=0.20)
        self.assertEqual(self.controller.pending_button, "left")
        self.assertEqual(self.update(0.31, index=0.20), "left")
        self.assertEqual(self.mouse.clicks, ["left"])

    def test_each_pinch_fires_only_once_until_release_and_rearm(self):
        self.arm()
        self.update(0.10, ring=0.1)
        self.update(0.21, ring=0.1)
        self.assertIsNone(self.update(0.40, ring=0.1))
        self.update(0.50)
        self.update(0.60)
        self.update(0.70, ring=0.1)
        self.assertEqual(self.update(0.81, ring=0.1), "right")
        self.assertEqual(self.mouse.clicks, ["right", "right"])

    def test_ambiguous_and_middle_finger_contacts_do_not_click(self):
        for distances in (
            {"index": 0.1, "ring": 0.1},
            {"index": 0.1, "middle": 0.1},
            {"middle": 0.1, "ring": 0.1},
        ):
            with self.subTest(distances=distances):
                self.setUp()
                self.arm()
                self.update(0.10, **distances)
                self.update(0.30, **distances)
                self.assertEqual(self.mouse.clicks, [])

    def test_too_short_loss_stall_and_inactive_cancel_pending_click(self):
        cases = ("short", "loss", "stall", "inactive")
        for reason in cases:
            with self.subTest(reason=reason):
                self.setUp()
                self.arm()
                self.update(0.10, index=0.1)
                if reason == "short":
                    self.update(0.15)
                elif reason == "loss":
                    self.controller.update(True, None, None, 0.15)
                elif reason == "stall":
                    self.update(1.0, index=0.1)
                else:
                    self.update(0.15, index=0.1, active=False)
                self.update(1.10)
                self.assertEqual(self.mouse.clicks, [])

    def test_progress_and_movement_blocking(self):
        self.arm()
        self.update(0.10, ring=0.1)
        self.update(0.15, ring=0.1)
        self.assertAlmostEqual(self.controller.click_progress, 0.5)
        self.assertTrue(self.controller.blocks_movement)
        self.update(0.20)
        self.assertFalse(self.controller.blocks_movement)

    def test_geometry_scale_invariance_and_invalid_input(self):
        points = landmarks(0.2, 0.7, 0.6)
        scaled = [
            SimpleNamespace(x=p.x * -3 + 2, y=p.y * 3 + 4, z=p.z * 3)
            for p in points
        ]
        for a, b in zip(click_distances(points), click_distances(scaled)):
            self.assertAlmostEqual(a, b)
        self.assertEqual(len(pinch_distances(points)), 2)
        self.assertIsNone(click_distances([]))
        points[4].x = float("nan")
        self.assertIsNone(click_distances(points))

    def test_custom_thresholds_and_invalid_configuration(self):
        controller = ClickController(self.mouse, close=0.15, release=0.30)
        controller.update(True, None, landmarks(), 0)
        controller.update(True, None, landmarks(), 0.09)
        controller.update(True, None, landmarks(index=0.12), 0.10)
        self.assertEqual(
            controller.update(True, None, landmarks(index=0.12), 0.21), "left"
        )
        with self.assertRaises(ValueError):
            ClickController(self.mouse, close=0.5, release=0.4)


if __name__ == "__main__":
    unittest.main()
