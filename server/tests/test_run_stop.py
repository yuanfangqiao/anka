"""Explicit run termination must finish immediately, even if the worker is blocked."""
import queue
import unittest

from app.run_manager import MAX_BUFFER, Run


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

    def test_long_reasoning_stream_keeps_final_reply_and_done(self):
        run = Run('s4', 'draw a diagram', 'model')
        _, live = run.subscribe()
        for _ in range(MAX_BUFFER + 1200):
            run.emit({'type': 'reasoning_delta', 'content': '.'})
        run.emit({'type': 'text_delta', 'content': '任务未完成'})
        run.emit({'type': 'done'})

        self.assertTrue(run.done)
        self.assertEqual(len(run.events), MAX_BUFFER)
        replay, subscriber = run.subscribe(MAX_BUFFER + 1200)
        self.assertIsNone(subscriber)
        self.assertEqual([ev['type'] for ev in replay], ['text_delta', 'done'])
        self.assertEqual([ev['seq'] for ev in replay], [MAX_BUFFER + 1201, MAX_BUFFER + 1202])
        self.assertEqual([live.get_nowait()['seq'] for _ in range(MAX_BUFFER + 1202)],
                         list(range(1, MAX_BUFFER + 1203)))


if __name__ == '__main__':
    unittest.main()
