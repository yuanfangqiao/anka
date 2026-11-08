"""Isolated integration provider: the production harness, transport and page run unchanged."""
import base64
import json
import socket
from contextlib import asynccontextmanager

import uvicorn
from app import auth, deps, settings
from app.main import app

auth.save_users({
    'web-use-qa': {'password': auth.hash_password('web-use-fixture')},
    'other-qa': {'password': auth.hash_password('web-use-fixture')},
})

STEPS = ('web_list_apps', 'web_open_app', 'web_observe', 'web_fill', 'web_observe',
         'web_scroll', 'web_observe', 'web_tap', 'web_observe', 'web_tap', 'web_tap',
         'web_observe', 'web_tap', 'web_observe', 'web_fill', 'web_observe',
         'web_observe', 'web_tap', 'web_observe', 'web_observe', 'web_stroke', 'web_observe')


class FixtureModel:
    def stream(self, messages, model=None, tools=None, **_):
        names = {t['function']['name'] for t in tools or []}
        if 'web_observe' not in names:
            yield {'type': 'text', 'content': '普通对话未暴露网页工具'}
            return
        assert names == set(STEPS) | {'web_stroke'}, names
        start = max(i for i, m in enumerate(messages) if m['role'] == 'user'
                    and isinstance(m['content'], str))
        results = [json.loads(m['content']) for m in messages[start:] if m['role'] == 'tool']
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
        if n == 11:
            assert results[-1]['ok'] is False and '过期' in results[-1]['error']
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


original = app.router.lifespan_context


@asynccontextmanager
async def lifespan(instance):
    async with original(instance):
        deps.manager.ctx.get('llm').register_adapter(
            ['echo', *(m['id'] for m in settings.TOKENHUB_MODELS)], FixtureModel())
        yield


app.router.lifespan_context = lifespan
sock = socket.socket()
sock.bind(('127.0.0.1', 0))
print(f'WEB_USE_PORT={sock.getsockname()[1]}', flush=True)
uvicorn.Server(uvicorn.Config(app, log_level='warning')).run(sockets=[sock])
