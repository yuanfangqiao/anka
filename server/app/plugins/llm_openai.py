"""
插件：llm-openai（函数插件 / Provider）

接入任意 OpenAI Chat Completions 兼容服务（TokenHub / DeepSeek / OpenAI / 本地网关）：
- Base URL、API Key、模型清单都可在设置页修改，每次请求重新解析
- httpx 同步流式 POST，逐 chunk 解析 SSE yield，不物化整条流
- 通配注册（'*'）：自定义模型 ID 也走本 adapter，不再落到 Echo
"""

import json
import logging
import time

import httpx

from app import settings

log = logging.getLogger('agentos.llm_openai')

name = 'llm-openai'
inject = ['llm']

ERROR_PREFIX = '[llm-openai] '
CHAT_PATH = '/chat/completions'

# 429/5xx 在「尚未吐出任何内容」前重试是安全的（上游没有开始生成）
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
MAX_ATTEMPTS = 3
RETRY_BASE_DELAY = 1.5
RETRY_DELAY_CAP = 10.0

_HTTP_HINTS = {
    400: '请求被模型服务拒绝（400）',
    401: '认证失败（401），请检查 API Key',
    403: '访问被拒绝（403）',
    404: '接口不存在（404），请检查 Base URL',
    429: '触发限流（429），请稍后重试或切换模型',
}


def chat_endpoint(base_url: str) -> str:
    base = (base_url or settings.get_base_url()).rstrip('/')
    return base if base.endswith(CHAT_PATH) else f'{base}{CHAT_PATH}'


def models_endpoint(base_url: str) -> str:
    base = (base_url or settings.get_base_url()).rstrip('/')
    if base.endswith(CHAT_PATH):
        base = base[:-len(CHAT_PATH)]
    return f'{base}/models'


def _headers(api_key: str | None) -> dict:
    headers = {'Content-Type': 'application/json'}
    if api_key:
        headers['Authorization'] = f'Bearer {api_key}'
    return headers


def _read_stream_body(resp) -> str:
    """流式响应必须先 read() 才能取 text；错误处理本身不允许再抛异常。"""
    try:
        resp.read()
    except Exception:  # noqa: BLE001 - 读失败不能覆盖原始状态码
        return ''
    try:
        return resp.text
    except Exception:  # noqa: BLE001
        return ''


def _safe_health(fn, *args) -> None:
    """健康状态回写失败不能影响对话本身。"""
    try:
        fn(*args)
    except Exception:  # noqa: BLE001
        log.warning('llm-openai health update failed', exc_info=True)


def _retry_delay(resp, attempt: int) -> float:
    """优先遵守 Retry-After；否则指数退避（1.5s / 3s），并设上限。"""
    header = (resp.headers.get('retry-after') or '').strip()
    if header:
        try:
            return max(0.0, min(float(header), RETRY_DELAY_CAP))
        except ValueError:
            pass
    return min(RETRY_BASE_DELAY * (2 ** attempt), RETRY_DELAY_CAP)


def _hint_for(status_code: int, body: str) -> str:
    hint = _HTTP_HINTS.get(status_code, f'请求失败（HTTP {status_code}）')
    detail = (body or '').strip().replace('\n', ' ')[:200]
    return f'{ERROR_PREFIX}{hint}: {detail}' if detail else f'{ERROR_PREFIX}{hint}'


