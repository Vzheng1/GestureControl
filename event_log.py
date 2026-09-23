"""Local JSONL session logs; logging failures never interrupt mouse cleanup."""

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


class EventLog:
    def __init__(self, directory):
        self.path = Path(directory) / f"session-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}-{uuid4().hex[:8]}.jsonl"
        self._file = None
        self._started = time.monotonic()
        self._states = {}
        self._last_movement = float("-inf")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._file = self.path.open("x", encoding="utf-8")
        except OSError as error:
            self._disable(error)
        self.emit("session_start")

    @property
    def enabled(self):
        return self._file is not None

    def _disable(self, error):
        print(f"Event logging disabled: {error}", file=sys.stderr)
        if self._file is not None:
            try:
                self._file.close()
            except OSError:
                pass
        self._file = None

    def emit(self, event, **details):
        if self._file is None:
            return
        record = dict(timestamp=datetime.now(timezone.utc).isoformat(),
                      elapsed_seconds=round(time.monotonic() - self._started, 3),
                      event=event, **details)
        try:
            self._file.write(json.dumps(record) + "\n")
            self._file.flush()
        except OSError as error:
            self._disable(error)

    def changed(self, name, value):
        if name not in self._states or self._states[name] != value:
            self._states[name] = value
            self.emit(name, value=value)

    def movement(self, x, y, dragging=False):
        now = time.monotonic()
        if now - self._last_movement >= 0.1:
            self.emit("cursor_position", x=x, y=y, dragging=dragging)
            self._last_movement = now

    def close(self, reason):
        self.emit("session_end", reason=reason)
        if self._file is not None:
            try:
                self._file.close()
            except OSError as error:
                self._disable(error)
            finally:
                self._file = None


class LoggedMouse:
    """Record successfully dispatched actions, not unconfirmed OS effects."""
    def __init__(self, backend, log):
        self.backend, self.log = backend, log

    def __getattr__(self, name):
        return getattr(self.backend, name)

    @property
    def FAILSAFE(self):
        return self.backend.FAILSAFE

    @FAILSAFE.setter
    def FAILSAFE(self, value):
        self.backend.FAILSAFE = value

    def click(self, **kwargs):
        self.backend.click(**kwargs)
        self.log.emit("click", **kwargs)

    def mouseDown(self, **kwargs):
        self.backend.mouseDown(**kwargs)
        self.log.emit("mouse_down", **kwargs)

    def mouseUp(self, **kwargs):
        self.backend.mouseUp(**kwargs)
        self.log.emit("mouse_up", **kwargs)

    def moveTo(self, x, y, **kwargs):
        self.backend.moveTo(x, y, **kwargs)
        self.log.movement(x, y)

    def dragTo(self, x, y, **kwargs):
        self.backend.dragTo(x, y, **kwargs)
        self.log.movement(x, y, dragging=True)

    def scroll(self, steps):
        self.backend.scroll(steps)
        self.log.emit("scroll", axis="vertical", steps=steps)

    def hscroll(self, steps):
        self.backend.hscroll(steps)
        self.log.emit("scroll", axis="horizontal", steps=steps)
