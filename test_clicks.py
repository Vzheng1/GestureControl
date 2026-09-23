import unittest
from types import SimpleNamespace

from clicks import ClickController, pinch_distances


def landmarks(left=0.8, right=0.8):
    points = [SimpleNamespace(x=0, y=0, z=0) for _ in range(21)]
    points[9] = SimpleNamespace(x=0, y=1, z=0)
    points[8] = SimpleNamespace(x=left, y=0, z=0)
    points[12] = SimpleNamespace(x=0, y=right, z=0)
    return points


class Mouse:
    def __init__(self):
        self.clicks = []
        self.buttons = []
        self.FAILSAFE = True

    def mouseDown(self, button):
        self.buttons.append("down")

    def mouseUp(self, button):
        self.buttons.append("up")

    def click(self, button):
        self.clicks.append(button)


class ClickTests(unittest.TestCase):
    def setUp(self):
        self.mouse = Mouse()
        self.controller = ClickController(self.mouse)

    def update(self, now, left=0.8, right=0.8, active=True, pose=None):
        return self.controller.update(active, pose, landmarks(left, right), now)

    def arm(self, start=0):
        self.update(start)
        self.update(start + 0.09)

    def test_left_and_right_click_once_per_release(self):
        self.arm()
        self.update(0.1, left=0.1)
        self.assertEqual(self.update(0.21), "left")
        for i in range(22, 80):
            self.update(i / 100)
        self.assertEqual(self.mouse.clicks, ["left"])
        self.arm(0.8)
        self.update(0.9, left=0.1, right=0.1)
        self.assertEqual(self.update(1.01, left=0.1, right=0.1), "right")
        self.update(1.12, left=0.1, right=0.1)
        self.update(1.23, left=0.1)
        self.assertEqual(self.mouse.clicks, ["left", "right"])

    def test_inactive_and_initial_pinch_cannot_click(self):
        for i in range(20):
            self.update(i / 10, left=0.1, active=i >= 10)
        self.assertEqual(self.mouse.clicks, [])

    def test_short_pinch_middle_only_and_fist_do_not_click(self):
        self.arm()
        self.update(0.1, left=0.1)
        self.update(0.15)
        self.update(0.2, right=0.1)
        self.update(0.31, right=0.1)
        self.update(0.4, left=0.1, right=0.1, pose="fist")
        self.update(0.51, left=0.1, right=0.1, pose="fist")
        self.assertEqual(self.mouse.clicks, [])

    def test_middle_joins_index_before_click(self):
        self.arm()
        self.update(0.1, left=0.1)
        self.update(0.15, left=0.1, right=0.1)
        self.assertIsNone(self.update(0.21, left=0.1, right=0.1))
        self.assertEqual(self.update(0.26, left=0.1, right=0.1), "right")
        self.assertEqual(self.mouse.clicks, ["right"])

    def test_hysteresis_and_release_debounce(self):
        self.arm()
        self.update(0.1, left=0.1)
        self.update(0.21)
        for t, distance in ((0.3, 0.3), (0.4, 0.2), (0.5, 0.5), (0.54, 0.1), (0.65, 0.1)):
            self.update(t, left=distance)
        self.assertEqual(self.mouse.clicks, ["left"])

    def test_loss_and_stall_require_new_release(self):
        for lost in (False, True):
            self.setUp()
            self.arm()
            self.update(0.1, left=0.1)
            if lost:
                self.controller.update(True, None, None, 0.15)
            self.update(0.5, left=0.1)
            self.update(0.61, left=0.1)
            self.assertEqual(self.mouse.clicks, [])

    def test_cooldown_consumes_rapid_second_pinch(self):
        self.arm()
        self.update(0.1, left=0.1)
        self.update(0.21)
        self.arm(0.22)
        self.update(0.32, left=0.1, right=0.1)
        self.update(0.43, left=0.1, right=0.1)
        self.update(0.6, left=0.1, right=0.1)
        self.assertEqual(self.mouse.clicks, ["left"])

    def test_pinch_blocks_movement_until_full_release(self):
        self.arm()
        self.assertFalse(self.controller.blocks_movement)
        self.update(0.1, left=0.3)
        self.assertTrue(self.controller.blocks_movement)
        self.update(0.2)
        self.assertFalse(self.controller.blocks_movement)

    def test_geometry_scale_invariance_and_invalid_input(self):
        points = landmarks(0.2, 0.7)
        scaled = [SimpleNamespace(x=p.x * -3 + 2, y=p.y * 3 + 4, z=p.z * 3) for p in points]
        for a, b in zip(pinch_distances(points), pinch_distances(scaled)):
            self.assertAlmostEqual(a, b)
        self.assertIsNone(pinch_distances([]))
        points[4].x = float("nan")
        self.assertIsNone(pinch_distances(points))

    def start_drag(self):
        self.arm()
        for t in (0.1, 0.2, 0.3, 0.4, 0.5, 0.61):
            self.update(t, left=0.1)
        self.assertTrue(self.controller.dragging)
        self.assertEqual(self.mouse.buttons, ["down"])
        self.assertEqual(self.mouse.clicks, [])

    def test_drag_holds_through_jitter_and_releases_once(self):
        self.start_drag()
        self.update(0.7, left=0.3)
        self.assertTrue(self.controller.dragging)
        self.assertEqual(self.update(0.8), "drag_end")
        self.controller.reset()
        self.assertEqual(self.mouse.buttons, ["down", "up"])
        self.assertEqual(self.mouse.clicks, [])

    def test_all_drag_cancellation_paths_release(self):
        for reason in ("inactive", "lost", "stall", "fist", "right", "reset"):
            with self.subTest(reason=reason):
                self.setUp()
                self.start_drag()
                if reason == "inactive":
                    self.update(0.7, left=0.1, active=False)
                elif reason == "lost":
                    self.controller.update(True, None, None, 0.7)
                elif reason == "stall":
                    self.update(1, left=0.1)
                elif reason == "fist":
                    self.update(0.7, left=0.1, pose="fist")
                elif reason == "right":
                    self.update(0.7, left=0.1, right=0.1)
                else:
                    self.controller.reset()
                self.assertFalse(self.controller.dragging)
                self.assertEqual(self.mouse.buttons, ["down", "up"])
                self.assertEqual(self.mouse.clicks, [])
                self.assertTrue(self.mouse.FAILSAFE)

    def test_release_bypasses_failsafe_only_for_mouse_up(self):
        self.start_drag()
        def release(button):
            self.assertFalse(self.mouse.FAILSAFE)
            self.mouse.buttons.append("up")
        self.mouse.mouseUp = release
        self.controller.reset()
        self.assertTrue(self.mouse.FAILSAFE)

    def test_drag_motion_uses_drag_events_without_repressing(self):
        from cursor import CursorController
        from test_cursor import Mouse as CursorMouse
        mouse = CursorMouse()
        drags = []
        mouse.dragTo = lambda x, y, **kwargs: drags.append((x, y, kwargs))
        cursor = CursorController(mouse)
        tip = SimpleNamespace(x=0.8, y=0.8)
        cursor.update(True, None, tip, 0, dragging=True)
        cursor.update(True, None, tip, 0.1, dragging=True)
        self.assertEqual(len(drags), 1)
        self.assertFalse(drags[0][2]["mouseDownUp"])
        self.assertEqual(mouse.moves, [])


if __name__ == "__main__":
    unittest.main()
