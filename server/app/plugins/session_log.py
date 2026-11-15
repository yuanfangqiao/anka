"""
插件：session-log（函数插件 / 日志）

append-only 会话事件日志（DSH 式「模型可见即已记录」）：
- 挂 llm/stream（waterfall）记录每次发给模型的完整 messages（权威快照）与流式响应
- 挂 tools/post-execute（emit）记录工具调用与结果
- 网页操作（transient）写 trace/request、trace/response、trace/tool_result：
  保留每次真实调用与截图上下文，但不进入 derive_messages 的聊天历史；
  trace/request 只写 base+appended 增量，轨迹原文接口负责还原完整请求
- 按会话分文件（data/ai/sessions/<id>.jsonl），只追加不修改

会话绑定：chat worker 在起跑前调用 bind(session_id)，同一线程内所有
LLM 调用（含多轮 function calling）都记到同一会话；未绑定时兜底新建。

对外提供会话管理能力（供 /api/sessions 与前端侧栏使用）：
list_sessions / session_messages / delete_session / derive_messages。

对应 Cordis 的 packages/session/src/index.ts（ctx.sessions + deriveMessages）。
"""

import json
import logging
import threading
import time
import uuid

from app import attachments, settings, trajectory_format as fmt

log = logging.getLogger('agentos.session_log')

name = 'session-log'
inject = []

_SESSIONS_DIR = settings.SESSIONS_DIR
_tls = threading.local()


# ─── 会话上下文（线程本地）─────────────────────────────

def _current_session() -> str | None:
    return getattr(_tls, 'session_id', None)


def new_session_id() -> str:
    return uuid.uuid4().hex


def bind(session_id: str, *, transient: bool = False) -> None:
    """把当前工作线程绑定到指定会话（chat worker 调用）。"""
    _tls.session_id = session_id
    _tls.transient = transient
    _tls.trace_messages = []


def unbind() -> None:
    _tls.session_id = None
    _tls.transient = False
    _tls.trace_messages = []


def _append(session_id: str, event: dict) -> None:
    _SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    event['ts'] = time.time()
    line = json.dumps(event, ensure_ascii=False)
    with (_SESSIONS_DIR / f'{session_id}.jsonl').open('a', encoding='utf-8') as f:
        f.write(line + '\n')


# ─── 事件挂钩 ────────────────────────────────────────

def _record_stream(options, next_fn):
    """llm/stream waterfall：记请求（权威 messages 快照）+ 流式响应。

    transient（网页操作）会话仍写 `trace/request` / `trace/response`：这些事件
    不参与模型历史投影（`_derive` 只读 request/response），但轨迹需要原样的
    每次请求/响应与截图证据。
    """
    transient = getattr(_tls, 'transient', False)
    prefix = 'trace/' if transient else ''
    messages = options.get('messages', [])
    model = options.get('model', '?')
    source = 'web' if transient else 'chat'
    logged = attachments.capture_messages(messages, source=source)

    session = _current_session()
    if session is None:
        session = new_session_id()
        _tls.session_id = session
        _append(session, {'event': 'session/start', 'model': model})

    if transient:
        # 只存增量：trace 请求按「上一条真实历史 + 本次追加」记录，避免每一步
        # 重复整段历史与截图；轨迹投影 / 原文接口负责还原完整请求。
        previous = getattr(_tls, 'trace_messages', [])
        real = fmt.strip_context(logged)
        if real[:len(previous)] == previous:
            request_event = {'event': f'{prefix}request', 'model': model,
                             'base': len(previous),
                             'appended': logged[len(previous):]}
        else:
            request_event = {'event': f'{prefix}request', 'model': model,
                             'messages': logged}
        _tls.trace_messages = real
    else:
        request_event = {'event': f'{prefix}request', 'model': model,
                         'messages': logged}
    _append(session, request_event)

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
    _append(session, response)


def _record_tool(exec_ctx, result):
    """tools/post-execute（emit）：记工具调用与结果（网页操作写 trace/tool_result）。"""
    session = _current_session()
    if session is None:
        return
    event = 'trace/tool_result' if getattr(_tls, 'transient', False) else 'tool_result'
    _append(session, {
        'event': event,
        'tool': exec_ctx.get('tool_name'),
        'args': exec_ctx.get('args'),
        'result': str(result),
    })


def record_web_turn(session, model, history, user_input, images, reply, steps, stop_reason):
    """Keep action metadata for the UI without adding browser evidence to model history."""
    content = user_input
    if images:
        content = [{'type': 'text', 'text': user_input}] + [
            {'type': 'image_url', 'image_url': {'url': image}} for image in images]
    messages = attachments.capture_messages(
        [*history, {'role': 'user', 'content': content}], source='chat')
    _append(session, {'event': 'request', 'model': model, 'synthetic': True,
                      'messages': messages})
    _append(session, {'event': 'response', 'text': reply, 'tool_calls': [],
                      'synthetic': True, 'web_steps': steps,
                      'web_stop_reason': stop_reason})


# ─── 读取与投影 ──────────────────────────────────────

def _read_events(session_id: str) -> list:
    path = _SESSIONS_DIR / f'{session_id}.jsonl'
    if not path.is_file():
        return []
    events = []
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return events


def read_events(session_id: str) -> list:
    """公开只读入口：轨迹等投影按行号/事件流读取原始日志。"""
    return _read_events(session_id)


