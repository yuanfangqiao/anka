"""GET/POST /api/settings —— OpenAI 兼容模型服务配置（M13）。

凭据 seam：
- GET 只返回脱敏视图（前 6 后 4 位），绝不回传完整 Key
- POST 只写不回读（api_key / base_url / models 落 credentials.json，
  default_model / home_app 落 settings.json）
- adapter 每次请求解析配置，轮换后下一请求即时生效
"""

import asyncio
import logging

from fastapi import APIRouter, HTTPException

from .. import settings
from ..plugins.llm_openai import ERROR_PREFIX, OpenAIAdapter, fetch_models
from ..schemas import ModelInfo, SettingsPayload, SettingsView
from ..shell_events import broadcast_shell_event

log = logging.getLogger('agentos.api.settings')
router = APIRouter(tags=['settings'])


def _view() -> SettingsView:
    has_key = settings.get_api_key() is not None
    home_app = settings.load_user_settings().get('home_app') or None
    return SettingsView(
        models=[ModelInfo(**m) for m in settings.get_models()],
        default_model=settings.get_default_model(),
        base_url=settings.get_base_url(),
        protocol='openai',
        has_key=has_key,
        api_key_masked=settings.masked_api_key() if has_key else None,
        home_app=home_app,
    )


@router.get('/settings', response_model=SettingsView)
async def get_settings() -> SettingsView:
    return _view()


@router.post('/settings', response_model=SettingsView)
async def post_settings(payload: SettingsPayload) -> SettingsView:
    models = ([m.model_dump() for m in payload.models]
              if payload.models is not None else None)
    try:
        settings.set_provider(api_key=payload.api_key, base_url=payload.base_url,
                              models=models)
    except ValueError as exc:
        raise HTTPException(400, detail={
            'error': 'invalid_base_url', 'message': str(exc)}) from exc

    # default_model 与 home_app 合并为一次 read-modify-write
    # （save_user_settings 覆盖整文件，分次写会互相踩掉）
    if payload.default_model is not None or payload.home_app is not None:
        data = settings.load_user_settings()
        if payload.default_model is not None:
            model = payload.default_model.strip()
            if model:
                data['default_model'] = model
            else:
                data.pop('default_model', None)
        if payload.home_app is not None:
            # '' → 清除偏好；后端不校验 app id（settings 由前端静态注册）
            data['home_app'] = payload.home_app
        settings.save_user_settings(data)

    if payload.default_model is not None:
        try:
            settings.set_chat_model(payload.default_model)
        except ValueError as exc:
            raise HTTPException(400, detail={
                'error': 'invalid_model', 'message': str(exc)}) from exc

    view = _view()
    # M17.10：配置变更广播（模型清单/默认模型），其他终端局部刷新
    await broadcast_shell_event({'type': 'settings-changed'})
    return view


@router.post('/settings/models', response_model=SettingsView)
async def fetch_model_list(payload: SettingsPayload) -> SettingsView:
    """拉取 {base_url}/models 并缓存，供默认模型下拉使用。"""
    base_url = payload.base_url or settings.get_base_url()
    api_key = payload.api_key or settings.get_api_key()
    try:
        models = await asyncio.to_thread(fetch_models, base_url, api_key)
    except ValueError as exc:
        raise HTTPException(400, detail={
            'error': 'invalid_base_url', 'message': str(exc)}) from exc
    except Exception as exc:
        log.warning('fetch models failed: %s', exc)
        raise HTTPException(502, detail={
            'error': 'models_unavailable', 'message': str(exc)}) from exc

    try:
        settings.set_provider(base_url=base_url,
                              api_key=payload.api_key or None, models=models)
    except ValueError as exc:
        raise HTTPException(400, detail={
            'error': 'invalid_base_url', 'message': str(exc)}) from exc

    if payload.default_model is not None:
        data = settings.load_user_settings()
        model = payload.default_model.strip()
        if model:
            data['default_model'] = model
        else:
            data.pop('default_model', None)
        settings.save_user_settings(data)
        try:
            settings.set_chat_model(payload.default_model)
        except ValueError:
            pass

    view = _view()
    await broadcast_shell_event({'type': 'settings-changed'})
    return view


@router.post('/settings/test')
async def test_connection(payload: SettingsPayload) -> dict:
    """连通性测试：发一条最小请求，返回首个文本或可读错误。

    可携带未保存的 base_url / api_key / default_model，便于先测再存。
    """
    base_url = payload.base_url or settings.get_base_url()
    api_key = payload.api_key if payload.api_key is not None else settings.get_api_key()
    model = (payload.default_model or settings.get_default_model()).strip()
    if not model:
        return {'ok': False, 'error': '未选择模型，请先填写或获取模型'}
    try:
        model = settings.resolve_model_ref(model)['model_id']
    except ValueError:
        pass

    try:
        adapter = OpenAIAdapter(base_url=base_url, api_key=api_key)
        chunks = await asyncio.to_thread(
            list, adapter.stream([{'role': 'user', 'content': 'ping'}], model=model))
    except Exception as e:
        log.exception('connectivity test failed')
        return {'ok': False, 'error': str(e)}

    text = ''.join(c.get('content', '') for c in chunks
                   if c.get('type') == 'text')
    if text.startswith(ERROR_PREFIX):
        return {'ok': False, 'error': text}
    if not chunks:
        return {'ok': False, 'error': '模型服务没有返回内容'}
    return {'ok': True, 'model': model, 'sample': text[:80]}
