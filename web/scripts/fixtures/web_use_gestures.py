import time


REQUEST = '手势和截图像素验收'
CURVES_REQUEST = '连续笔画验收'


def run_curves(results, messages):
    n = len(results)
    last = results[-1] if results else {}
    if 6 <= n <= 9:
        images = [part for message in messages if isinstance(message['content'], list)
                  for part in message['content'] if part['type'] == 'image_url']
        assert len(images) == (1 if n == 6 else 2), '该轮模型上下文缺少画布观察图'

    def call(tool, **args):
        return {'type': 'tool_call', 'tool': 'web_' + tool, 'args': args}

    def tap(name, **args):
        target = next(item['id'] for item in last['elements'] if item['name'] == name)
        return call('tap', observationId=last['observationId'], target=target, reviewImage=True, **args)

    if n == 0:
        yield call('open_app', appId='web-use-gestures')
    elif n in (1, 3):
        yield call('observe')
    elif n == 2:
        yield tap('聚焦后消失')
    elif n == 4:
        assert results[2]['code'] == 'target_obstructed'
        yield tap('开启绘图', expect='绘图已开启')
    elif n == 5:
        time.sleep(.85)  # The browser remains in the run while the model decides.
        yield call('observe', image=True, scope='canvas')
    elif n in (6, 7, 8):
        if n > 6:
            assert len(last['feedback']['landingPoints']) == 1
            assert last['strokes'] == 1 and last['feedback']['pixels']['count'] > 0, last
            assert last['image']['source'] == 'canvas' and last['observeAgain'] is False
        path = {
            6: {'start': [.27, .5], 'segments': [
                {'to': [.16, .225], 'control1': [.27, .3481], 'control2': [.22075, .225]},
                {'to': [.05, .5], 'control1': [.09925, .225], 'control2': [.05, .3481]},
                {'to': [.16, .775], 'control1': [.05, .6519], 'control2': [.09925, .775]},
                {'to': [.27, .5], 'control1': [.22075, .775], 'control2': [.27, .6519]},
            ]},
            7: {'start': [.34, .25], 'segments': [
                {'to': [.62, .75], 'control1': [.63, .08], 'control2': [.33, .92]},
            ]},
            8: {'start': [.71, .75], 'segments': [{'to': [.82, .2]}, {'to': [.94, .75]}]},
        }[n]
        yield call('stroke', observationId=last['observationId'], strokes=[path])
    elif n == 9:
        assert last['strokes'] == 1 and last['feedback']['pixels']['count'] > 0, last
        ids = [step['observationId'] for step in results[5:9]]
        assert len(set(ids)) == 4
        yield call('observe', image=True, scope='canvas')
    elif n == 10:
        target = next(item['id'] for item in last['elements'] if item['name'] == '改变外观')
        yield call('tap', target=target, observationId=last['observationId'])
    elif n == 11:
        assert last['feedback']['status'] == 'unconfirmed' and last['image']['source'] == 'dom'
        assert last['observeAgain'] is False and last['observationId'] != results[9]['observationId']
        assert messages[-1]['content'][-1]['type'] == 'image_url'
        target = next(item['id'] for item in last['elements'] if item['name'] == '记录点击')
        yield call('tap', target=target, observationId=last['observationId'], expect='点击已记录')
    elif n == 12:
        assert last['feedback']['status'] == 'confirmed'
        yield call('observe')
    elif n == 13:
        assert any(action['name'] == 'show-report' for action in last['actions'])
        yield call('app_action', observationId=last['observationId'], name='show-report', json='{"runId":"RUN-A"}')
    elif n == 14:
        assert last['result']['opened']
        yield call('observe')
    elif n == 15:
        assert last['route'].endswith('/report')
        yield call('app_action', observationId=last['observationId'], name='show-report', json='{"runId":"RUN-B"}')
    elif n == 16:
        assert last['result']['checked']
        yield call('observe')
    elif n == 17:
        yield call('open_app', appId='web-use-demo')
    elif n == 18:
        assert last['ready'] and last['appId'] == 'web-use-demo'
        yield call('observe')
    elif n == 19:
        assert last['appId'] == 'web-use-demo'
        yield call('open_app', appId='web-use-gestures')
    else:
        assert last['ready'] and last['appId'] == 'web-use-gestures'
        yield {'type': 'text', 'content': '连续笔画验收通过'}
        yield {'type': 'text', 'content': (
            '\n\n## 集成测试报告\n\n'
            '| 项目 | 结果 |\n| --- | --- |\n| **版本号** | `1.6.0-rc.1054` |\n\n'
            '- [查看报告](https://example.com/report)\n\n'
            '```text\n286 / 286 通过\n```\n\n'
            '<b id="markdown-raw">原样文本</b>'
        )}


