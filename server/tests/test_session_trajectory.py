"""会话轨迹投影：轮次 / 步骤 / 事件 / 计时口径。"""
import json
import tempfile
import unittest
from pathlib import Path

from app import settings, trajectory, trajectory_store
from app.plugins import session_log


def _line(event: dict) -> str:
    return json.dumps(event, ensure_ascii=False)


class TrajectoryProjectionTests(unittest.TestCase):
    def setUp(self):
        self._old_dir = session_log._SESSIONS_DIR
        self._old_attachments = settings.ATTACHMENTS_DIR
        self._tmp = tempfile.TemporaryDirectory()
        session_log._SESSIONS_DIR = Path(self._tmp.name)
        settings.ATTACHMENTS_DIR = Path(self._tmp.name) / 'attachments'

    def tearDown(self):
        session_log._SESSIONS_DIR = self._old_dir
        settings.ATTACHMENTS_DIR = self._old_attachments
        self._tmp.cleanup()

    def _write(self, session_id: str, events: list[dict]) -> None:
        path = session_log._SESSIONS_DIR / f'{session_id}.jsonl'
        path.write_text('\n'.join(_line(event) for event in events) + '\n', encoding='utf-8')

    def test_tool_step_and_turn_projection(self):
        session = 'a' * 32
        self._write(session, [
            {'event': 'session/start', 'model': 'm1', 'ts': 99},
            {'event': 'request', 'model': 'm1', 'ts': 100, 'messages': [
                {'role': 'system', 'content': 'sys'},
                {'role': 'user', 'content': 'read a'},
            ]},
            {'event': 'response', 'ts': 101, 'text': '', 'reasoning': 'think',
             'reasoning_ms': 200, 'ttft_ms': 100,
             'tool_calls': [{'tool': 'fs_read', 'args': {'path': 'a'}, 'id': 'c1'}]},
            {'event': 'tool_result', 'ts': 101.5, 'tool': 'fs_read',
             'args': {'path': 'a'}, 'result': 'content'},
            {'event': 'request', 'model': 'm1', 'ts': 102, 'messages': [
                {'role': 'system', 'content': 'sys'},
                {'role': 'user', 'content': 'read a'},
                {'role': 'assistant', 'content': None,
                 'tool_calls': [{'id': 'c1', 'type': 'function',
                                 'function': {'name': 'fs_read', 'arguments': '{"path":"a"}'}}]},
                {'role': 'tool', 'tool_call_id': 'c1', 'content': 'content'},
            ]},
            {'event': 'response', 'ts': 103, 'text': 'done', 'ttft_ms': 20,
             'tool_calls': []},
        ])

        data = trajectory.build(session)
        self.assertIsNotNone(data)
        self.assertEqual(data['stats']['turns'], 1)
        self.assertEqual(data['stats']['steps'], 2)
        self.assertEqual(data['stats']['tools'], 1)
        self.assertEqual(data['model'], 'm1')

        cells = [cell for group in data['turns'][0]['groups'] for cell in group['cells']]
        self.assertEqual([cell['kind'] for cell in cells],
                         ['system', 'user', 'message', 'tool', 'message'])
        tool = cells[3]
        self.assertEqual(tool['toolName'], 'fs_read')
        self.assertEqual(tool['result'], 'content')
        self.assertEqual(tool['timeSeconds'], 0.5)
        self.assertEqual(tool['line'], 4)
        self.assertFalse(tool['isError'])

        first = cells[2]
        self.assertEqual(first['thinkingDetail'], 'think')
        self.assertEqual(first['status'], 'done')       # 仅工具调用不视为失败
        self.assertTrue(first['assistantMetrics']['timingRecorded'])

    def test_second_user_message_starts_new_turn(self):
        session = 'b' * 32
        self._write(session, [
            {'event': 'request', 'model': 'm', 'ts': 200, 'messages': [
                {'role': 'user', 'content': 'one'},
            ]},
            {'event': 'response', 'ts': 201, 'text': 'r1', 'tool_calls': []},
            {'event': 'request', 'model': 'm', 'ts': 202, 'messages': [
                {'role': 'user', 'content': 'one'},
                {'role': 'assistant', 'content': 'r1'},
                {'role': 'user', 'content': 'two'},
            ]},
            {'event': 'response', 'ts': 203, 'text': 'r2', 'tool_calls': []},
        ])
        data = trajectory.build(session)
        self.assertEqual([turn['turn'] for turn in data['turns']], [1, 2])
        self.assertEqual(data['turns'][1]['groups'][0]['cells'][0]['kind'], 'user')
        self.assertEqual(data['turns'][1]['groups'][0]['cells'][0]['inputDetail'], 'two')

    def test_error_tool_result_and_missing_session(self):
        session = 'c' * 32
        self._write(session, [
            {'event': 'request', 'model': 'm', 'ts': 300, 'messages': [
                {'role': 'user', 'content': 'x'},
            ]},
            {'event': 'response', 'ts': 301, 'text': '', 'tool_calls': [
                {'tool': 'bash', 'args': {'command': 'false'}, 'id': 'c1'},
            ]},
            {'event': 'tool_result', 'ts': 301.2, 'tool': 'bash',
             'args': {'command': 'false'}, 'result': 'error: boom'},
        ])
        data = trajectory.build(session)
        tool = [cell for group in data['turns'][0]['groups'] for cell in group['cells']
                if cell['kind'] == 'tool'][0]
        self.assertTrue(tool['isError'])
        self.assertEqual(tool['status'], 'error')
        self.assertIsNone(trajectory.build('d' * 32))

    def test_empty_file_returns_none(self):
        session = 'e' * 32
        (session_log._SESSIONS_DIR / f'{session}.jsonl').write_text('', encoding='utf-8')
        self.assertIsNone(trajectory.build(session))

    def test_ephemeral_vision_context_is_not_a_new_turn(self):
        session = 'f' * 32
        context = {'role': 'user', 'content': [
            {'type': 'text', 'text': '工具结果 c1 的观察图。'},
            {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,AAAA'}},
        ]}
        self._write(session, [
            {'event': 'request', 'model': 'm', 'ts': 400, 'messages': [
                {'role': 'user', 'content': 'draw'},
            ]},
            {'event': 'response', 'ts': 401, 'text': 'ok', 'tool_calls': []},
            {'event': 'request', 'model': 'm', 'ts': 402, 'messages': [
                {'role': 'user', 'content': 'draw'},
                {'role': 'assistant', 'content': 'ok'},
                context,
            ]},
            {'event': 'response', 'ts': 403, 'text': 'step2', 'tool_calls': []},
        ])
        data = trajectory.build(session)
        self.assertEqual(data['stats']['turns'], 1)
        self.assertEqual(data['stats']['steps'], 2)
        user_cells = [cell for group in data['turns'][0]['groups']
                      for cell in group['cells'] if cell['kind'] == 'user']
        self.assertEqual(len(user_cells), 1)
        self.assertEqual(user_cells[0]['images'], [])

    def test_stream_hook_records_time_to_first_token(self):
        session = '1' * 32
        session_log.bind(session)
        try:
            chunks = list(session_log._record_stream(
                {'messages': [{'role': 'user', 'content': 'hi'}], 'model': 'm'},
                lambda: iter([{'type': 'reasoning', 'content': 'r'},
                              {'type': 'text', 'content': 'ok'}]),
            ))
        finally:
            session_log.unbind()
        self.assertEqual([chunk['type'] for chunk in chunks], ['reasoning', 'text'])
        events = session_log.read_events(session)
        request = next(event for event in events if event['event'] == 'request')
        response = next(event for event in events if event['event'] == 'response')
        self.assertEqual(request['messages'][0]['content'], 'hi')
        self.assertEqual(response['text'], 'ok')
        self.assertIn('ttft_ms', response)
        self.assertGreaterEqual(response['ttft_ms'], 0)

    def test_transient_web_run_logs_trace_events(self):
        session = '2' * 32
        session_log.bind(session, transient=True)
        try:
            list(session_log._record_stream(
                {'messages': [{'role': 'user', 'content': 'draw'}], 'model': 'm'},
                lambda: iter([{'type': 'tool_call', 'tool': 'web_stroke',
                               'args': {'x': 1}, 'id': 'c1'}]),
            ))
            session_log._record_tool(
                {'tool_name': 'web_stroke', 'args': {'x': 1}}, '{"ok":true}')
        finally:
            session_log.unbind()
        events = session_log.read_events(session)
        self.assertEqual([event['event'] for event in events],
                         ['trace/request', 'trace/response', 'trace/tool_result'])
        self.assertEqual(session_log.derive_messages(session), [])

        data = trajectory.build(session)
        self.assertEqual(data['stats']['steps'], 1)
        self.assertEqual(data['stats']['tools'], 1)
        group = data['turns'][0]['groups'][0]
        self.assertEqual(group['request_line'], 1)
        self.assertEqual(group['response_line'], 2)
        tool = [cell for cell in group['cells'] if cell['kind'] == 'tool'][0]
        self.assertEqual(tool['status'], 'done')

    def test_trace_context_images_and_synthetic_skip(self):
        session = '3' * 32
        image = {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,AAAA'}}
        context = {'role': 'user', 'content': [
            {'type': 'text', 'text': '工具结果 c1 的观察图。'}, image]}
        self._write(session, [
            {'event': 'trace/request', 'model': 'm', 'ts': 10.0, 'messages': [
                {'role': 'system', 'content': 'sys'},
                {'role': 'user', 'content': 'draw'},
            ]},
            {'event': 'trace/response', 'ts': 11.0, 'text': '', 'ttft_ms': 10,
             'tool_calls': [{'tool': 'web_stroke', 'args': {}, 'id': 'c1'}]},
            {'event': 'trace/tool_result', 'ts': 11.1, 'tool': 'web_stroke',
             'args': {}, 'result': 'ok'},
            {'event': 'trace/request', 'model': 'm', 'ts': 12.0, 'messages': [
                {'role': 'system', 'content': 'sys'},
                {'role': 'user', 'content': 'draw'},
                {'role': 'assistant', 'content': None},
                {'role': 'tool', 'tool_call_id': 'c1', 'content': 'ok'},
                context,
            ]},
            {'event': 'trace/response', 'ts': 13.0, 'text': 'done', 'ttft_ms': 10},
            {'event': 'request', 'synthetic': True, 'ts': 13.1, 'messages': [
                {'role': 'user', 'content': 'draw'}]},
            {'event': 'response', 'synthetic': True, 'ts': 13.2, 'text': 'done'},
        ])
        data = trajectory.build(session)
        self.assertEqual(data['stats']['steps'], 2)
        groups = data['turns'][0]['groups']
        self.assertEqual(groups[1]['request_images'], 1)
        context_cells = [cell for cell in groups[1]['cells'] if cell['kind'] == 'context']
        self.assertEqual(len(context_cells), 1)
        self.assertEqual(len(context_cells[0]['images']), 1)
        # 合成事件在存在 trace 时被跳过，不产生重复轮次
        self.assertEqual(sum(len(group['cells']) for group in groups), 6)

    def test_mixed_old_synthetic_and_new_trace_turns(self):
        session = '4' * 32
        self._write(session, [
            {'event': 'request', 'ts': 20.0, 'model': 'm', 'messages': [
                {'role': 'user', 'content': 'old turn'}]},
            {'event': 'response', 'ts': 20.1, 'text': 'old reply', 'tool_calls': []},
            {'event': 'trace/request', 'ts': 21.0, 'model': 'm', 'messages': [
                {'role': 'user', 'content': 'old turn'},
                {'role': 'assistant', 'content': 'old reply'},
                {'role': 'user', 'content': 'new turn'}]},
            {'event': 'trace/response', 'ts': 21.1, 'text': 'new reply', 'tool_calls': []},
            {'event': 'request', 'ts': 21.2, 'model': 'm', 'synthetic': True, 'messages': [
                {'role': 'user', 'content': 'old turn'},
                {'role': 'assistant', 'content': 'old reply'},
                {'role': 'user', 'content': 'new turn'}]},
            {'event': 'response', 'ts': 21.3, 'text': 'new reply', 'tool_calls': [],
             'synthetic': True},
        ])
        data = trajectory.build(session)
        self.assertEqual(data['stats']['turns'], 2)
        self.assertEqual([turn['turn'] for turn in data['turns']], [1, 2])
        first = [cell for group in data['turns'][0]['groups'] for cell in group['cells']]
        second = [cell for group in data['turns'][1]['groups'] for cell in group['cells']]
        self.assertEqual([cell['kind'] for cell in first], ['user', 'message'])
        self.assertEqual([cell['kind'] for cell in second], ['user', 'message'])

    def test_trace_requests_are_stored_as_deltas_and_restored(self):
        session = '5' * 32
        context = {'role': 'user', 'content': [
            {'type': 'text', 'text': '工具结果 c1 的观察图。'},
            {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,AAAA'}},
        ]}
        session_log.bind(session, transient=True)
        try:
            list(session_log._record_stream(
                {'model': 'm', 'messages': [
                    {'role': 'system', 'content': 'sys'},
                    {'role': 'user', 'content': 'draw'},
                ]}, lambda: iter([{'type': 'text', 'content': 'plan'}])),
            )
            list(session_log._record_stream(
                {'model': 'm', 'messages': [
                    {'role': 'system', 'content': 'sys'},
                    {'role': 'user', 'content': 'draw'},
                    {'role': 'assistant', 'content': 'plan'},
                    {'role': 'tool', 'tool_call_id': 'c1', 'content': 'ok'},
                    context,
                ]}, lambda: iter([{'type': 'text', 'content': 'done'}])),
            )
        finally:
            session_log.unbind()
        events = session_log.read_events(session)
        requests = [event for event in events if event['event'] == 'trace/request']
        self.assertEqual(requests[0]['base'], 0)
        self.assertEqual(len(requests[0]['appended']), 2)
        self.assertEqual(requests[1]['base'], 2)
        self.assertNotIn('messages', requests[1])

        raw = trajectory_store.raw_event(session, 3)
        self.assertEqual(len(raw['event']['messages']), 5)
        data = trajectory.build(session)
        self.assertEqual(data['stats']['steps'], 2)
        self.assertEqual(data['turns'][0]['groups'][1]['request_messages'], 5)


if __name__ == '__main__':
    unittest.main()
