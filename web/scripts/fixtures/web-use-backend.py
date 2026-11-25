"""Isolated integration provider: the production harness, transport and page run unchanged."""
import base64
import json
import os
import socket
import time
from contextlib import asynccontextmanager

import uvicorn
from fastapi import HTTPException, Request
from app import auth, deps, settings
from web_use_cicd import REQUEST as CICD_REQUEST, install_copy, run as cicd_run

if os.environ.get('ANKA_TEST_CICD') == '1':
    install_copy()
from app.main import app
from web_use_closed_loop import GESTURES_REQUEST, LOCAL_REPAIR_REQUEST, gestures_run, local_repair_run
from web_use_gestures import CURVES_REQUEST, REQUEST as TOUCH_REQUEST, run_arrival_checks, run_curves, run_gestures
from web_use_precision import PRECISION_REQUEST, precision_run
from web_use_quickdraw import DRAW_REQUEST, OBSERVE_REQUEST, RETRY_REQUEST, drawing_run, observation_run, repeated_error_run

auth.save_users({
    'web-use-qa': {'password': auth.hash_password('web-use-fixture')},
    'other-qa': {'password': auth.hash_password('web-use-fixture')},
})

STEPS = ('web_list_apps', 'web_open_app', 'web_observe', 'web_fill', 'web_observe',
         'web_scroll', 'web_observe', 'web_tap', 'web_observe', 'web_tap', 'web_tap',
         'web_observe', 'web_tap', 'web_observe', 'web_fill', 'web_observe',
         'web_observe', 'web_tap', 'web_observe', 'web_observe', 'web_stroke', 'web_observe')
DIAGRAM_REQUEST = '使用画板，画个 TCP 三次握手和四次挥手，新开一个画板'


