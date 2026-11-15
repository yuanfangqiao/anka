"""模型服务语义层：能力绑定、模型解析与旧版单端点兼容。

- 绑定：能力 → provider_id + model_id，落 providers.json 的 bindings
- 解析：对话里的「p_xxx::model」（或裸模型 ID）→ 端点 + 凭据
- 兼容：get_base_url / get_api_key / get_models / get_default_model / set_provider
"""

from . import settings
from .model_meta import (CAPABILITIES, CAPABILITY_BY_KEY, MODALITIES, clean_models,
                         infer_name, mask_key)
from .provider_state import load_state, save_state
from .providers import (
    DEFAULT_PROVIDER_ID, HEALTH_IDLE, default_provider_id, find_model, find_provider,
    model_ref, provider_base, provider_key, set_provider_key, split_ref,
    visible_models,
)


def list_bindings() -> dict:
    state = load_state()
    out: dict = {}
    for cap in CAPABILITIES:
        binding = state['bindings'].get(cap['key'])
        if not binding:
            continue
        provider = find_provider(state, binding['provider_id'])
        model = find_model(provider, binding['model_id']) if provider else None
        out[cap['key']] = {
            'provider_id': binding['provider_id'],
            'model_id': binding['model_id'],
            'provider_name': provider['name'] if provider else '',
            'model_label': (model.get('label') if model else binding['model_id']),
            'ref': model_ref(binding['provider_id'], binding['model_id']),
            'available': bool(provider and provider['enabled'] and model and model.get('enabled', True)),
        }
    return out


def _legacy_model_provider_id(state: dict) -> str:
    # 裸模型 ID 来自旧版单端点或 p_default 的模型选项。
    if find_provider(state, DEFAULT_PROVIDER_ID):
        return DEFAULT_PROVIDER_ID
    return default_provider_id(state)


def get_base_url() -> str:
    """默认提供方的端点；env 仍优先（只作用于 p_default）。"""
    state = load_state()
    provider = find_provider(state, default_provider_id(state))
    return provider_base(provider) if provider else (settings.DEFAULT_BASE_URL or settings.LEGACY_TOKENHUB_BASE_URL)


def get_api_key() -> str | None:
    """默认提供方的 Key；每次请求重新解析，轮换即时生效。"""
    state = load_state()
    return provider_key(default_provider_id(state))


def masked_api_key() -> str | None:
    return mask_key(get_api_key())


def get_default_model() -> str:
    """对话默认模型（可能是 provider::model 形式）。"""
    state = load_state()
    binding = state['bindings'].get('chat')
    if binding:
        return model_ref(binding['provider_id'], binding['model_id'])
    preferred = str(settings.load_user_settings().get('default_model') or '').strip()
    provider = find_provider(state, _legacy_model_provider_id(state))
    if preferred and provider and provider['enabled']:
        visible = visible_models(provider)
        ids = {m['id'] for m in visible}
        same_endpoint = provider_base(provider) == settings.tokenhub_base()
        if preferred in ids or preferred not in settings._LEGACY_MODEL_IDS or same_endpoint:
            return model_ref(provider['id'], preferred)
    for candidate in state['providers']:
        if not candidate['enabled']:
            continue
        models = visible_models(candidate)
        if models:
            return model_ref(candidate['id'], models[0]['id'])
    return settings.DEFAULT_MODEL if (provider and provider_base(provider) == settings.tokenhub_base()) else ''


def get_models() -> list[dict]:
    """对话页 / 旧设置页的扁平清单：默认提供方在前，其他提供方按需追加。"""
    state = load_state()
    default_id = default_provider_id(state)
    ordered = sorted(state['providers'], key=lambda p: (p['id'] != default_id, not p['enabled']))
    out: list[dict] = []
    seen: set[str] = set()

    def push(provider: dict, model: dict) -> None:
        ref = model_ref(provider['id'], model['id'])
        if ref in seen:
            return
        seen.add(ref)
        out.append({
            'id': ref,
            'name': model.get('label') or model['id'],
            'provider_id': provider['id'],
            'provider_name': provider['name'],
            'modalities': model.get('modalities') or ['text'],
            'caps': model.get('caps') or [],
            'context': model.get('context'),
        })

    for provider in ordered:
        if not provider['enabled']:
            continue
        for model in visible_models(provider):
            push(provider, model)

    preferred = get_default_model()
    if preferred and all(item['id'] != preferred for item in out):
        parsed = split_ref(preferred)
        provider_id = parsed[0] if parsed else _legacy_model_provider_id(state)
        provider = find_provider(state, provider_id)
        out.insert(0, {
            'id': preferred,
            'name': preferred,
            'provider_id': provider['id'] if provider else DEFAULT_PROVIDER_ID,
            'provider_name': provider['name'] if provider else '',
            'modalities': ['text'],
            'caps': [],
            'context': None,
        })
    return out


