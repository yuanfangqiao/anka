"""模型服务 v2 —— 多提供方、模型清单与能力绑定。

约定：
- 凭证只在 credentials.json，接口只回 masked
- 变更后广播 settings-changed，其他终端局部刷新
- 网络探测（probe / test / sync）全部丢线程池，避免阻塞事件循环
"""

import asyncio
import logging
import time as _time

import httpx
from fastapi import APIRouter, HTTPException, Query, Request

from .. import deps, settings
from ..plugins.llm_openai import ERROR_PREFIX, OpenAIAdapter, fetch_models
from ..plugins.speech_input import AUDIO_EXTENSIONS, MAX_AUDIO
from ..schemas import (BindingPayload, ManualModelPayload, ModelServiceView,
                       ModelUpdatePayload, ProbePayload, ProbeResult,
                       ProviderCreate, ProviderModel, ProviderTestPayload,
                       ProviderUpdate, ProviderView)
from ..shell_events import broadcast_shell_event

log = logging.getLogger('agentos.api.model_service')
router = APIRouter(tags=['model-service'])


def _bad(message: str, code: str = 'invalid') -> HTTPException:
    return HTTPException(400, detail={'error': code, 'message': message})


def _snapshot() -> ModelServiceView:
    return ModelServiceView(
        providers=[ProviderView(**item) for item in settings.list_providers()],
        bindings=settings.list_bindings(),
        capabilities=settings.CAPABILITIES,
    )


async def _notify() -> None:
    await broadcast_shell_event({'type': 'settings-changed'})


def _first_chat_model(models: list[dict]) -> str | None:
    for model in models:
        if 'text' in (model.get('modalities') or []) and model.get('enabled', True):
            return model['id']
    for model in models:
        if model.get('enabled', True):
            return model['id']
    return None


def _ping(base_url: str, api_key: str, model: str) -> tuple[bool, str, int, str | None]:
    started = _time.perf_counter()
    try:
        # 显式传 key（可能是空串）：避免 adapter 回退到已保存的默认 Key，
        # 否则「保存前探测」会把默认提供方的 Key 发到用户刚填的任意端点。
        adapter = OpenAIAdapter(base_url=base_url, api_key=api_key or '')
        chunks = list(adapter.stream([{'role': 'user', 'content': 'ping'}], model=model))
    except Exception as exc:  # noqa: BLE001 - 上游异常原样回显给用户
        return False, str(exc), int((_time.perf_counter() - started) * 1000), None
    latency = int((_time.perf_counter() - started) * 1000)
    text = ''.join(chunk.get('content', '') for chunk in chunks if chunk.get('type') == 'text')
    if text.startswith(ERROR_PREFIX):
        return False, text.removeprefix(ERROR_PREFIX).strip(), latency, None
    if not chunks:
        return False, '模型服务没有返回内容', latency, None
    return True, '连接成功', latency, text[:80]


@router.get('/model-service', response_model=ModelServiceView)
async def get_model_service() -> ModelServiceView:
    return _snapshot()


@router.post('/model-service/transcribe')
async def transcribe(request: Request) -> dict:
    if request.headers.get('sec-fetch-site') == 'cross-site':
        raise HTTPException(403, '语音识别只允许同源请求')
    service = deps.manager.ctx.get('speech-input')
    if service is None:
        raise HTTPException(503, '语音识别服务未启用')
    try:
        target = await asyncio.to_thread(service.target)
    except ValueError as exc:
        raise _bad(str(exc), 'asr_unavailable') from exc
    mime = request.headers.get('content-type', '').partition(';')[0].strip().lower()
    if mime not in AUDIO_EXTENSIONS:
        raise HTTPException(415, '此录音格式不受支持')
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_AUDIO:
            raise HTTPException(413, '录音超过 8 MB')
        data.extend(chunk)
    if not data:
        raise _bad('没有录到声音，请重试')
    try:
        return {'text': await service.transcribe(bytes(data), mime, target)}
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, f'语音识别服务返回 HTTP {exc.response.status_code}') from None
    except (httpx.HTTPError, RuntimeError):
        raise HTTPException(502, '无法取得语音识别结果，请检查模型服务') from None


@router.post('/model-service/probe', response_model=ProbeResult)
async def probe_provider(payload: ProbePayload) -> ProbeResult:
    """保存前探测：拉模型清单 + 发一条最小对话。失败信息原样返回，不写配置。"""
    try:
        base = settings.normalize_base_url(payload.base_url)
    except ValueError as exc:
        raise _bad(str(exc), 'invalid_base_url') from exc
    key = (payload.api_key or '').strip()
    try:
        models = await asyncio.to_thread(fetch_models, base, key)
    except Exception as exc:  # noqa: BLE001
        return ProbeResult(ok=False, message=str(exc), models=[])
    preview = [ProviderModel(**model) for model in models]
    model_id = payload.model or _first_chat_model(models)
    if not model_id:
        return ProbeResult(ok=True, message=f'已获取 {len(models)} 个模型（未测试对话）',
                           models=preview)
    ok, message, latency, sample = await asyncio.to_thread(_ping, base, key, model_id)
    if ok:
        message = f'连接成功 · {len(models)} 个模型 · {latency} ms'
    return ProbeResult(ok=ok, message=message, latency_ms=latency, models=preview, sample=sample)


@router.post('/model-service/providers', response_model=ProviderView)
async def create_provider(payload: ProviderCreate) -> ProviderView:
    models = ([model.model_dump() for model in payload.models]
              if payload.models is not None else None)
    try:
        provider = settings.create_provider(
            name=payload.name, base_url=payload.base_url, api_key=payload.api_key,
            preset=payload.preset or '', models=models)
    except ValueError as exc:
        raise _bad(str(exc), 'invalid_provider') from exc
    await _notify()
    return ProviderView(**provider)