class FixtureModel:
    def stream(self, messages, model=None, tools=None, **_):
        names = {t['function']['name'] for t in tools or []}
        if 'web_observe' not in names:
            yield {'type': 'text', 'content': '普通对话未暴露网页工具'}
            return
        assert names == set(STEPS) | {'web_app_action', 'web_double_tap', 'web_hover', 'web_press', 'web_drag', 'web_swipe'}, names
        start = max(i for i, m in enumerate(messages) if m['role'] == 'user'
                    and isinstance(m['content'], str))
        results = [json.loads(m['content']) for m in messages[start:] if m['role'] == 'tool']
        if messages[start]['content'] == '验证网页操作轮数':
            yield {'type': 'tool_call', 'tool': 'web_list_apps', 'args': {}}
            return
        if messages[start]['content'] == PRECISION_REQUEST:
            yield from precision_run(results, messages)
            return
        if messages[start]['content'] == GESTURES_REQUEST:
            yield from gestures_run(results)
            return
        if messages[start]['content'] == TOUCH_REQUEST:
            yield from run_gestures(results)
            return
        if messages[start]['content'] in ('导航接管验收', '导航歧义验收'):
            yield from run_arrival_checks(results, messages[start]['content'] == '导航接管验收')
            return
        if messages[start]['content'] == CICD_REQUEST:
            yield from cicd_run(results)
            return
        if messages[start]['content'] == CURVES_REQUEST:
            yield from run_curves(results, messages[start:])
            return
        if messages[start]['content'] == LOCAL_REPAIR_REQUEST:
            yield from local_repair_run(results)
            return
        if messages[start]['content'] == DIAGRAM_REQUEST:
            yield from diagram_run(results)
            return
        if messages[start]['content'] == OBSERVE_REQUEST:
            yield from observation_run(results)
            return
        if messages[start]['content'] == RETRY_REQUEST:
            yield from repeated_error_run(results)
            return
        if messages[start]['content'] in (DRAW_REQUEST, '继续'):
            yield from drawing_run(results, continuing=messages[start]['content'] == '继续')
            return
        if messages[start]['content'] == '程序坞验收':
            yield from dock_run(results)
            return
        n = len(results)
        if n >= len(STEPS):
            assert '1/1' in results[-1]['text'], results[-1]['text']
            editor = next(e for e in results[-1]['elements']
                          if e.get('editable') and '笔记正文' in e['label'])
            assert '床前明月光' in editor['label'], editor
            yield {'type': 'text', 'content': '网页操作验收完成'}
            return
        args = {}
        if n == 1:
            assert any(a['appId'] == 'web-use-demo' for a in results[-1]['apps'])
            args = {'appId': 'web-use-demo'}
        if n == 2:
            assert results[-1]['ready'] and results[-1]['appId'] == 'web-use-demo'
        if n == 3:
            assert not any(e['label'] == '私密字段' for e in results[-1]['elements'])
            control = next(e for e in results[-1]['elements'] if e.get('editable'))
            args = {'observationId': results[-1]['observationId'], 'target': control['id'], 'text': '海边'}
        if n == 4:
            assert results[-1].get('performed') == 'fill', results[-1]
        if n == 5:
            scroller = next(e for e in results[-1]['elements'] if e['label'] == '关卡列表')
            args = {'observationId': results[-1]['observationId'], 'target': scroller['id'], 'dy': 205}
        if n == 6:
            assert results[-1]['dy'] > 130
        if n == 7:
            button = next(e for e in results[-1]['elements'] if e['label'] == '打开海边')
            args = {'observationId': results[-1]['observationId'], 'target': button['id']}
        if n == 8:
            assert results[-1]['performed'] == 'tap'
            args = {'image': True, 'scope': 'canvas'}
        if n == 9:
            assert results[-1]['image']['source'] == 'canvas'
            visual = messages[-1]['content'][-1]['image_url']['url']
            assert base64.b64decode(visual.split(',', 1)[1]).startswith(b'\xff\xd8\xff')
        if n in (9, 10):
            args = {'observationId': results[8]['observationId'], 'x': .75, 'y': .40}
        if n == 10:
            assert results[-1]['performed'] == 'tap'
            assert results[-1]['image']['source'] == 'canvas'
        if n == 11:
            assert results[-1]['ok'] is False and results[-1]['code'] in ('stale_observation', 'observation_required')
        if n == 12:
            card = next(e for e in results[-1]['elements'] if e['label'] == '打开编辑器')
            assert card['role'] == 'clickable', card
            args = {'observationId': results[-1]['observationId'], 'target': card['id']}
        if n == 13:
            assert results[-1]['performed'] == 'tap', results[-1]
        if n == 14:
            editor = next(e for e in results[-1]['elements']
                          if e.get('editable') and e['label'] == '笔记正文')
            args = {'observationId': results[-1]['observationId'], 'target': editor['id'],
                    'text': '床前明月光，疑是地上霜。\n举头望明月，低头思故乡。'}
        if n == 15:
            assert results[-1]['performed'] == 'fill', results[-1]
        if n == 16:
            args = {'image': True}
        if n == 17:
            assert results[-1]['image']['source'] == 'dom', results[-1]
            assert results[-1]['image']['coordinateTap'] is True
            args = {'observationId': results[-1]['observationId'], 'x': .06, 'y': .94}
        if n == 18:
            assert results[-1]['performed'] == 'tap', results[-1]
        if n == 19:
            canvas = next(e for e in results[-1]['elements'] if e['label'] == '左右对比画板')
            args = {'image': True, 'scope': 'canvas', 'target': canvas['id']}
        if n == 20:
            assert results[-1]['image']['source'] == 'canvas', results[-1]
            args = {'observationId': results[-1]['observationId'],
                    'strokes': [[[.2, .3], [.4, .5], [.6, .3], [.5, .6]]]}
        if n == 21:
            assert results[-1]['performed'] == 'stroke', results[-1]
        yield {'type': 'tool_call', 'tool': STEPS[n], 'args': args}


