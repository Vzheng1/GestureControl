import unittest

from scrolling import ScrollController


class Mouse:
    def __init__(self):
        self.events = []

    def scroll(self, steps):
        self.events.append(steps)


class ScrollTests(unittest.TestCase):
    def setUp(self):
        self.mouse = Mouse()
        self.scroll = ScrollController(self.mouse)

    def test_vertical_directions(self):
        for sign in (-1, 1):
            with self.subTest(sign=sign):
                self.setUp()
                self.scroll.update(True, (0.5, 0.5), 0)
                self.scroll.update(True, (0.5, 0.5 + sign * 0.04), 0.13)
                result = self.scroll.update(True, (0.5, 0.5 + sign * 0.14), 0.20)
                self.assertEqual(result[0], "vertical")
                self.assertEqual(result[1] > 0, sign < 0)

    def test_horizontal_and_diagonal_motion_are_ignored(self):
        self.scroll.update(True, (0.5, 0.5), 0)
        self.scroll.update(True, (0.6, 0.5), 0.13)
        self.scroll.update(True, (0.7, 0.5), 0.20)
        self.scroll.update(True, (0.8, 0.8), 0.25)
        self.assertIsNone(self.scroll.axis)
        self.assertEqual(self.mouse.events, [])

    def test_axis_lock_stationary_disable_stall_and_invalid_input(self):
        self.scroll.update(True, (0.5, 0.5), 0)
        self.scroll.update(True, (0.5, 0.55), 0.13)
        self.scroll.update(True, (0.9, 0.55), 0.20)
        self.assertEqual(self.scroll.axis, "vertical")
        self.assertEqual(self.mouse.events, [])
        self.scroll.update(False, None, 0.30)
        self.assertIsNone(self.scroll.axis)
        self.scroll.update(True, (float("nan"), 0.5), 0.40)
        self.scroll.update(True, (0.5, 0.5), 1.0)
        self.scroll.update(True, (0.5, 0.8), 2.0)
        self.assertEqual(self.mouse.events, [])


if __name__ == "__main__":
    unittest.main()
