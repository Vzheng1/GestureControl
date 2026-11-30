import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from calibration import (
    CalibrationSettings, GestureVerifier, calibration_is_valid, derive_settings,
)
from clicks import ClickController
from cursor import CursorController
from scrolling import ScrollController


class Mouse:
    FAILSAFE = True

    def __init__(self):
        self.location = (500, 400)
        self.moves = []
        self.clicks = []
        self.scrolls = []

    def size(self):
        return 1001, 801

    def position(self):
        return self.location

    def moveTo(self, x, y, duration=0):
        self.location = (x, y)
        self.moves.append((x, y))

    def click(self, button):
        self.clicks.append(button)

    def scroll(self, steps):
        self.scrolls.append(("vertical", steps))


def landmarks(index_distance, middle_distance, ring_distance=0.8):
    points = [SimpleNamespace(x=0.0, y=0.0, z=0.0) for _ in range(21)]
    points[9] = SimpleNamespace(x=0.0, y=1.0, z=0.0)
    points[8] = SimpleNamespace(x=index_distance, y=0.0, z=0.0)
    points[12] = SimpleNamespace(x=0.0, y=middle_distance, z=0.0)
    points[16] = SimpleNamespace(x=ring_distance, y=0.0, z=0.0)
    return points


class CalibrationTests(unittest.TestCase):
    def test_missing_and_invalid_files_use_safe_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "calibration.json"
            self.assertEqual(CalibrationSettings.load(path), CalibrationSettings())
            path.write_text("not json", encoding="utf-8")
            self.assertEqual(CalibrationSettings.load(path), CalibrationSettings())
            path.write_text(json.dumps({"pinch_close": 0.6, "pinch_release": 0.4}))
            self.assertEqual(CalibrationSettings.load(path), CalibrationSettings())

    def test_round_trip_preserves_settings_and_ignores_future_fields(self):
        settings = CalibrationSettings(cursor_left=0.1, cursor_right=0.9,
                                       pinch_close=0.2, pinch_release=0.5)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "calibration.json"
            settings.save(path)
            values = json.loads(path.read_text())
            values["future_option"] = True
            path.write_text(json.dumps(values))
            self.assertEqual(CalibrationSettings.load(path), settings)

    def test_launcher_requires_a_complete_saved_calibration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "calibration.json"
            self.assertFalse(calibration_is_valid(path))
            path.write_text(json.dumps({"pinch_close": 0.2, "pinch_release": 0.4}))
            self.assertFalse(calibration_is_valid(path))
            CalibrationSettings().save(path)
            self.assertTrue(calibration_is_valid(path))

    def test_derive_uses_medians_and_separates_thresholds(self):
        settings = derive_settings(
            cursor_top_left=[(0.10, 0.20), (0.12, 0.18), (0.11, 0.19)],
            cursor_bottom_right=[(0.90, 0.80), (0.88, 0.82), (0.89, 0.81)],
            released=[(0.70, 0.75), (0.72, 0.73), (0.71, 0.74)],
            left_pinches=[(0.10, 0.70), (0.12, 0.72), (0.11, 0.71)],
        )
        self.assertEqual((settings.cursor_left, settings.cursor_top), (0.11, 0.19))
        self.assertEqual((settings.cursor_right, settings.cursor_bottom), (0.89, 0.81))
        self.assertLess(0.14, settings.pinch_close)
        self.assertLess(settings.pinch_close, settings.pinch_release)
        self.assertLess(settings.pinch_release, 0.70)

    def test_bad_sample_sets_are_rejected(self):
        good = dict(
            cursor_top_left=[(0.1, 0.1)], cursor_bottom_right=[(0.9, 0.9)],
            released=[(0.7, 0.7)], left_pinches=[(0.1, 0.7)],
        )
        with self.assertRaises(ValueError):
            derive_settings(**{**good, "released": []})
        with self.assertRaises(ValueError):
            derive_settings(**{**good, "released": [(0.15, 0.15)]})
        with self.assertRaises(ValueError):
            derive_settings(**{**good, "cursor_bottom_right": [(0.15, 0.15)]})

    def test_quick_and_held_pinch_verification(self):
        quick = GestureVerifier("quick_pinch", pinch_close=0.25, pinch_release=0.40)
        quick.update(pose=None, distances=(0.7, 0.8), point=None, now=0.0)
        quick.update(pose=None, distances=(0.7, 0.8), point=None, now=0.09)
        quick.update(pose=None, distances=(0.1, 0.8), point=None, now=0.10)
        passed, progress, _message = quick.update(
            pose=None, distances=(0.7, 0.8), point=None, now=0.30
        )
        self.assertTrue(passed)
        self.assertEqual(progress, 1.0)

        held = GestureVerifier("hold_pinch", pinch_close=0.25, pinch_release=0.40)
        held.update(pose=None, distances=(0.7, 0.8), point=None, now=0.0)
        held.update(pose=None, distances=(0.7, 0.8), point=None, now=0.09)
        held.update(pose=None, distances=(0.1, 0.8), point=None, now=0.10)
        passed, progress, _message = held.update(
            pose=None, distances=(0.1, 0.8), point=None, now=0.81
        )
        self.assertTrue(passed)
        self.assertEqual(progress, 1.0)

    def test_scroll_and_open_palm_swipe_verification(self):
        scroll = GestureVerifier("vertical_motion")
        scroll.update(pose="two_fingers", distances=None, point=(0.5, 0.5), now=0.0)
        passed, _progress, _message = scroll.update(
            pose="two_fingers", distances=None, point=(0.51, 0.62), now=0.2
        )
        self.assertTrue(passed)

        swipe = GestureVerifier("horizontal_motion")
        swipe.update(pose="open_palm", distances=None, point=(0.5, 0.5), now=0.0)
        passed, _progress, _message = swipe.update(
            pose="open_palm", distances=None, point=(0.64, 0.51), now=0.2
        )
        self.assertTrue(passed)

    def test_cursor_uses_asymmetric_calibrated_bounds(self):
        mouse = Mouse()
        cursor = CursorController(mouse, bounds=(0.1, 0.2, 0.9, 0.8), smoothing_seconds=0.001)
        tip = SimpleNamespace(x=0.1, y=0.2)
        cursor.update(True, "pointing", tip, 0)
        cursor.update(True, "pointing", tip, 0.1)
        self.assertEqual(mouse.location, (1, 1))
        tip.x, tip.y = 0.9, 0.8
        cursor.update(True, "pointing", tip, 0.2)
        self.assertEqual(mouse.location, (999, 799))

    def test_click_and_scroll_use_calibrated_thresholds(self):
        mouse = Mouse()
        clicks = ClickController(mouse, close=0.15, release=0.30)
        clicks.update(True, None, landmarks(0.5, 0.5), 0)
        clicks.update(True, None, landmarks(0.5, 0.5), 0.09)
        clicks.update(True, None, landmarks(0.12, 0.5), 0.10)
        self.assertEqual(clicks.update(True, None, landmarks(0.12, 0.5), 0.21), "left")
        self.assertEqual(mouse.clicks, ["left"])

        scroll = ScrollController(mouse, dead_zone=0.01, sensitivity=100)
        scroll.update(True, (0.5, 0.5), 0)
        scroll.update(True, (0.5, 0.52), 0.13)
        scroll.update(True, (0.5, 0.54), 0.2)
        self.assertEqual(mouse.scrolls, [("vertical", -2)])

    def test_invalid_controller_calibration_is_rejected(self):
        mouse = Mouse()
        with self.assertRaises(ValueError):
            CursorController(mouse, bounds=(0.8, 0.1, 0.2, 0.9))
        with self.assertRaises(ValueError):
            ClickController(mouse, close=0.5, release=0.4)
        with self.assertRaises(ValueError):
            ScrollController(mouse, dead_zone=-0.1)


if __name__ == "__main__":
    unittest.main()