class OpenAIAdapter:
    """OpenAI 兼容流式 Provider。构造参数用于「保存前」的连通性测试。"""

    def __init__(self, base_url: str | None = None, api_key: str | None = None):
        self.base_url = base_url
        self.api_key = api_key

    def _build_payload(self, messages, model, kwargs):
        payload = {
            'model': model,
            'messages': messages,
            'stream': True,
        }
        if kwargs.get('tools'):
            payload['tools'] = kwargs['tools']
        if kwargs.get('temperature') is not None:
            payload['temperature'] = kwargs['temperature']
        return payload

    def stream(self, messages, model=None, **kwargs):
        ref = str(model or settings.get_default_model()).strip()
        if not ref:
            yield {'type': 'text',
                   'content': f'{ERROR_PREFIX}未配置模型，请在设置页填写模型 ID'}
            return

        # 模型引用可能带提供方前缀（p_xxx::model-id），路由到对应端点与凭据
        try:
            target = settings.resolve_model_ref(ref)
        except ValueError as exc:
            yield {'type': 'text', 'content': f'{ERROR_PREFIX}{exc}'}
            return

        base = self.base_url or target['base_url'] or settings.get_base_url()
        key = self.api_key if self.api_key is not None else target['api_key']
        payload = self._build_payload(messages, target['model_id'], kwargs)

        retried = 0
        for attempt in range(MAX_ATTEMPTS):
            try:
                with httpx.Client(timeout=httpx.Timeout(120.0, connect=10.0)) as client:
                    with client.stream('POST', chat_endpoint(base),
                                       json=payload, headers=_headers(key)) as resp:
                        if resp.status_code == 200:
                            if self.base_url is None:
                                _safe_health(settings.mark_provider_ok,
                                             target['provider_id'])
                            emitted = False
                            for chunk in self._parse_sse(resp):
                                emitted = True
                                yield chunk
                            if not emitted:
                                yield {'type': 'text',
                                       'content': f'{ERROR_PREFIX}模型服务没有返回内容（HTTP 200）'}
                            return

                        # 关键：流式响应未 read() 前不能用 resp.text，
                        # 否则 httpx 抛 ResponseNotRead，真正的 429/400 会被吞掉。
                        body = _read_stream_body(resp)
                        status = resp.status_code
                        request_id = (resp.headers.get('x-request-id')
                                      or resp.headers.get('request-id') or '-')
                        log.warning(
                            'llm-openai upstream %s model=%s provider=%s request_id=%s body=%s',
                            status, target['model_id'], target['provider_id'],
                            request_id, body[:300].replace('\n', ' '))

                        if status in RETRY_STATUSES and attempt < MAX_ATTEMPTS - 1:
                            delay = _retry_delay(resp, attempt)
                            log.info('llm-openai retry in %.1fs status=%s attempt=%s',
                                     delay, status, attempt + 1)
                            time.sleep(delay)
                            retried += 1
                            continue

                        # 被动健康：鉴权/端点错误回写，下次进设置页能直接看到
                        if self.base_url is None:
                            _safe_health(settings.mark_provider_failure,
                                         target['provider_id'], status)
                        hint = _hint_for(status, body)
                        if retried:
                            hint += f'（已自动重试 {retried} 次）'
                        yield {'type': 'text', 'content': hint}
                        return
            except (httpx.HTTPError, httpx.StreamError) as e:
                # 注意：httpx 0.28 起 StreamError 继承 RuntimeError 而非 HTTPError，
                # 只捕获 HTTPError 会让 ResponseNotRead / 断流逃逸成整轮失败。
                log.warning('llm-openai stream error model=%s: %r', target['model_id'], e)
                yield {'type': 'text', 'content': f'{ERROR_PREFIX}网络中断: {e}'}
                return
            except Exception as e:  # noqa: BLE001 - 未知异常也要变成可读回复
                log.exception('llm-openai unexpected error model=%s', target['model_id'])
                yield {'type': 'text',
                       'content': f'{ERROR_PREFIX}请求异常（{type(e).__name__}）：{e}'}
                return

    def _parse_sse(self, resp):
        """逐行解析 SSE，text/reasoning 即时 yield，tool_call 在收尾时聚合 yield。"""
        tool_acc = {}   # index -> {id, name, args}
        finish = None

        for raw in resp.iter_lines():
            line = raw.strip()
            if not line or not line.startswith('data:'):
                continue
            data = line[5:].strip()
            if data == '[DONE]':
                break
            try:
                chunk = json.loads(data)
            except json.JSONDecodeError:
                continue

            # 少数网关会用 200 + {"error": ...} 表达失败；不能当空响应吞掉
            if isinstance(chunk, dict) and chunk.get('error'):
                detail = chunk['error']
                if isinstance(detail, dict):
                    detail = detail.get('message') or json.dumps(detail, ensure_ascii=False)
                yield {'type': 'text',
                       'content': f'{ERROR_PREFIX}模型服务返回错误: {str(detail)[:200]}'}
                return

            for choice in chunk.get('choices', []):
                delta = choice.get('delta') or {}
                finish = choice.get('finish_reason') or finish

                content = delta.get('content')
                if content:
                    yield {'type': 'text', 'content': content}

                # 思考链（DeepSeek/OpenAI 兼容）：reasoning_content 优先，
                # 兼容部分 provider 的 reasoning 字段名
                reasoning = delta.get('reasoning_content') or delta.get('reasoning')
                if reasoning:
                    yield {'type': 'reasoning', 'content': reasoning}

                for tc in delta.get('tool_calls') or []:
                    idx = tc.get('index', 0)
                    acc = tool_acc.setdefault(
                        idx, {'id': None, 'name': None, 'args': ''})
                    if tc.get('id'):
                        acc['id'] = tc['id']
                    fn = tc.get('function') or {}
                    if fn.get('name'):
                        acc['name'] = fn['name']
                    if fn.get('arguments'):
                        acc['args'] += fn['arguments']

        # 工具调用在流结束时聚合发出（arguments 分片完整后）
        for acc in tool_acc.values():
            name = acc['name'] or 'unknown'
            try:
                args = json.loads(acc['args'] or '{}')
            except json.JSONDecodeError:
                args = {'_raw': acc['args']}
            yield {'type': 'tool_call', 'tool': name, 'args': args,
                   'id': acc['id']}


def fetch_models(base_url: str | None, api_key: str | None) -> list[dict]:
    """调用 OpenAI 兼容 GET /models，返回 [{id, name}]。失败抛出可读异常。"""
    base = settings.normalize_base_url(base_url or settings.get_base_url())
    key = api_key if api_key is not None else settings.get_api_key()
    try:
        with httpx.Client(timeout=httpx.Timeout(20.0, connect=8.0)) as client:
            resp = client.get(models_endpoint(base), headers=_headers(key))
    except httpx.HTTPError as e:
        raise RuntimeError(f'无法连接模型服务: {e}') from e
    if resp.status_code != 200:
        raise RuntimeError(_hint_for(resp.status_code, resp.text).removeprefix(ERROR_PREFIX))
    try:
        data = resp.json()
    except ValueError as e:
        raise RuntimeError('模型清单不是有效 JSON') from e

    items = data.get('data') if isinstance(data, dict) else data
    if items is None and isinstance(data, dict):
        items = data.get('models')
    models = settings.clean_models(items)
    if not models:
        raise RuntimeError('模型清单为空')
    return models


def apply(ctx, config):
    """函数插件入口：通配注册，任何模型 ID 都由本 adapter 处理。"""
    ctx.llm.register_adapter(['*'], OpenAIAdapter())
