import json
import unittest
from unittest.mock import patch

from app.trajectory import build


class TrajectoryReceiptsTests(unittest.TestCase):
    def test_legacy_block_is_not_attributed_to_the_next_build(self):
        inputs = {'name': 'start_build'}
        events = [
            {'event': 'trace/request', 'messages': [{'role': 'user', 'content': 'build'}]},
            {'event': 'trace/response', 'tool_calls': [{'id': 'blocked', 'tool': 'web_app_action', 'args': inputs}]},
            {'event': 'trace/request', 'base': 1, 'appended': [
                {'role': 'assistant', 'tool_calls': [{'id': 'blocked', 'function': {'name': 'web_app_action'}}]},
                {'role': 'tool', 'tool_call_id': 'blocked', 'content': '{"ok":false,"code":"observation_required"}'}]},
            {'event': 'trace/response', 'tool_calls': [{'id': 'built', 'tool': 'web_app_action', 'args': inputs}]},
            {'event': 'trace/tool_result', 'tool': 'web_app_action', 'args': inputs, 'result': '{"run":"RUN-1065"}'},
        ]
        self.assertEqual(self.receipts(events),
                         [('blocked', 'error', {'ok': False, 'code': 'observation_required'}),
                          ('built', 'done', {'run': 'RUN-1065'})])

    def test_out_of_order_results_with_identical_arguments(self):
        calls = [{'id': key, 'tool': 'web_app_action', 'args': {}} for key in ['one', 'two']]
        events = [{'event': 'request', 'messages': [{'role': 'user', 'content': 'check'}]},
                  {'event': 'response', 'tool_calls': calls}]
        for call in reversed(calls):
            events.append({'event': 'tool_result', 'tool': 'web_app_action', 'call_id': call['id'],
                           'args': {}, 'result': json.dumps(call['id'])})
        self.assertEqual(self.receipts(events), [('one', 'done', 'one'), ('two', 'done', 'two')])

    @staticmethod
    def receipts(events):
        with patch('app.plugins.session_log.read_events', return_value=[
                {**event, 'ts': i + 1} for i, event in enumerate(events)]):
            data = build('test')
        return [(cell['callId'], cell['status'], json.loads(cell['outputDetail']))
                for turn in data['turns'] for group in turn['groups'] for cell in group['cells']
                if cell['kind'] == 'tool']
