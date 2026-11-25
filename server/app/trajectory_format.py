"""轨迹投影的文本/内容辅助（与 trajectory.py 同属只读投影层）。"""

import json

MAX_TEXT = 24000          # 单字段文本上限（预览 / 原始内容共用）
PREVIEW = 400             # 行内预览字符数


def clip(value, limit: int = MAX_TEXT) -> tuple[str, bool]:
    if value is None:
        return '', False
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    if len(text) <= limit:
        return text, False
    return text[:limit] + f'\n…（已截断，共 {len(text)} 字符）', True


def preview(value, limit: int = PREVIEW) -> str:
    text = ' '.join((value or '').split())
    return text[:limit] + ('…' if len(text) > limit else '')


def split_content(content) -> tuple[str, list[str]]:
    """OpenAI content 兼容拆解：纯文本 / vision 数组里的文本与图片。"""
    if isinstance(content, list):
        texts: list[str] = []
        images: list[str] = []
        for part in content:
            if not isinstance(part, dict):
                continue
            if part.get('type') == 'text':
                texts.append(str(part.get('text', '')))
            elif part.get('type') == 'image_url':
                url = (part.get('image_url') or {}).get('url')
                if url:
                    images.append(str(url))
        return '\n'.join(t for t in texts if t).strip(), images
    return str(content or ''), []


def brief_url(url: str) -> str:
    if len(url) <= 200:
        return url
    head = url.split(',', 1)[0][:80]
    return f'{head}…（{len(url)} 字符的数据已省略）'


def safe_message(message: dict) -> dict:
    """消息的原始副本：图片 data URL 以占位符代替，避免响应体爆炸。"""
    copy = dict(message)
    content = copy.get('content')
    if isinstance(content, list):
        copy['content'] = [
            {**part,
             'image_url': {'url': brief_url(str((part.get('image_url') or {}).get('url', '')))}}
            if isinstance(part, dict) and part.get('type') == 'image_url' else part
            for part in content
        ]
    return copy


def is_context_message(message: dict) -> bool:
    """识别 AgentLoop 注入的临时视觉上下文（不是用户新输入）。

    `agent_loop` 在每次 Web Use 观察后把图片作为 role=user 的临时消息追加到
    本轮请求；它只用于当次调用，不属于真实对话历史。若按 user 数量判断轮次，
    会把每一步观察误算成新一轮。
    """
    if message.get('role') != 'user':
        return False
    text, images = split_content(message.get('content'))
    if not images:
        return False
    return text == '落笔前的画布区域。' or (
        text.startswith('工具结果 ') and '观察图' in text)


def strip_context(messages: list) -> list[dict]:
    """去掉请求尾部的临时视觉上下文，返回真实历史。"""
    trimmed = list(messages)
    while trimmed and is_context_message(trimmed[-1]):
        trimmed.pop()
    return trimmed


def context_messages(messages: list) -> list[dict]:
    """请求尾部的临时视觉上下文消息（保持原顺序）。"""
    out: list[dict] = []
    for message in reversed(messages):
        if not is_context_message(message):
            break
        out.append(message)
    return list(reversed(out))


def real_user_messages(messages: list) -> list[dict]:
    """去掉尾部临时视觉上下文后的真实用户消息。"""
    return [m for m in strip_context(messages) if m.get('role') == 'user']


def is_error(result: str) -> bool:
    if isinstance(result, dict):
        return result.get('ok') is False
    text = str(result or '').lstrip()
    if text.startswith('{'):
        try:
            return json.loads(text).get('ok') is False
        except ValueError:
            pass
    return text[:5].lower() == 'error' or text.startswith('Traceback')


def ms(ts: float) -> int:
    return int(ts * 1000)
