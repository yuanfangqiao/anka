"""轨迹原文读取：trace/request 增量还原与按事件序号取原始日志。"""

from app import trajectory_format as fmt
from app.plugins import session_log


def request_messages(event: dict, previous: list) -> list:
    """还原 trace/request：完整 messages 或「base + appended」增量。"""
    messages = event.get('messages')
    if isinstance(messages, list):
        return messages
    appended = event.get('appended')
    if not isinstance(appended, list):
        return []
    base = event.get('base')
    if not isinstance(base, int) or base < 0 or base > len(previous):
        base = 0
    return previous[:base] + appended


def raw_event(session_id: str, index: int) -> dict | None:
    """按事件序号返回原始事件；trace/request 的增量会还原成完整请求。"""
    raw = session_log.read_events(session_id)
    if index < 1 or index > len(raw):
        return None
    trace_messages: list = []
    for at, event in enumerate(raw, 1):
        kind = event.get('event')
        if isinstance(kind, str) and kind == 'trace/request':
            messages = request_messages(event, trace_messages)
            trace_messages = fmt.strip_context(messages)
            if at == index:
                out = dict(event)
                out.pop('appended', None)
                out.pop('base', None)
                out['messages'] = messages
                return {'index': at, 'event': out}
        elif at == index:
            return {'index': at, 'event': event}
    return None
