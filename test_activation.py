import unittest
from types import SimpleNamespace

from activation import ActivationState, PoseStabilizer, classify_pose


def hand(curled=False):
    points = [SimpleNamespace(x=0.0, y=0.0, z=0.0) for _ in range(21)]
    points[4] = SimpleNamespace(x=-1.2, y=0.8, z=0.0)
    for base, x in ((5, -0.45), (9, 0.0), (13, 0.35), (17, 0.65)):
        for offset, y in enumerate((1, 1.4, 1.1, 0.8) if curled else (1, 1.4, 1.7, 2)):
            points[base + offset] = SimpleNamespace(x=x, y=y, z=0.0)
    return points


class ActivationTests(unittest.TestCase):
    def hold(self, state, pose, start=0.0):
        for i in range(12):
            state.update(pose, True, start + i / 10)

    def test_starts_inactive_and_requires_full_hold(self):
        state = ActivationState()
        self.assertFalse(state.active)
        for i in range(10):
            state.update("open_palm", True, i / 10)
        self.assertFalse(state.active)
        state.update("open_palm", True, 1.0)
        self.assertTrue(state.active)
        self.hold(state, "open_palm", 1.1)
        self.assertTrue(state.active)
        self.hold(state, "fist", 2.3)
        self.assertFalse(state.active)

    def test_brief_dropout_is_tolerated_but_long_interruption_resets_timer(self):
        state = ActivationState()
        for i in range(6):
            state.update("open_palm", True, i / 10)
        state.update(None, True, 0.6)
        state.update("open_palm", True, 0.7)
        self.assertAlmostEqual(state.progress, 0.7)
        state.update(None, True, 0.9)
        state.update(None, True, 1.1)
        state.update("open_palm", True, 1.2)
        state.update("open_palm", True, 1.3)
        self.assertFalse(state.active)
        self.assertAlmostEqual(state.progress, 0.1)

    def test_pose_stabilizer_bridges_only_short_unknown_gaps(self):
        stabilizer = PoseStabilizer()
        self.assertEqual(stabilizer.update("pointing", True, 0.0), "pointing")
        self.assertEqual(stabilizer.update(None, True, 0.10), "pointing")
        self.assertIsNone(stabilizer.update(None, True, 0.13))
        self.assertEqual(stabilizer.update("two_fingers", True, 0.20), "two_fingers")
        self.assertEqual(stabilizer.update("three_fingers", True, 0.21), "three_fingers")
        self.assertIsNone(stabilizer.update(None, False, 0.22))

    def test_lost_tracking_and_explicit_stop(self):
        state = ActivationState()
        self.hold(state, "open_palm")
        state.update(None, False, 1.2)
        self.assertFalse(state.active)
        self.assertEqual(state.progress, 0)
        self.hold(state, "open_palm", 2.0)
        self.assertTrue(state.active)
        state.deactivate()
        self.assertFalse(state.active)

    def test_stalled_frames_cannot_complete_hold(self):
        state = ActivationState()
        state.update("open_palm", True, 0)
        state.update("open_palm", True, 2)
        self.assertFalse(state.active)
        self.assertEqual(state.progress, 0)

    def test_pose_geometry_and_mirrored_rotated_scaled_hand(self):
        for curled, expected in ((False, "open_palm"), (True, "fist")):
            points = hand(curled)
            self.assertEqual(classify_pose(points), expected)
            transformed = [SimpleNamespace(x=p.y * 3 + 4, y=p.x * 3 - 2, z=p.z) for p in points]
            self.assertEqual(classify_pose(transformed), expected)

    def test_partial_and_degenerate_hands_are_not_activation_poses(self):
        points = hand()
        points[8] = hand(True)[8]
        self.assertIsNone(classify_pose(points))
        self.assertIsNone(classify_pose([]))
        self.assertIsNone(classify_pose([SimpleNamespace(x=0, y=0, z=0)] * 21))


if __name__ == "__main__":
    unittest.main()