@router.patch('/model-service/providers/{provider_id}', response_model=ProviderView)
async def update_provider(provider_id: str, payload: ProviderUpdate) -> ProviderView:
    try:
        provider = settings.update_provider(
            provider_id, name=payload.name, base_url=payload.base_url,
            api_key=(payload.api_key or '').strip() or None, enabled=payload.enabled)
    except KeyError as exc:
        raise HTTPException(404, detail={'error': 'not_found', 'message': '提供方不存在'}) from exc
    except ValueError as exc:
        raise _bad(str(exc), 'invalid_provider') from exc
    await _notify()
    return ProviderView(**provider)


@router.delete('/model-service/providers/{provider_id}')
async def delete_provider(provider_id: str, force: bool = Query(False)) -> dict:
    try:
        result = settings.delete_provider(provider_id, force=force)
    except KeyError as exc:
        raise HTTPException(404, detail={'error': 'not_found', 'message': '提供方不存在'}) from exc
    except ValueError as exc:
        raise _bad(str(exc), 'provider_in_use') from exc
    await _notify()
    return result


@router.post('/model-service/providers/{provider_id}/test')
async def test_provider(provider_id: str, payload: ProviderTestPayload) -> dict:
    provider = settings.get_provider(provider_id)
    if not provider:
        raise HTTPException(404, detail={'error': 'not_found', 'message': '提供方不存在'})
    models = [m for m in provider['models'] if m.get('enabled', True)]
    model_id = payload.model or _first_chat_model(models)
    if not model_id:
        return {'ok': False, 'message': '还没有可用模型，请先获取或手动添加',
                'status': 'unverified'}
    ok, message, latency, sample = await asyncio.to_thread(
        _ping, provider['base_url'], settings.provider_api_key(provider_id) or '',
        # 带上提供方前缀：让日志/错误信息归因到被测提供方，而不是当前默认提供方
        f'{provider_id}::{model_id}')
    if ok:
        status = 'ok'
    elif '401' in message or '认证' in message:
        status = 'auth'
    elif '429' in message:
        status = 'rate_limited'
    elif '404' in message or '接口不存在' in message:
        status = 'endpoint'
    else:
        status = 'error'
    await asyncio.to_thread(settings.set_provider_health, provider_id, status, message, latency)
    await _notify()
    return {'ok': ok, 'message': message, 'latency_ms': latency,
            'model': model_id, 'sample': sample, 'status': status}


@router.post('/model-service/providers/{provider_id}/models/sync', response_model=ProviderView)
async def sync_models(provider_id: str) -> ProviderView:
    provider = settings.get_provider(provider_id)
    if not provider:
        raise HTTPException(404, detail={'error': 'not_found', 'message': '提供方不存在'})
    started = _time.perf_counter()
    try:
        models = await asyncio.to_thread(
            fetch_models, provider['base_url'], settings.provider_api_key(provider_id) or '')
    except Exception as exc:  # noqa: BLE001
        await asyncio.to_thread(settings.set_provider_health, provider_id, 'error', str(exc))
        raise HTTPException(502, detail={
            'error': 'models_unavailable', 'message': str(exc)}) from exc
    latency = int((_time.perf_counter() - started) * 1000)
    updated = settings.sync_provider_models(provider_id, models, latency)
    await _notify()
    return ProviderView(**updated)


@router.post('/model-service/providers/{provider_id}/models', response_model=ProviderView)
async def add_model(provider_id: str, payload: ManualModelPayload) -> ProviderView:
    try:
        provider = settings.add_provider_model(
            provider_id, payload.id, label=payload.label, modalities=payload.modalities)
    except KeyError as exc:
        raise HTTPException(404, detail={'error': 'not_found', 'message': '提供方不存在'}) from exc
    except ValueError as exc:
        raise _bad(str(exc), 'invalid_model') from exc
    await _notify()
    return ProviderView(**provider)


@router.patch('/model-service/providers/{provider_id}/models/{model_id:path}',
              response_model=ProviderView)
async def update_model(provider_id: str, model_id: str,
                       payload: ModelUpdatePayload) -> ProviderView:
    try:
        provider = settings.update_provider_model(
            provider_id, model_id, enabled=payload.enabled,
            label=payload.label, modalities=payload.modalities)
    except KeyError as exc:
        raise HTTPException(404, detail={'error': 'not_found', 'message': '模型不存在'}) from exc
    except ValueError as exc:
        raise _bad(str(exc), 'invalid_model') from exc
    await _notify()
    return ProviderView(**provider)


@router.delete('/model-service/providers/{provider_id}/models/{model_id:path}')
async def delete_model(provider_id: str, model_id: str) -> dict:
    try:
        result = settings.remove_provider_model(provider_id, model_id)
    except KeyError as exc:
        raise HTTPException(404, detail={'error': 'not_found', 'message': '模型不存在'}) from exc
    await _notify()
    return result


@router.put('/model-service/bindings/{capability}', response_model=ModelServiceView)
async def bind_capability(capability: str, payload: BindingPayload) -> ModelServiceView:
    try:
        settings.set_binding(capability, payload.provider_id, payload.model_id)
    except ValueError as exc:
        raise _bad(str(exc), 'invalid_binding') from exc
    await _notify()
    return _snapshot()


@router.delete('/model-service/bindings/{capability}', response_model=ModelServiceView)
async def unbind_capability(capability: str) -> ModelServiceView:
    settings.clear_binding(capability)
    await _notify()
    return _snapshot()
