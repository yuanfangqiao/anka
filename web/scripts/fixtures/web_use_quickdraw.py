"""Deterministic Quickdraw scenarios using the same Web Use transport as a real model."""
import json
import time

DRAW_REQUEST = '用 Quickdraw 新开画板，批量绘制一只猫抓老鼠，逐笔播放'
OBSERVE_REQUEST = '画布观察回归'
RETRY_REQUEST = '重复绘制错误回归'


def call(tool, **args):
    return {'type': 'tool_call', 'tool': tool, 'args': args}


def stroke(observation):
    return call('web_stroke', observationId=observation['observationId'],
                strokes=[[[.28, .31], [.34, .28], [.39, .35]]])


def observation_run(results):
    n = len(results)
    last = results[-1] if n else {}
    if n == 0:
        yield call('web_open_app', appId='anka-quickdraw')
    elif n < 16:
        yield {'type': 'reasoning', 'content': '正在核对画板工具和位置。'}
        yield call('web_observe')
    elif n == 16:
        yield call('web_observe', image=True, scope='app')
    elif n == 17:
        assert last['image']['source'] == 'dom', last
        yield stroke(last)
    elif n == 18:
        assert last.get('code') == 'wrong_image_source', last
        yield call('web_observe', image=True, scope='canvas')
    elif n == 19:
        assert last['image']['source'] == 'canvas', last
        assert sum(e.get('primaryCanvas', False) for e in last['elements']) == 1
        yield {'type': 'reasoning', 'content': '已取得主画布，开始第一笔。'}
        time.sleep(.6)  # Allow the mounted chat list to scroll after observing.
        yield stroke(last)
    elif n == 20:
        assert last.get('performed') == 'stroke', last
        yield call('web_observe', image=True, scope='canvas')
    elif n == 21:
        time.sleep(.7)  # The browser test scrolls a container inside this iframe.
        yield stroke(last)
    else:
        assert last.get('code') == 'stale_observation', last
        yield {'type': 'text', 'content': '画布观察回归通过'}


def drawing_run(results, continuing=False):
    last = results[-1] if results else {}
    if not results:
        yield call('web_open_app', appId='anka-quickdraw')
    elif last.get('performed') == 'app_action':
        result = last['result']
        assert result['completed'] == result['total'] == len(CAT_AND_MOUSE), result
        yield {'type': 'text', 'content': '猫抓老鼠已画完'}
    elif 'observationId' in last:
        resume = continuing or any(r.get('code') == 'resume_required' for r in results)
        action = 'resume-freehand' if resume else 'draw-freehand'
        if not any(a['name'] == action for a in last.get('actions', [])):
            assert len(results) < 6, last
            time.sleep(.15)
            yield call('web_observe')
            return
        payload = {} if resume else {'title': '猫抓老鼠', 'strokes': CAT_AND_MOUSE}
        yield call('web_app_action', name=action, observationId=last['observationId'],
                   json=json.dumps(payload, ensure_ascii=False))
    else:
        yield call('web_observe')


def repeated_error_run(results):
    last = results[-1] if results else {}
    if not results:
        yield call('web_open_app', appId='anka-quickdraw')
    elif 'observationId' in last:
        yield stroke(last)
    else:
        assert sum(r.get('code') == 'canvas_image_missing' for r in results) < 3
        yield call('web_observe')


CAT_AND_MOUSE = [{'points': points, 'color': color} for color, points in [
    ('orange', [[.16,.56],[.13,.42],[.18,.32],[.29,.27],[.40,.32],[.46,.45],[.42,.54],[.32,.58],[.16,.56]]),
    ('orange', [[.37,.34],[.41,.22],[.49,.18],[.58,.24],[.60,.34],[.54,.43],[.46,.43]]),
    ('orange', [[.42,.23],[.41,.09],[.48,.19]]),
    ('orange', [[.52,.20],[.57,.08],[.58,.24]]),
    ('black', [[.53,.27],[.54,.30]]),
    ('black', [[.59,.34],[.62,.35],[.59,.37]]),
    ('black', [[.57,.38],[.63,.40],[.67,.40]]),
    ('black', [[.58,.40],[.62,.43],[.65,.44]]),
    ('orange', [[.42,.49],[.51,.50],[.65,.43],[.69,.45],[.65,.48],[.52,.58],[.43,.57]]),
    ('orange', [[.22,.53],[.25,.64],[.19,.70],[.14,.70],[.18,.63],[.16,.56]]),
    ('orange', [[.29,.58],[.36,.64],[.34,.71],[.30,.71],[.31,.66],[.24,.63]]),
    ('orange', [[.14,.42],[.09,.38],[.05,.27],[.07,.18],[.12,.16],[.14,.20],[.11,.26],[.12,.33],[.17,.37]]),
    ('black', [[.22,.34],[.24,.40],[.23,.43]]),
    ('black', [[.30,.31],[.32,.37],[.31,.40]]),
    ('grey', [[.71,.64],[.73,.55],[.79,.51],[.84,.54],[.92,.60],[.86,.65],[.78,.68],[.71,.64]]),
    ('grey', [[.80,.54],[.79,.47],[.83,.44],[.87,.49],[.85,.55]]),
    ('black', [[.86,.55],[.87,.57]]),
    ('black', [[.91,.60],[.93,.61]]),
    ('grey', [[.72,.63],[.66,.64],[.63,.68],[.62,.73],[.66,.75]]),
    ('grey', [[.78,.67],[.81,.72],[.84,.72]]),
    ('grey', [[.85,.66],[.88,.70],[.91,.70]]),
    ('blue', [[.58,.50],[.61,.49]]),
    ('blue', [[.55,.54],[.59,.53]]),
    ('blue', [[.66,.58],[.69,.57]]),
]]
