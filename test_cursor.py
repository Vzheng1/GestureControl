import unittest
from types import SimpleNamespace

from activation import classify_pose
from cursor import CursorController
from test_activation import hand


class Mouse:
    def __init__(self):
        self.moves = []
        self.location = (500, 400)

    def size(self):
        return (1001, 801)

    def position(self):
        return self.location

    def moveTo(self, x, y, duration):
        self.moves.append((x, y))
        self.location = (x, y)


class CursorTests(unittest.TestCase):
    def setUp(self):
        self.mouse = Mouse()
        self.cursor = CursorController(self.mouse)
        self.tip = SimpleNamespace(x=1.0, y=1.0)

    def test_only_active_pointing_moves(self):
        for active, pose in ((False, "pointing"), (True, "fist"), (True, "open_palm"), (True, None)):
            self.cursor.update(active, pose, self.tip, 0)
            self.cursor.update(active, pose, self.tip, 0.1)
        self.assertEqual(self.mouse.moves, [])

    def test_smoothing_and_screen_bounds(self):
        self.cursor.update(True, "pointing", self.tip, 0)
        self.assertEqual(self.mouse.moves, [])
        self.cursor.update(True, "pointing", self.tip, 0.04)
        x, y = self.mouse.location
        self.assertTrue(500 < x < 999)
        self.assertTrue(400 < y < 799)
        for i in range(2, 100):
            self.cursor.update(True, "pointing", self.tip, i * 0.04)
        self.assertEqual(self.mouse.location, (999, 799))
        self.tip.x = self.tip.y = -10
        for i in range(100, 200):
            self.cursor.update(True, "pointing", self.tip, i * 0.04)
        self.assertEqual(self.mouse.location, (1, 1))

    def test_center_mapping(self):
        self.tip.x = self.tip.y = 0.5
        self.cursor.update(True, "pointing", self.tip, 0)
        self.cursor.update(True, "pointing", self.tip, 0.1)
        self.assertEqual(self.mouse.location, (500, 400))

    def test_time_based_smoothing_is_frame_rate_independent(self):
        positions = []
        for steps in (5, 10):
            mouse = Mouse()
            cursor = CursorController(mouse)
            for i in range(steps + 1):
                cursor.update(True, "pointing", self.tip, i / steps * 0.2)
            positions.append(mouse.location)
        self.assertEqual(*positions)

    def test_resume_anchors_to_actual_cursor(self):
        self.cursor.update(True, "pointing", self.tip, 0)
        self.cursor.update(True, "pointing", self.tip, 0.1)
        self.cursor.update(False, None, None, 0.2)
        self.mouse.location = (100, 100)
        self.cursor.update(True, "pointing", self.tip, 0.3)
        self.assertEqual(self.mouse.location, (100, 100))
        self.cursor.update(True, "pointing", self.tip, 0.31)
        self.assertLess(self.mouse.location[0], 350)

    def test_invalid_coordinates_and_stalls_do_not_move(self):
        self.cursor.update(True, "pointing", self.tip, 0)
        self.cursor.update(True, "pointing", self.tip, 1)
        self.tip.x = float("nan")
        self.cursor.update(True, "pointing", self.tip, 1.1)
        self.assertEqual(self.mouse.moves, [])

    def test_pointing_pose(self):
        points = hand(True)
        points[5:9] = hand()[5:9]
        self.assertEqual(classify_pose(points), "pointing")
        points[9:13] = hand()[9:13]
        self.assertEqual(classify_pose(points), "two_fingers")
        points[13:17] = hand()[13:17]
        self.assertEqual(classify_pose(points), "three_fingers")


if __name__ == "__main__":
    unittest.main()

