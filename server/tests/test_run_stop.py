"""Explicit run termination must finish immediately, even if the worker is blocked."""
import queue
import unittest

from app.run_manager import Run


class RunStopTests(unittest.TestCase):
    def test_stop_emits_terminal_events_and_ignores_late_work(self):
        run = Run('s1', 'slow task', 'model')
        replay, events = run.subscribe(0)
        self.assertEqual(replay, [])
        self.assertIsNotNone(events)

        self.assertTrue(run.stop())
        self.assertTrue(run.cancel.is_set())
        self.assertTrue(run.done)
        self.assertFalse(run.summary()['active'])
        self.assertEqual(run.events[-2]['type'], 'stopped')
        self.assertEqual(run.events[-1]['type'], 'done')
        self.assertEqual([events.get_nowait()['type'] for _ in range(2)],
                         ['stopped', 'done'])

        # Late worker output must not resurrect a finished run.
        run.emit({'type': 'text_delta', 'content': 'late'})
        run.emit({'type': 'done'})
        self.assertEqual([e['type'] for e in run.events], ['stopped', 'done'])
        self.assertFalse(run.stop())

    def test_subscribe_after_stop_replays_terminal_events_only(self):
        run = Run('s2', 'already stopped', 'model')
        run.stop()
        replay, events = run.subscribe(0)
        self.assertIsNone(events)
        self.assertEqual([e['type'] for e in replay], ['stopped', 'done'])

    def test_streaming_after_stop_is_dropped(self):
        run = Run('s3', 'stream', 'model')
        run.emit({'type': 'text_delta', 'content': 'before'})
        run.stop()
        run.emit({'type': 'text_delta', 'content': 'after'})
        self.assertEqual([e['type'] for e in run.events],
                         ['text_delta', 'stopped', 'done'])


if __name__ == '__main__':
    unittest.main()
