"""Evidence and execution rules for one Web Use turn."""
import json
import re
import time

from .bridge import Observation, RECOVERABLE_OBSERVATION_ERRORS

READ_ONLY = frozenset({'web_list_apps', 'web_observe'})
STATUS = {
    'confirmed': '已核对预期变化',
    'changed': '观察到页面变化',
    'rejected': '页面返回错误',
    'unconfirmed': '结果待确认',
    'dispatched': '动作已发送',
    'observed': '已观察',
    'blocked': '操作被拦截',
}
SAFE_ID = re.compile(r'[a-zA-Z0-9_.-]{1,80}')
EXPLICIT_BATCH_DRAW = re.compile(r'批量(?:逐笔)?(?:绘制|画图|画)|draw-freehand', re.IGNORECASE)


def payload(result):
    try:
        value = json.loads(str(result))
        return value if isinstance(value, dict) else {}
    except ValueError:
        return {}


def object_value(value):
    return value if isinstance(value, dict) else {}


def blocked(code, message):
    return json.dumps({'ok': False, 'code': code, 'error': message}, ensure_ascii=False)


class WebRun:
    def __init__(self, model, request=''):
        self.model = model
        self.allow_batch_drawing = bool(EXPLICIT_BATCH_DRAW.search(request))
        self.steps = []
        self.app_id = None
        self.mutation_used = False
        self.needs_observation = False
        self.failures = {}
        self.stop_reason = 'interrupted'
        self.last_feedback = None
        self.visual_pending = False
        self.visual_actions = 0

    def begin_turn(self):
        self.mutation_used = False

    def execute(self, tools, name, args, *, call_id=None):
        start = time.monotonic()
        if not isinstance(args, dict):
            result = blocked('invalid_arguments', '工具参数必须是 JSON 对象')
            args = {}
        elif name not in READ_ONLY and self.mutation_used:
            result = blocked('observe_then_decide', '本轮已有页面动作。请根据返回的最新证据决定下一步。')
        elif self.needs_observation and name not in READ_ONLY:
            result = blocked('observation_required', '上次动作的结果待核对。请先观察当前页面再决定下一步。')
        elif name == 'web_app_action' and args.get('name') == 'draw-freehand' and not self.allow_batch_drawing:
            self.mutation_used = True
            result = blocked('batch_drawing_not_requested',
                             '这次绘制应在现有界面分组完成。先按要求新建或定位画板，观察画布，再用 web_stroke。')
        else:
            self.mutation_used |= name not in READ_ONLY
            result = tools.execute(name, args, call_id=call_id)
        data = payload(result)
        if name == 'web_observe' and not self.allow_batch_drawing and isinstance(data.get('actions'), list):
            actions = [action for action in data['actions']
                       if object_value(action).get('name') != 'draw-freehand']
            if len(actions) != len(data['actions']):
                data['actions'] = actions
                body = json.dumps(data, ensure_ascii=False)
                result = Observation(body, result.image, result.before_image) if isinstance(result, Observation) else body
        if name == 'web_observe' and data.get('observationId') and (
                not self.visual_pending or isinstance(result, Observation)):
            self.needs_observation = False
            self.last_feedback = None
            self.visual_pending = False
        app_id = data.get('appId')
        if isinstance(app_id, str) and SAFE_ID.fullmatch(app_id):
            self.app_id = app_id
        feedback = object_value(data.get('feedback'))
        if data.get('performed'):
            self.last_feedback = feedback.get('status', 'dispatched')
            if name == 'web_stroke' and self.last_feedback == 'changed':
                self.visual_actions += 1
            self.needs_observation = bool(data.get('observeAgain')) and self.last_feedback != 'confirmed'
            self.visual_pending = name == 'web_stroke' and data.get('observeAgain') is True
        if name == 'web_open_app' and data.get('ready'):
            self.needs_observation = True
        if isinstance(data.get('code'), str) and data['code'] in RECOVERABLE_OBSERVATION_ERRORS:
            self.needs_observation = True
            if data['code'] in ('resume_required', 'action_timeout', 'partial_action'):
                self.last_feedback = 'unconfirmed'
        display, trace = self.record(name, args, data, isinstance(result, Observation), start)
        if call_id:
            self.steps[-1]['callId'] = call_id
        return result, display, trace

    def record(self, name, args, data, has_image, start):
        feedback = object_value(data.get('feedback'))
        picture = object_value(data.get('image'))
        code = data.get('code')
        status = feedback.get('status')
        if data.get('ok') is False or not data:
            status = 'blocked'
        elif name in READ_ONLY:
            status = 'observed'
        elif not isinstance(status, str) or status not in STATUS:
            status = 'dispatched'
        trace = {'status': status, 'elapsed_ms': round((time.monotonic() - start) * 1000),
                 'model': self.model, 'expected': 'page_text' if args.get('expect') else
                 'field_value' if name == 'web_fill' else 'canvas_change' if name == 'web_stroke' else None}
        for key, value in (('app', self.app_id), ('target', data.get('target') or args.get('target')),
                           ('action', args.get('name') if name == 'web_app_action' else None), ('code', code)):
            if isinstance(value, str) and SAFE_ID.fullmatch(value):
                trace[key] = value
        pointer_source = data.get('pointerSource')
        if pointer_source in ('click', 'command_entry', 'navigation', 'app_entry', 'none'):
            trace['pointer_source'] = pointer_source
        if name == 'web_observe' or has_image or data.get('imageErrorCode'):
            source = picture.get('source')
            trace['source'] = source if source in ('canvas', 'dom') else 'structure'
            if not has_image and (args.get('image') is True or data.get('imageErrorCode')):
                trace['image_unavailable'] = True
        if feedback.get('valueMatches') is not None:
            trace['value_matches'] = feedback['valueMatches'] is True
        pixels = object_value(feedback.get('pixels'))
        if type(pixels.get('count')) is int:
            trace['changed_pixels'] = pixels['count']
        if type(data.get('strokes')) is int:
            trace['strokes'] = data['strokes']
        if data.get('ready') is True and name == 'web_open_app':
            trace['status'] = status = 'confirmed'
        errors = feedback.get('errors') or []
        display = STATUS[status]
        if status == 'blocked':
            error = data.get('error')
            display = error[:400] if isinstance(error, str) and error else '工具未能返回有效结果'
        elif isinstance(errors, list) and errors and isinstance(errors[0], str):
            display += ' · ' + errors[0][:120]
        elif trace.get('image_unavailable'):
            display += ' · 截图未返回'
        target_label = data.get('targetLabel')
        if isinstance(target_label, str) and target_label:
            display += ' · ' + target_label[:96]
        self.steps.append({'name': name, 'args': {}, 'result': STATUS[status], 'trace': trace})
        return display, trace

    def finish(self):
        if self.needs_observation and self.last_feedback in ('changed', 'unconfirmed'):
            self.stop_reason = 'verification_pending'
            return '\n\n网页操作结果待确认，请以当前页面为准。'
        self.stop_reason = 'model_returned'
        return ''

    def limit_note(self):
        if self.visual_actions:
            return f'已核对 {self.visual_actions} 组画布变化。当前作品保留，整项任务尚未验证完成。'
        return ''

    def repeated_failure(self, name, result):
        data = payload(result)
        code = data.get('code')
        if not isinstance(code, str) or code not in RECOVERABLE_OBSERVATION_ERRORS:
            if data.get('ok') is not False:
                self.failures = {key: count for key, count in self.failures.items() if key[0] != name}
            return None
        key = (name, code)
        self.failures[key] = self.failures.get(key, 0) + 1
        if self.failures[key] >= 3:
            error = data.get('error')
            return error[:400] if isinstance(error, str) and error else '动作需要重新观察'
        return None
