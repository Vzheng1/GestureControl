import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from event_log import EventLog, LoggedMouse

class EventLogTests(unittest.TestCase):
    def test_session_actions_transitions_and_sampling(self):
        with tempfile.TemporaryDirectory() as directory:
            log = EventLog(directory)
            backend = Mock()
            backend.FAILSAFE = True
            mouse = LoggedMouse(backend, log)
            log.changed('activation', True)
            log.changed('activation', True)
            mouse.click(button='right')
            mouse.scroll(-2)
            mouse.hotkey('ctrl', 'right')
            with patch('event_log.time.monotonic', return_value=100):
                mouse.moveTo(20, 30, duration=0)
                mouse.moveTo(21, 31, duration=0)
            log.close('keyboard_exit')
            rows = [json.loads(line) for line in log.path.read_text().splitlines()]
            events = [row['event'] for row in rows]
            self.assertEqual(events[0], 'session_start')
            self.assertEqual(events[-1], 'session_end')
            self.assertEqual(events.count('activation'), 1)
            self.assertEqual(events.count('cursor_position'), 1)
            self.assertEqual(events.count('scroll'), 1)
            self.assertEqual(events.count('workspace_swipe'), 1)
            self.assertEqual(rows[-1]['reason'], 'keyboard_exit')
            self.assertFalse(log.enabled)
    def test_failed_dispatch_is_not_logged_as_success(self):
        with tempfile.TemporaryDirectory() as directory:
            log = EventLog(directory)
            backend = Mock()
            backend.click.side_effect = RuntimeError('failed')
            with self.assertRaises(RuntimeError):
                LoggedMouse(backend, log).click(button='left')
            log.close('error')
            self.assertNotIn('"event": "click"', log.path.read_text())
    def test_log_write_failure_does_not_block_dispatched_action(self):
        with tempfile.TemporaryDirectory() as directory:
            log = EventLog(directory)
            backend = Mock()
            backend.FAILSAFE = True
            mouse = LoggedMouse(backend, log)
            log._file.close()
            log._file = Mock()
            log._file.write.side_effect = OSError('disk full')
            with patch('event_log.sys.stderr'):
                mouse.click(button='left')
            backend.click.assert_called_once_with(button='left')
            self.assertFalse(log.enabled)
    def test_unwritable_log_directory_disables_logging(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'file'
            target.write_text('occupied')
            with patch('event_log.sys.stderr'):
                log = EventLog(target)
            self.assertFalse(log.enabled)
            log.emit('click')
            log.close('normal')

if __name__ == '__main__': unittest.main()

