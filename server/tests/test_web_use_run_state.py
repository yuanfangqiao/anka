import json
import unittest
from unittest.mock import Mock

from app.plugins.web_use import validate
from app.web_use.bridge import Observation, WebUseError
from app.web_use.run_state import WebRun, payload


class StrokeArgumentsTests(unittest.TestCase):
    def test_stroke_accepts_legacy_points_and_a_mixed_path(self):
        validate('stroke', {'observationId': 'observation-1', 'strokes': [
            [[0, .3], [.8, .4]],
            {'start': [0, 0], 'segments': [
                {'to': [.5, .5]},
                {'to': [.9, 1], 'control1': [.6, .9], 'control2': [1, .95]},
            ]},
        ]})

    def test_stroke_rejects_malformed_curve_segments(self):
        valid = {'to': [1, .5], 'control1': [.2, .6], 'control2': [.7, .8]}
        for segments in (
            [],
            [{'to': [.1, .2], 'control1': [.3, .4]}],
            [{**valid, 'control2': [.7, 1.01]}],
            [{**valid, 'control2': [.7, float('nan')]}],
            [{**valid, 'extra': True}],
            [valid] * 64,
        ):
            with self.subTest(segments=segments), self.assertRaisesRegex(WebUseError, 'strokes'):
                validate('stroke', {'observationId': 'observation-1',
                                    'strokes': [{'start': [0, 0], 'segments': segments}]})


class WebRunTests(unittest.TestCase):
    def setUp(self):
        self.web = WebRun('fixture-model')
        self.tools = Mock()

    def test_malformed_tool_arguments_do_not_end_the_run(self):
        result, _, trace = self.web.execute(self.tools, 'web_app_action', [])
        self.assertEqual(payload(result)['code'], 'invalid_arguments')
        self.assertEqual(trace['status'], 'blocked')
        self.tools.execute.assert_not_called()

    def execute(self, command, result, **args):
        self.tools.execute.return_value = result if isinstance(result, Observation) else json.dumps(result)
        return self.web.execute(self.tools, 'web_' + command, args)

    def test_second_write_waits_for_model_and_unconfirmed_action_requires_observation(self):
        result = {'performed': 'tap', 'observeAgain': True, 'target': 'e7', 'targetLabel': '订单名称',
                  'feedback': {'status': 'rejected', 'errors': ['保存失败，私人内容']}}
        _, live_display, _ = self.execute('tap', result, target='e7', expect='私有确认文字')
        self.assertIn('保存失败', live_display)
        self.assertIn('订单名称', live_display)
        self.assertNotIn('私人内容', str(self.web.steps))
        self.assertNotIn('订单名称', str(self.web.steps))
        self.assertNotIn('私有确认文字', str(self.web.steps))
        self.assertEqual(payload(self.execute('tap', result)[0])['code'], 'observe_then_decide')
        self.web.begin_turn()
        self.assertEqual(payload(self.execute('tap', result)[0])['code'], 'observation_required')
        self.assertEqual(self.tools.execute.call_count, 1)
        self.execute('observe', {'observationId': 'observation-2', 'appId': 'test-app'})
        self.assertEqual(payload(self.execute('tap', result)[0])['feedback']['status'], 'rejected')

    def test_partial_canvas_action_needs_a_visual_observation(self):
        self.execute('stroke', {'performed': 'stroke', 'observeAgain': True,
                                'code': 'partial_action', 'feedback': {'status': 'unconfirmed'}})
        self.web.begin_turn()
        self.execute('observe', {'observationId': 'observation-2'})
        self.assertEqual(payload(self.execute('stroke', {})[0])['code'], 'observation_required')
        self.assertIn('待确认', self.web.finish())
        self.execute('observe', Observation('{"observationId":"observation-3"}', 'data:image/jpeg;base64,abc'))
        self.assertEqual(self.web.finish(), '')
        self.assertNotIn('base64', str(self.web.steps))

    def test_bulk_drawing_requires_explicit_request_but_resume_is_allowed(self):
        self.web = WebRun('fixture-model', '一笔一画画一个狗追着另外一条狗')
        result = {'performed': 'app_action', 'observeAgain': True}
        self.assertEqual(payload(self.execute('app_action', result, name='draw-freehand')[0])['code'],
                         'batch_drawing_not_requested')
        self.tools.execute.assert_not_called()
        available = {'observationId': 'observation-3',
                     'actions': [{'name': 'draw-freehand'}, {'name': 'resume-freehand'}]}
        read = self.execute('observe', Observation(json.dumps(available), 'image'))[0]
        self.assertEqual(payload(read)['actions'], [{'name': 'resume-freehand'}])
        self.assertEqual(read.image, 'image')
        self.web.begin_turn()
        self.assertEqual(payload(self.execute('app_action', result, name='resume-freehand')[0])['performed'],
                         'app_action')
        self.web = WebRun('fixture-model', '请批量绘制并逐笔播放')
        self.assertEqual(payload(self.execute('app_action', result, name='draw-freehand')[0])['performed'],
                         'app_action')
