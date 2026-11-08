"""模型服务资源层：提供方（providers）的查询与 CRUD。

存储形态见 provider_state.py；模型清单的增删改见 provider_models.py；
绑定与默认模型见 model_service.py。
"""

import time
from uuid import uuid4

from . import settings
from .model_meta import (DEFAULT_PROVIDER_ID, PROVIDER_SEP, clean_models,
                         infer_modalities, mask_key)
from .provider_state import HEALTH_IDLE, load_state, save_state





def find_provider(state: dict, provider_id: str) -> dict | None:
    for provider in state['providers']:
        if provider['id'] == provider_id:
            return provider
    return None


def find_model(provider: dict, model_id: str) -> dict | None:
    for model in provider['models']:
        if model['id'] == model_id:
            return model
    return None


def provider_base(provider: dict) -> str:
    if provider.get('id') == DEFAULT_PROVIDER_ID:
        env = settings.env_base()
        if env:
            return env
    return settings.norm_base(provider.get('base_url') or '')


def provider_key(provider_id: str) -> str | None:
    if provider_id == DEFAULT_PROVIDER_ID:
        env = settings.env_key()
        if env:
            return env
    data = settings.read_credentials()
    keys = data.get('providers') if isinstance(data.get('providers'), dict) else {}
    if keys.get(provider_id):
        return str(keys[provider_id])
    if provider_id == DEFAULT_PROVIDER_ID:
        return data.get('api_key') or data.get('tokenhub_api_key') or None
    return None


def set_provider_key(provider_id: str, key: str | None) -> None:
    data = settings.read_credentials()
    keys = data.get('providers') if isinstance(data.get('providers'), dict) else {}
    keys = dict(keys)
    if key:
        keys[provider_id] = key
    else:
        keys.pop(provider_id, None)
    data['providers'] = keys
    if provider_id == DEFAULT_PROVIDER_ID:
        # 兼容旧字段：旧客户端仍可能直接读 api_key
        data.pop('tokenhub_api_key', None)
        if key:
            data['api_key'] = key
        else:
            data.pop('api_key', None)
    settings.write_credentials(data)


def visible_models(provider: dict) -> list[dict]:
    models = [m for m in provider['models'] if m.get('enabled', True)]
    if not provider['models'] and provider_base(provider) == settings.tokenhub_base():
        models = clean_models([dict(m) for m in settings.TOKENHUB_MODELS])
    for model in models:
        model.setdefault('modalities', infer_modalities(model['id'], model.get('label', '')))
    return models


def default_provider_id(state: dict | None = None) -> str:
    state = state or load_state()
    binding = (state['bindings'].get('chat') or {}).get('provider_id')
    if binding and find_provider(state, binding):
        return binding
    for provider in state['providers']:
        if provider['enabled']:
            return provider['id']
    return state['providers'][0]['id'] if state['providers'] else DEFAULT_PROVIDER_ID


def model_ref(provider_id: str, model_id: str) -> str:
    return model_id if provider_id == DEFAULT_PROVIDER_ID else f'{provider_id}{PROVIDER_SEP}{model_id}'


def split_ref(ref: str) -> tuple[str, str] | None:
    if PROVIDER_SEP not in ref:
        return None
    provider_id, model_id = ref.split(PROVIDER_SEP, 1)
    provider_id, model_id = provider_id.strip(), model_id.strip()
    return (provider_id, model_id) if provider_id and model_id else None


def provider_view(provider: dict) -> dict:
    key = provider_key(provider['id'])
    base = provider_base(provider)
    managed = provider['id'] == DEFAULT_PROVIDER_ID and bool(settings.env_base() or settings.env_key())
    return {
        'id': provider['id'],
        'name': provider['name'],
        'base_url': base,
        'enabled': provider['enabled'],
        'preset': provider['preset'],
        'protocol': provider['protocol'],
        'models': [dict(m) for m in provider['models']],
        'health': dict(provider['health']),
        'has_key': bool(key),
        'api_key_masked': mask_key(key),
        'managed_by_env': managed,
        'created_at': provider['created_at'],
    }


def list_providers() -> list[dict]:
    return [provider_view(p) for p in load_state()['providers']]


def get_provider(provider_id: str) -> dict | None:
    state = load_state()
    provider = find_provider(state, provider_id)
    return provider_view(provider) if provider else None


def create_provider(*, name: str, base_url: str, api_key: str | None = None,
                    preset: str = '', models: list | None = None) -> dict:
    name = str(name or '').strip()[:60]
    if not name:
        raise ValueError('提供方名称不能为空')
    base = settings.normalize_base_url(base_url)
    state = load_state()
    provider_id = f'p_{uuid4().hex[:10]}'
    provider = {
        'id': provider_id,
        'name': name,
        'base_url': base,
        'enabled': True,
        'preset': str(preset or '')[:40],
        'protocol': 'openai',
        'models': clean_models(models or [], source='remote') if models else [],
        'health': dict(HEALTH_IDLE),
        'created_at': time.time(),
    }
    state['providers'].append(provider)
    if api_key:
        set_provider_key(provider_id, api_key.strip())
    save_state(state)
    return provider_view(provider)


def update_provider(provider_id: str, *, name: str | None = None,
                    base_url: str | None = None, api_key: str | None = None,
                    enabled: bool | None = None) -> dict:
    state = load_state()
    provider = find_provider(state, provider_id)
    if not provider:
        raise KeyError(provider_id)
    if name is not None:
        name = name.strip()[:60]
        if not name:
            raise ValueError('提供方名称不能为空')
        provider['name'] = name
    if base_url is not None:
        base = settings.normalize_base_url(base_url)
        if base != provider['base_url']:
            # 换端点不删清单，只标"待重新获取"，避免误删手工模型
            provider['base_url'] = base
            if provider['health']['status'] == 'ok':
                provider['health'] = dict(HEALTH_IDLE)
    if enabled is not None:
        provider['enabled'] = bool(enabled)
    if api_key:
        set_provider_key(provider_id, api_key.strip())
    save_state(state)
    return provider_view(provider)


def delete_provider(provider_id: str, force: bool = False) -> dict:
    state = load_state()
    provider = find_provider(state, provider_id)
    if not provider:
        raise KeyError(provider_id)
    used = [key for key, item in state['bindings'].items()
            if item.get('provider_id') == provider_id]
    if used and not force:
        raise ValueError('该提供方仍被能力绑定引用：' + '、'.join(used))
    for key in used:
        state['bindings'].pop(key, None)
    state['providers'] = [p for p in state['providers'] if p['id'] != provider_id]
    save_state(state)
    return {'removed': provider_id, 'unbound': used}


def provider_api_key(provider_id: str) -> str | None:
    """内部用：取某提供方的明文 Key（不上接口）。"""
    return provider_key(provider_id)
