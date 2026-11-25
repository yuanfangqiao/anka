"""Record model requests and streamed responses, assigning tool IDs before dispatch."""

import time
import uuid

from app import attachments, trajectory_format as fmt


def record_stream(options, next_fn, session, state, append):
    """llm/stream waterfall：记请求（权威 messages 快照）+ 流式响应。

    transient（网页操作）会话仍写 `trace/request` / `trace/response`：这些事件
    不参与模型历史投影（`_derive` 只读 request/response），但轨迹需要原样的
    每次请求/响应与截图证据。
    """
    transient = getattr(state, 'transient', False)
    prefix = 'trace/' if transient else ''
    messages = options.get('messages', [])
    model = options.get('model', '?')
    source = 'web' if transient else 'chat'
    logged = attachments.capture_messages(messages, source=source)

    if transient:
        # 只存增量：trace 请求按「上一条真实历史 + 本次追加」记录，避免每一步
        # 重复整段历史与截图；轨迹投影 / 原文接口负责还原完整请求。
        previous = getattr(state, 'trace_messages', [])
        real = fmt.strip_context(logged)
        if real[:len(previous)] == previous:
            request_event = {'event': f'{prefix}request', 'model': model,
                             'base': len(previous),
                             'appended': logged[len(previous):]}
        else:
            request_event = {'event': f'{prefix}request', 'model': model,
                             'messages': logged}
        state.trace_messages = real
    else:
        request_event = {'event': f'{prefix}request', 'model': model,
                         'messages': logged}
    append(session, request_event)

    acc = {'text': '', 'tool_calls': [], 'reasoning': ''}
    clock = {'reasoning': None, 'text': None, 'last': None, 'first': None,
             'started': time.time()}

    def _tap(source):
        for chunk in source:
            ctype = chunk.get('type')
            if clock['first'] is None:
                clock['first'] = time.time()
            if ctype == 'text':
                if clock['text'] is None:
                    clock['text'] = time.time()
                acc['text'] += chunk.get('content', '')
            elif ctype == 'reasoning':
                # 思考链：仅记录展示，不回灌模型上下文
                now = time.time()
                if clock['reasoning'] is None:
                    clock['reasoning'] = now
                clock['last'] = now
                acc['reasoning'] += chunk.get('content', '')
            elif ctype == 'tool_call':
                if not chunk.get('id'):
                    chunk = {**chunk, 'id': 'call_' + uuid.uuid4().hex}
                acc['tool_calls'].append({
                    'tool': chunk.get('tool'),
                    'args': chunk.get('args'),
                    'id': chunk.get('id'),
                })
            yield chunk

    yield from _tap(next_fn())

    response = {
        'event': f'{prefix}response',
        'text': acc['text'],
        'tool_calls': acc['tool_calls'],
    }
    if clock['first'] is not None:
        response['ttft_ms'] = int((clock['first'] - clock['started']) * 1000)
    if acc['reasoning']:
        response['reasoning'] = acc['reasoning']
        # 思考耗时：首段思考 → 首段正文（纯思考无正文时取末段思考）
        if clock['reasoning'] is not None:
            end = clock['text'] if clock['text'] is not None else clock['last']
            if end is not None:
                response['reasoning_ms'] = int((end - clock['reasoning']) * 1000)
    append(session, response)