def diagram_run(results):
    def call(tool, **args):
        return {'type': 'tool_call', 'tool': tool, 'args': args}

    last = results[-1] if results else {}
    if not results:
        yield call('web_open_app', appId='anka-quickdraw')
    elif last.get('performed') == 'app_action':
        assert [s['messages'] for s in last['result']['sections']] == [3, 4], last
        assert last['result']['shapeCount'] == 25, last
        yield {'type': 'text', 'content': '新建白板并画好了三次握手和四次挥手'}
    elif 'observationId' in last:
        action = next((item for item in last.get('actions', [])
                       if item['name'] == 'create-sequence-diagram'), None)
        if action is None:
            assert len(results) < 5, last
            time.sleep(.15)
            yield call('web_observe')
            return
        sections = [
            ('三次握手', [(0, 'SYN'), (1, 'SYN + ACK'), (0, 'ACK')]),
            ('四次挥手', [(0, 'FIN'), (1, 'ACK'), (1, 'FIN'), (0, 'ACK')]),
        ]
        payload = {'title': 'TCP 三次握手与四次挥手', 'participants': ['客户端', '服务端'],
                   'sections': [{'title': title, 'messages': [
                       {'from': side, 'to': 1 - side, 'label': label} for side, label in messages
                   ]} for title, messages in sections]}
        if not any(result.get('ok') is False for result in results):
            payload['sections'][0]['messages'][0]['to'] = 2
        yield call('web_app_action', name=action['name'], observationId=last['observationId'],
                   json=json.dumps(payload, ensure_ascii=False))
    else:
        yield call('web_observe')


def dock_run(results):
    def call(tool, **args):
        return {'type': 'tool_call', 'tool': tool, 'args': args}

    last = results[-1] if results else {}
    if not results:
        yield call('web_open_app', appId='web-use-demo')
    elif last.get('performed') == 'fill':
        yield call('web_observe')
    elif 'observationId' not in last:
        yield call('web_observe')
    elif any(e.get('editable') and e['label'] == '搜索关卡 = 海边' for e in last['elements']):
        assert any(result.get('code') == 'resume_required' for result in results), results
        yield {'type': 'text', 'content': '已重新观察并核对输入结果'}
    else:
        if not any(result.get('code') == 'resume_required' for result in results):
            assert not any(result.get('performed') == 'tap' for result in results), '接管前不应点击编辑器'
            control = next(e for e in last['elements'] if e['name'] == '打开编辑器')
            yield call('web_tap', observationId=last['observationId'], target=control['id'])
            return
        control = next(e for e in last['elements'] if e.get('editable'))
        yield call('web_fill', observationId=last['observationId'], target=control['id'], text='海边')


@app.post('/__fixture/audio/transcriptions')
async def fixture_transcription(request: Request):
    body = await request.body()
    if b'fixture-whisper' not in body or b'filename="voice.webm"' not in body:
        raise HTTPException(400, '录音未按转写协议上传')
    return {'text': '语音转写验收'}


original = app.router.lifespan_context
sock = socket.socket()
sock.bind(('127.0.0.1', 0))


@asynccontextmanager
async def lifespan(instance):
    async with original(instance):
        deps.manager.ctx.get('llm').register_adapter(
            ['echo', *(m['id'] for m in settings.TOKENHUB_MODELS)], FixtureModel())
        provider = settings.create_provider(name='测试语音识别',
                                            base_url=f'http://127.0.0.1:{sock.getsockname()[1]}/__fixture',
                                            models=[{'id': 'fixture-whisper', 'modalities': ['speech']}])
        settings.set_binding('asr', provider['id'], 'fixture-whisper')
        yield


app.router.lifespan_context = lifespan
print(f'WEB_USE_PORT={sock.getsockname()[1]}', flush=True)
uvicorn.Server(uvicorn.Config(app, log_level='warning')).run(sockets=[sock])
