"""提供方下的模型清单维护：发现合并、手工添加、启停与健康状态回写。"""

from datetime import datetime, timezone

from .model_meta import MODALITIES, clean_models
from .provider_state import load_state, save_state
from .providers import find_model, find_provider, provider_view


def merge_models(provider: dict, models: list) -> None:
    existing = {m['id']: m for m in provider['models']}
    fetched = clean_models(models, source='remote')
    merged: list[dict] = []
    for model in fetched:
        previous = existing.get(model['id'])
        if previous:
            model['enabled'] = previous.get('enabled', True)
            if previous.get('source') == 'manual':
                model['source'] = 'manual'
        merged.append(model)
    for model in provider['models']:
        if model.get('source') == 'manual' and all(m['id'] != model['id'] for m in merged):
            merged.append(dict(model))
    provider['models'] = merged[:200]


def sync_provider_models(provider_id: str, models: list, latency_ms: int | None = None) -> dict:
    state = load_state()
    provider = find_provider(state, provider_id)
    if not provider:
        raise KeyError(provider_id)
    merge_models(provider, models)
    provider['health'] = {
        'status': 'ok',
        'message': '模型清单已更新',
        'checked_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'latency_ms': latency_ms,
    }
    save_state(state)
    return provider_view(provider)


def add_provider_model(provider_id: str, model_id: str, *, label: str | None = None,
                       modalities: list | None = None) -> dict:
    state = load_state()
    provider = find_provider(state, provider_id)
    if not provider:
        raise KeyError(provider_id)
    model_id = str(model_id or '').strip()[:160]
    if not model_id:
        raise ValueError('模型 ID 不能为空')
    if find_model(provider, model_id):
        raise ValueError('该模型 ID 已存在')
    clean = clean_models([{
        'id': model_id,
        'label': label or model_id,
        'modalities': modalities or [],
        'enabled': True,
        'source': 'manual',
    }], source='manual')[0]
    provider['models'].append(clean)
    save_state(state)
    return provider_view(provider)


def update_provider_model(provider_id: str, model_id: str, *, enabled: bool | None = None,
                          label: str | None = None, modalities: list | None = None) -> dict:
    state = load_state()
    provider = find_provider(state, provider_id)
    model = find_model(provider, model_id) if provider else None
    if not provider or not model:
        raise KeyError(model_id)
    if enabled is not None:
        model['enabled'] = bool(enabled)
    if label is not None and label.strip():
        model['label'] = label.strip()[:160]
    if modalities:
        model['modalities'] = [m for m in modalities if m in MODALITIES][:4] or model['modalities']
    save_state(state)
    return provider_view(provider)


def remove_provider_model(provider_id: str, model_id: str) -> dict:
    state = load_state()
    provider = find_provider(state, provider_id)
    if not provider or not find_model(provider, model_id):
        raise KeyError(model_id)
    provider['models'] = [m for m in provider['models'] if m['id'] != model_id]
    unbound = []
    for key, binding in list(state['bindings'].items()):
        if binding.get('provider_id') == provider_id and binding.get('model_id') == model_id:
            state['bindings'].pop(key, None)
            unbound.append(key)
    save_state(state)
    return {'provider': provider_view(provider), 'unbound': unbound}


def set_provider_health(provider_id: str, status: str, message: str = '',
                        latency_ms: int | None = None) -> None:
    state = load_state()
    provider = find_provider(state, provider_id)
    if not provider:
        return
    provider['health'] = {
        'status': status,
        'message': str(message)[:300],
        'checked_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'latency_ms': latency_ms,
    }
    save_state(state)


def mark_provider_failure(provider_id: str, status_code: int) -> None:
    """被动健康：只在鉴权/端点错误时回写，避免每次请求都落盘。"""
    if status_code in (401, 403):
        status = 'auth'
    elif status_code == 404:
        status = 'endpoint'
    elif status_code == 429:
        status = 'rate_limited'
    else:
        return
    state = load_state()
    provider = find_provider(state, provider_id)
    if not provider or provider['health'].get('status') == status:
        return
    provider['health'] = {
        'status': status,
        'message': f'HTTP {status_code}',
        'checked_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'latency_ms': None,
    }
    save_state(state)


def mark_provider_ok(provider_id: str) -> None:
    """请求成功后恢复健康：只在状态不是 ok 时落盘，避免每次请求写文件。"""
    state = load_state()
    provider = find_provider(state, provider_id)
    if not provider or provider['health'].get('status') == 'ok':
        return
    provider['health'] = {
        'status': 'ok',
        'message': '',
        'checked_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'latency_ms': provider['health'].get('latency_ms'),
    }
    save_state(state)