def _derive(session_id: str) -> tuple[list, dict | None]:
    """从会话日志投影模型历史（权威源）+ 收尾 response 事件。

    取最后一条 request 的完整 messages，再补上其后的最终 assistant 回复
    （文本或收尾 tool_calls）。返回 (messages, pending_response)。
    """
    messages: list = []
    pending = None
    for ev in _read_events(session_id):
        e = ev.get('event')
        if e == 'request':
            messages = ev.get('messages', [])
            pending = None
        elif e == 'response':
            pending = ev

    if not pending:
        return messages, None

    text = pending.get('text') or ''
    tool_calls = pending.get('tool_calls') or []
    if tool_calls:
        calls = [{
            'id': tc.get('id') or f'call_{i}',
            'type': 'function',
            'function': {
                'name': tc.get('tool'),
                'arguments': json.dumps(tc.get('args') or {}, ensure_ascii=False),
            },
        } for i, tc in enumerate(tool_calls)]
        return messages + [{'role': 'assistant', 'content': text or None,
                            'tool_calls': calls}], pending
    if text:
        return messages + [{'role': 'assistant', 'content': text}], pending
    return messages, pending


def derive_messages(session_id: str) -> list:
    """可直接续聊的 OpenAI 格式历史（模型上下文，不含 reasoning 展示字段）。"""
    return attachments.hydrate_messages(_derive(session_id)[0])


def _split_content(content) -> tuple[str, list, list]:
    """OpenAI content 兼容拆解：文本、图片 URL 与附件元数据。"""
    if isinstance(content, list):
        text = ' '.join(str(p.get('text', ''))
                        for p in content
                        if isinstance(p, dict) and p.get('type') == 'text').strip()
        meta = attachments.collect_attachments(content)
        return text, [item['url'] for item in meta], meta
    return (content or ''), [], []


def _project(messages: list) -> list:
    """把 OpenAI 格式 messages 投影成前端可渲染的气泡（user/assistant + 工具卡）。"""
    ui: list = []
    pending_tools: dict = {}
    for m in messages:
        role = m.get('role')
        if role == 'user':
            text, images, meta = _split_content(m.get('content'))
            entry = {'role': 'user', 'text': text}
            if images:
                entry['images'] = images
            if meta:
                entry['attachments'] = meta
            ui.append(entry)
        elif role == 'assistant':
            entry = {'role': 'assistant', 'text': m.get('content') or '', 'tools': []}
            for tc in m.get('tool_calls') or []:
                fn = tc.get('function') or {}
                try:
                    args = json.loads(fn.get('arguments') or '{}')
                except json.JSONDecodeError:
                    args = {}
                card = {'name': fn.get('name'), 'args': args, 'result': '执行中…'}
                entry['tools'].append(card)
                if tc.get('id'):
                    pending_tools[tc['id']] = card
            ui.append(entry)
        elif role == 'tool':
            card = pending_tools.get(m.get('tool_call_id'))
            if card is not None:
                card['result'] = m.get('content') or ''
    return ui


def session_messages(session_id: str) -> list:
    """会话的 UI 气泡列表（切换历史会话时加载，含各轮思考链）。"""
    messages, pending = _derive(session_id)
    ui = _project(messages)
    # 各轮 response 的 reasoning 按回合顺序挂到 assistant 气泡
    events = _read_events(session_id)
    traces = {}
    turn = 0
    for ev in events:
        if ev.get('event') == 'request':
            turn = sum(message.get('role') == 'user' for message in ev['messages'])
        elif ev.get('web_steps'):
            traces[turn] = ev['web_steps']
    turn = 0
    for entry in ui:
        if entry['role'] == 'user':
            turn += 1
        elif turn in traces:
            entry['tools'].extend(traces.pop(turn))
    reasonings = [ev for ev in events
                  if ev.get('event') == 'response' and ev.get('reasoning')]
    if reasonings:
        for i, entry in enumerate(m for m in ui if m.get('role') == 'assistant'):
            if i < len(reasonings):
                entry['reasoning'] = reasonings[i].get('reasoning')
                entry['reasoning_ms'] = reasonings[i].get('reasoning_ms')
    # 收尾 response（pending）的 reasoning 挂到最后一条 assistant 气泡
    if (pending and pending.get('reasoning')
            and (pending.get('text') or pending.get('tool_calls'))
            and ui and ui[-1].get('role') == 'assistant'):
        ui[-1]['reasoning'] = pending.get('reasoning')
        ui[-1]['reasoning_ms'] = pending.get('reasoning_ms')
    return ui


def _title_of(events: list) -> str:
    for ev in events:
        if ev.get('event') not in ('request', 'trace/request'):
            continue
        messages = ev.get('messages')
        if not isinstance(messages, list):
            messages = ev.get('appended') if isinstance(ev.get('appended'), list) else []
        for m in messages:
            if m.get('role') == 'user' and m.get('content'):
                text, _, _ = _split_content(m['content'])
                text = text.strip().replace('\n', ' ')
                if text:
                    return text[:24] + ('…' if len(text) > 24 else '')
    return '新会话'


def list_sessions() -> list:
    """全部会话摘要，按最近更新倒序。"""
    if not _SESSIONS_DIR.is_dir():
        return []
    result = []
    for path in _SESSIONS_DIR.glob('*.jsonl'):
        events = _read_events(path.stem)
        if not events:
            continue
        result.append({
            'id': path.stem,
            'title': _title_of(events),
            'updated_at': events[-1].get('ts', 0),
            'count': sum(1 for e in events
                         if e.get('event') in ('response', 'trace/response')),
        })
    result.sort(key=lambda s: s['updated_at'], reverse=True)
    return result


def delete_session(session_id: str) -> bool:
    path = _SESSIONS_DIR / f'{session_id}.jsonl'
    if path.is_file():
        path.unlink()
        return True
    return False


def apply(ctx, config):
    ctx.events.on('llm/stream', _record_stream)
    ctx.events.on('tools/post-execute', _record_tool)
