"""Small programmatic gesture diagrams used by the local UI.

These are editable vector-like Tk canvas drawings, not generated images.
"""

from __future__ import annotations


CALIBRATION_ILLUSTRATIONS = {
    "overview", "cursor_top_left", "cursor_bottom_right",
    "released", "left_pinches", "left_click_test", "right_click_test",
    "scroll_test", "workspace_swipe_test", "review", "success", "failure",
}


def _line(canvas, *coords, **options):
    defaults = {"fill": "#4F46E5", "width": 6, "capstyle": "round", "joinstyle": "round"}
    defaults.update(options)
    canvas.create_line(*coords, **defaults)


def _palm(canvas):
    canvas.create_oval(59, 48, 111, 101, fill="#E0E7FF", outline="#4F46E5", width=3)
    _line(canvas, 84, 96, 84, 112, width=9)


def _target(canvas, x, y):
    canvas.create_oval(x - 11, y - 11, x + 11, y + 11, outline="#F59E0B", width=3)
    canvas.create_line(x - 17, y, x + 17, y, fill="#F59E0B", width=2)
    canvas.create_line(x, y - 17, x, y + 17, fill="#F59E0B", width=2)


def draw_calibration_pose(canvas, key: str) -> None:
    """Draw the expected calibration pose without placing text over video."""
    canvas.delete("all")
    canvas.configure(background="#EEF2FF", highlightthickness=0)
    if key not in CALIBRATION_ILLUSTRATIONS:
        key = "overview"

    if key in {"cursor_top_left", "cursor_bottom_right"}:
        _palm(canvas)
        direction = -1 if key == "cursor_top_left" else 1
        _line(canvas, 72, 57, 72 + 42 * direction, 24)
        _line(canvas, 83, 55, 72, 57, width=4)
        _line(canvas, 92, 58, 84, 65, width=4)
        _line(canvas, 101, 64, 91, 72, width=4)
        _target(canvas, 24 if direction < 0 else 146, 20 if direction < 0 else 94)
    elif key == "released":
        _palm(canvas)
        for start, end in [((65, 57), (47, 18)), ((76, 52), (70, 10)),
                           ((87, 51), (88, 8)), ((98, 55), (107, 15))]:
            _line(canvas, *start, *end)
        _line(canvas, 64, 69, 38, 50)
    elif key in {"left_pinches", "left_click_test", "right_click_test"}:
        _palm(canvas)
        canvas.create_oval(70, 35, 78, 43, fill="#F59E0B", outline="")
        _line(canvas, 69, 61, 74, 39)
        _line(canvas, 62, 69, 74, 39)
        _line(canvas, 88, 56, 91, 17, width=4)
        _line(canvas, 98, 59, 108, 24, width=4)
        if key == "left_click_test":
            canvas.create_line(124, 36, 147, 36, fill="#F59E0B", width=4, arrow="last")
        elif key == "right_click_test":
            canvas.create_oval(123, 21, 151, 49, outline="#F59E0B", width=3)
            canvas.create_text(137, 35, text="0.7", fill="#92400E",
                               font=("Helvetica Neue", 8, "bold"))
    elif key == "scroll_test":
        _palm(canvas)
        _line(canvas, 72, 57, 68, 12)
        _line(canvas, 84, 53, 85, 8)
        canvas.create_line(132, 22, 132, 92, fill="#F59E0B", width=4,
                           arrow="both")
    elif key == "workspace_swipe_test":
        _palm(canvas)
        for start, end in [((65, 57), (47, 18)), ((76, 52), (70, 10)),
                           ((87, 51), (88, 8)), ((98, 55), (107, 15))]:
            _line(canvas, *start, *end)
        _line(canvas, 64, 69, 38, 50)
        canvas.create_line(19, 105, 151, 105, fill="#F59E0B", width=4,
                           arrow="both")
    elif key == "review":
        canvas.create_oval(52, 20, 118, 86, fill="#D1FAE5", outline="#059669", width=4)
        canvas.create_line(69, 54, 82, 67, 104, 39, fill="#059669", width=7,
                           capstyle="round", joinstyle="round")
    elif key == "success":
        canvas.create_oval(52, 20, 118, 86, fill="#D1FAE5", outline="#059669", width=4)
        canvas.create_line(69, 54, 82, 67, 104, 39, fill="#059669", width=7,
                           capstyle="round", joinstyle="round")
        canvas.create_oval(125, 15, 143, 33, fill="#34D399", outline="")
    elif key == "failure":
        canvas.create_oval(52, 20, 118, 86, fill="#FEE2E2", outline="#DC2626", width=4)
        canvas.create_line(72, 40, 98, 66, fill="#DC2626", width=6, capstyle="round")
        canvas.create_line(98, 40, 72, 66, fill="#DC2626", width=6, capstyle="round")
    else:
        _palm(canvas)
        for start, end in [((65, 57), (47, 18)), ((76, 52), (70, 10)),
                           ((87, 51), (88, 8)), ((98, 55), (107, 15))]:
            _line(canvas, *start, *end)
        canvas.create_oval(125, 23, 147, 45, fill="#E0E7FF", outline="#4F46E5", width=2)
        canvas.create_text(136, 34, text="8", fill="#4F46E5", font=("Helvetica Neue", 11, "bold"))
