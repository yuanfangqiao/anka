"""Production transport with scripted model decisions and predictable visible evidence."""

GESTURES_REQUEST = '通用交互闭环验收'
LOCAL_REPAIR_REQUEST = '修正当前画板的局部线条'


def call(tool, **args):
    return {'type': 'tool_call', 'tool': 'web_' + tool, 'args': args}


def gestures_run(results):
    n = len(results)
    last = results[-1] if results else {}

    def target(name):
        return next(item['id'] for item in last['elements'] if item['name'] == name)

    if n == 0:
        yield call('open_app', appId='web-use-precision')
    elif n in (1, 4, 6, 8, 10, 12, 14):
        yield call('observe')
    elif n == 2:
        args = {'observationId': last['observationId'], 'target': target('交互按钮')}
        yield call('hover', **args, expect='显示了提示')
        yield call('double_tap', **args, expect='双击已打开')
    elif n == 5:
        assert '显示了提示' in last['text'] and '双击已打开' not in last['text']
        yield call('double_tap', observationId=last['observationId'], target=target('交互按钮'), expect='双击已打开')
    elif n == 7:
        yield call('press', observationId=last['observationId'], target=target('交互按钮'),
                   key='Escape', expect='已关闭提示')
    elif n == 9:
        yield call('drag', observationId=last['observationId'], target=target('候选卡片'),
                   destination=target('目标槽位'), expect='卡片已移入目标槽位')
    elif n == 11:
        yield call('drag', observationId=last['observationId'], target=target('候选卡片'),
                   destination=target('不可放置'))
    elif n == 13:
        assert results[11].get('code') == 'drop_refused', results[11]
        assert '异常放置' not in last['text']
        button = next(item['id'] for item in last['elements'] if item['name'] == '编辑')
        yield call('tap', observationId=last['observationId'], target=button, expect='正在编辑项目')
    elif n == 15:
        yield call('fill', observationId=last['observationId'], target=target('项目标题'), text='模板')
    elif n == 16:
        assert last['observeAgain'] is False and last['feedback']['valueMatches'] is True
        assert last['observationId'] != results[14]['observationId']
        yield call('fill', observationId=last['observationId'], target=target('项目标题'), text=' 追加', mode='append')
    else:
        assert n == 17 and last['feedback']['value'] == '模板 追加', last
        assert results[3]['code'] == 'observe_then_decide', results[3]
        assert all(results[i]['feedback']['status'] == 'confirmed' for i in (2, 5, 7, 9, 13, 15, 16)), results
        yield {'type': 'text', 'content': '通用交互闭环验收通过'}


def local_repair_run(results):
    n = len(results)
    last = results[-1] if results else {}
    if n == 0:
        yield call('open_app', appId='anka-quickdraw')
    elif n in (1, 3, 6, 8):
        yield call('observe', image=True, scope='canvas')
    elif n == 2:
        pen = next(item['id'] for item in last['elements'] if (item.get('name') or '').startswith('Draw'))
        yield call('tap', observationId=last['observationId'], target=pen)
    elif n in (4, 5, 9):
        paths = {
            4: [[[.16, .37], [.43, .37]]],
            5: [[[.61, .34], [.78, .34]]],
            9: [{'start': [.61, .37], 'segments': [
                {'to': [.78, .37], 'control1': [.64, .28], 'control2': [.75, .28]},
            ]}],
        }
        yield call('stroke', observationId=last['observationId'], strokes=paths[n])
    elif n == 7:
        undo = next(item['id'] for item in last['elements'] if (item.get('name') or '').startswith('Undo'))
        yield call('tap', observationId=last['observationId'], target=undo)
    else:
        assert n == 10
        lines = [results[i]['feedback']['pixels'] for i in (4, 5, 9)]
        assert all(line['count'] > 0 for line in lines), lines
        assert abs(lines[0]['bounds'][0] + lines[0]['bounds'][2] - .43) < .017, lines[0]
        assert lines[2]['bounds'][3] > .045, lines[2]
        yield {'type': 'text', 'content': '已在当前画板局部修正并核对'}
