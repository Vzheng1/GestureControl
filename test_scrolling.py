import unittest
from scrolling import ScrollController

class Mouse:
    def __init__(self): self.events = []
    def scroll(self, n): self.events.append(('vertical', n))
    def hscroll(self, n): self.events.append(('horizontal', n))

class ScrollTests(unittest.TestCase):
    def setUp(self):
        self.mouse = Mouse()
        self.scroll = ScrollController(self.mouse)
    def test_axes_and_directions(self):
        for axis in (0, 1):
            for sign in (-1, 1):
                self.setUp()
                self.scroll.update(True, (0.5, 0.5), 0)
                p = [0.5, 0.5]
                p[axis] += sign * 0.04
                self.scroll.update(True, p[:], 0.13)
                p[axis] += sign * 0.1
                self.scroll.update(True, p[:], 0.2)
                kind, n = self.mouse.events[0]
                self.assertEqual(kind, 'horizontal' if axis == 0 else 'vertical')
                self.assertEqual(n > 0, sign > 0 if axis == 0 else sign < 0)
    def test_axis_lock_and_stationary_hand(self):
        self.scroll.update(True, (0.5, 0.5), 0)
        self.scroll.update(True, (0.55, 0.5), 0.13)
        self.scroll.update(True, (0.55, 0.9), 0.2)
        self.assertEqual(self.scroll.axis, 'horizontal')
        self.assertEqual(self.mouse.events, [])
    def test_disabled_jitter_diagonal_and_stall(self):
        self.scroll.update(False, (0.5, 0.5), 0)
        self.scroll.update(True, (0.5, 0.5), 0.1)
        self.scroll.update(True, (0.51, 0.5), 0.23)
        self.scroll.update(True, (0.6, 0.6), 0.3)
        self.assertIsNone(self.scroll.axis)
        self.scroll.update(True, (0.9, 0.5), 1)
        self.assertEqual(self.mouse.events, [])
        self.scroll.update(False, None, 1.1)
        self.assertIsNone(self.scroll.axis)
    def test_invalid_coordinates(self):
        self.scroll.update(True, (float('nan'), 0.5), 0)
        self.assertEqual(self.mouse.events, [])

if __name__ == '__main__': unittest.main()
