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

    def movement(self, x, y):
        now = time.monotonic()
        if now - self._last_movement >= 0.1:
            self.emit("cursor_position", x=x, y=y)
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

    def moveTo(self, x, y, **kwargs):
        self.backend.moveTo(x, y, **kwargs)
        self.log.movement(x, y)

    def scroll(self, steps):
        self.backend.scroll(steps)
        self.log.emit("scroll", axis="vertical", steps=steps)

    def hotkey(self, *keys):
        self.backend.hotkey(*keys)
        self.log.emit("workspace_swipe", keys=list(keys))