def run_gestures(results):
    n = len(results)
    last = results[-1] if results else {}

    def call(name, **args):
        return {'type': 'tool_call', 'tool': 'web_' + name, 'args': args}

    def target(name):
        return next(item['id'] for item in last['elements'] if item['name'] == name)

    def action(name, **args):
        return call(name, observationId=last['observationId'], **args)

    if n == 0:
        yield call('open_app', appId='web-use-gestures')
    elif n in (1, 3, 5, 7, 9, 11, 13):
        yield call('observe')
    elif n == 2:
        yield action('fill', target=target('正文'), text='第一行\n第二行')
    elif n == 4:
        assert '隐私标记' not in last['text']
        yield action('scroll', target=target('轮播区'), dy=150)
    elif n == 6:
        assert results[4].get('code') == 'scroll_target_unavailable', results[4]
        yield action('scroll', target=target('横向列表'), dx=160)
    elif n == 8:
        assert results[6]['dx'] == 160 and results[6]['dy'] == 0, results[6]
        yield action('swipe', target=target('纵向列表'), direction='up')
    elif n == 10:
        assert results[8]['dy'] > 45 and results[8]['dx'] == 0, results[8]
        yield action('swipe', target=target('轮播区'), direction='left', expect='第 2 页')
    elif n == 12:
        assert results[10]['feedback']['status'] == 'confirmed'
        yield action('swipe', target=target('轮播区'), direction='right', expect='第 1 页')
    elif n == 14:
        assert results[12]['feedback']['status'] == 'confirmed'
        yield call('observe', image=True)
    elif n == 15:
        assert last['image']['source'] == 'dom'
        yield call('observe', image=True, scope='canvas', region=[.5, .25, .5, .5])
    elif n == 16:
        assert last['image']['source'] == 'canvas' and last['image']['width'] == 140
        yield action('tap', x=.5, y=.5, expect='点中绿色')
    elif n == 17:
        assert last['feedback']['status'] == 'confirmed'
        assert last['image']['region'] == [.5, .25, .5, .5]
        yield call('observe', image=True, scope='canvas')
    elif n == 18:
        yield action('swipe', **{'from': [.2, .5], 'to': [.8, .5]}, expect='手指已划过画板')
    elif n == 19:
        assert last['feedback']['status'] == 'confirmed' and last['dx'] == last['dy'] == 0
        yield call('observe', image=True, scope='canvas')
    elif n == 20:
        yield action('drag', **{'from': [.2, .5], 'to': [.8, .5]}, expect='已拖动到画板右侧')
    elif n == 21:
        assert last['feedback']['status'] == 'confirmed'
        yield call('observe', image=True, scope='canvas')
    elif n == 22:
        assert last.get('imageErrorCode') == 'image_capture_failed' and 'image' not in last, last
        yield action('tap', target=target('记录点击'), expect='点击已记录')
    else:
        assert n == 23 and last['feedback']['status'] == 'confirmed'
        assert results[2]['feedback']['valueMatches'] is True
        yield {'type': 'text', 'content': '手势和截图像素验收通过'}


def run_arrival_checks(results, handoff):
    count = len(results)
    last = results[-1] if results else {}
    if count == 0:
        yield {'type': 'tool_call', 'tool': 'web_open_app', 'args': {'appId': 'web-use-gestures'}}
    elif count in (1, 3, 5):
        yield {'type': 'tool_call', 'tool': 'web_observe', 'args': {}}
    elif count in (2, 4):
        phase = 'initial' if count == 2 else 'handoff' if handoff else 'ambiguous'
        yield {'type': 'tool_call', 'tool': 'web_app_action', 'args': {
            'name': 'route-check', 'json': '{"phase":"' + phase + '"}', 'observationId': last['observationId']}}
    else:
        assert results[2]['pointerSource'] == 'navigation', results[2]
        if handoff:
            assert results[4].get('code') == 'resume_required', results[4]
        else:
            assert results[4]['pointerSource'] == 'none', results[4]
        yield {'type': 'text', 'content': '导航状态已核对'}
