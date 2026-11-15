import time

PRECISION_REQUEST = '宿主通用定位与动作核对验收'


def precision_run(results, messages):
    last = results[-1] if results else {}
    n = len(results)

    def call(tool, **args):
        return {'type': 'tool_call', 'tool': 'web_' + tool, 'args': args}

    def action(tool, **args):
        return call(tool, observationId=last['observationId'], **args)

    def target(name, row=None):
        return next(item['id'] for item in last['elements'] if item['name'] == name
                    and (row is None or {'role': 'row', 'name': row} in item.get('context', [])))

    if n == 0:
        yield call('open_app', appId='web-use-precision')
    elif n in (1, 3, 5, 7, 9, 11):
        yield call('observe')
    elif n == 2:
        target_a = target('编辑', '项目 A')
        assert target_a != target('编辑', '项目 B')
        time.sleep(.45)  # Browser replaces and reorders both rows after the observation.
        yield action('tap', target=target_a, expect='正在编辑项目 A')
    elif n == 4:
        yield action('tap', target=target('编辑', '项目 B'))
    elif n == 6:
        yield action('fill', target=target('项目标题'), text='待保存')
    elif n == 8:
        yield action('tap', target=target('保存'), expect='已保存')
    elif n == 10:
        yield action('tap', target=target('保存'), expect='已保存')
    elif n == 12:
        yield action('tap', target=target('关闭'))
    elif n == 13:
        yield call('observe', image=True, scope='canvas', region=[.25, .25, .5, .5])
    elif n == 14:
        assert last['image']['region'] == [.25, .25, .5, .5]
        assert last['image']['width'] == 200
        yield action('stroke', strokes=[[[.2, .2], [.3, .3]]])
    elif n == 15:
        assert last['feedback']['status'] == 'changed', last
        pixels = last['feedback']['pixels']
        assert pixels['count'] == 36 and abs(pixels['bounds'][0] - .2) < .02, pixels
        assert last['feedback']['landingPoints'] == [[.2, .2]]
        assert last['observeAgain'] is False
        pictures = [item for item in messages[-1]['content'] if item['type'] == 'image_url']
        assert len(pictures) == 2 and pictures[0] != pictures[1]
        yield action('stroke', strokes=[[[.6, .9], [.7, .95]]])
    else:
        assert n == 16
        assert results[2]['feedback']['status'] == 'confirmed', results[2]
        assert results[4].get('code') == 'target_obstructed', results[4]
        assert results[6]['feedback']['valueMatches'] is True, results[6]
        assert results[8]['feedback']['status'] == 'rejected', results[8]
        assert results[8]['feedback']['errors'] == ['保存失败，服务暂不可用'], results[8]
        assert results[10].get('code') == 'unchanged_retry', results[10]
        assert last['feedback']['status'] == 'unconfirmed', last
        assert last['feedback']['pixels']['count'] == 0, last
        yield {'type': 'text', 'content': '通用定位与动作核对验收完成'}