def clear_default_model() -> None:
    prefs = settings.load_user_settings()
    if prefs.pop('default_model', None) is not None:
        settings.save_user_settings(prefs)


def ensure_default_provider(state: dict) -> dict:
    provider = find_provider(state, DEFAULT_PROVIDER_ID)
    if provider:
        return provider
    base = settings.env_base() or settings.tokenhub_base()
    provider = {
        'id': DEFAULT_PROVIDER_ID,
        'name': infer_name(base),
        'base_url': base,
        'enabled': True,
        'preset': '',
        'protocol': 'openai',
        'models': [],
        'health': dict(HEALTH_IDLE),
        'created_at': 0.0,
    }
    state['providers'].insert(0, provider)
    return provider


def set_provider(*, api_key: str | None = None, base_url: str | None = None,
                 models: list | None = None) -> None:
    """旧版写入口：只作用于默认提供方；换端点仍会清空清单与对话默认。"""
    state = load_state()
    provider = ensure_default_provider(state)
    if api_key is not None:
        set_provider_key(provider['id'], api_key)
    if base_url is not None:
        target = settings.normalize_base_url(base_url)
        before = provider_base(provider)
        after = (settings.env_base() or target)
        if before != after:
            clear_default_model()
            if (state['bindings'].get('chat') or {}).get('provider_id') == provider['id']:
                state['bindings'].pop('chat', None)
            provider['models'] = []
            provider['health'] = dict(HEALTH_IDLE)
        provider['base_url'] = target
    if models is not None:
        provider['models'] = clean_models(models, source='remote')
    save_state(state)


def set_api_key(value: str) -> None:
    """兼容旧调用：只更新默认提供方的 Key。"""
    set_provider(api_key=value)


def set_binding(capability: str, provider_id: str, model_id: str) -> dict:
    cap = CAPABILITY_BY_KEY.get(capability)
    if not cap:
        raise ValueError('未知能力')
    state = load_state()
    provider = find_provider(state, provider_id)
    if not provider:
        raise ValueError('提供方不存在')
    if not provider['enabled']:
        raise ValueError('提供方已停用')
    model = find_model(provider, model_id)
    if not model:
        raise ValueError('模型不存在')
    if not model.get('enabled', True):
        raise ValueError('模型已停用')
    if cap['modality'] not in (model.get('modalities') or []):
        raise ValueError(f'模型模态不匹配（需要 {MODALITIES[cap["modality"]]}）')
    state['bindings'][capability] = {'provider_id': provider_id, 'model_id': model_id}
    save_state(state)
    return list_bindings()


def clear_binding(capability: str) -> dict:
    state = load_state()
    state['bindings'].pop(capability, None)
    save_state(state)
    return list_bindings()


def resolve_model_ref(ref: str) -> dict:
    """把对话里的模型引用解析成端点 + 凭据。

    引用形态：p_xxx::model-id（指定提供方）或旧版裸 model-id。
    """
    ref = str(ref or '').strip()
    if not ref:
        raise ValueError('未选择模型')
    state = load_state()
    parsed = split_ref(ref)
    provider_id, model_id = parsed or (_legacy_model_provider_id(state), ref)
    provider = find_provider(state, provider_id)
    if not provider:
        raise ValueError('模型提供方不存在' if parsed else '未配置模型提供方')
    if not provider['enabled']:
        raise ValueError('模型提供方已停用')
    model = find_model(provider, model_id)
    if parsed and not model:
        raise ValueError('模型不存在')
    if model and not model.get('enabled', True):
        raise ValueError('模型已停用')
    return {
        'ref': model_ref(provider_id, model_id),
        'provider_id': provider_id,
        'provider_name': provider['name'],
        'model_id': model_id,
        'base_url': provider_base(provider),
        'api_key': provider_key(provider_id),
        'protocol': provider['protocol'],
    }


def set_chat_model(ref: str) -> None:
    """旧版 default_model 写入 → chat 绑定（手工模型 ID 仍允许）。"""
    ref = str(ref or '').strip()
    state = load_state()
    if not ref:
        state['bindings'].pop('chat', None)
        save_state(state)
        return
    parsed = split_ref(ref)
    if parsed:
        provider_id, model_id = parsed
        if not find_provider(state, provider_id):
            raise ValueError('模型提供方不存在')
    else:
        provider_id, model_id = _legacy_model_provider_id(state), ref
    state['bindings']['chat'] = {'provider_id': provider_id, 'model_id': model_id}
    save_state(state)
