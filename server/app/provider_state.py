"""提供方状态文件（providers.json）的读取、规整与迁移。

providers.json 不存在时按旧版单端点配置惰性迁移，不落盘；首次写操作才固化。
"""

import json

from . import settings
from .model_meta import CAPABILITIES, DEFAULT_PROVIDER_ID, clean_models, infer_name


HEALTH_IDLE = {'status': 'unverified', 'message': '', 'checked_at': None, 'latency_ms': None}


def clean_health(value) -> dict:
    health = dict(HEALTH_IDLE)
    if isinstance(value, dict):
        if value.get('status') in ('ok', 'unverified', 'auth', 'endpoint', 'rate_limited', 'error', 'disabled'):
            health['status'] = value['status']
        health['message'] = str(value.get('message') or '')[:300]
        health['checked_at'] = value.get('checked_at') or None
        latency = value.get('latency_ms')
        try:
            health['latency_ms'] = int(latency) if latency is not None else None
        except (TypeError, ValueError):
            health['latency_ms'] = None
    return health


def normalize_state(raw: dict) -> dict:
    providers: list[dict] = []
    for item in raw.get('providers') if isinstance(raw.get('providers'), list) else []:
        if not isinstance(item, dict):
            continue
        pid = str(item.get('id') or '').strip()[:64]
        if not pid or any(p['id'] == pid for p in providers):
            continue
        base = settings.norm_base(item.get('base_url') or '')
        providers.append({
            'id': pid,
            'name': str(item.get('name') or infer_name(base))[:60],
            'base_url': base,
            'enabled': bool(item.get('enabled', True)),
            'preset': str(item.get('preset') or '')[:40],
            'protocol': 'openai',
            'models': clean_models(item.get('models')),
            'health': clean_health(item.get('health')),
            'created_at': float(item.get('created_at') or 0),
        })
    bindings: dict = {}
    raw_bindings = raw.get('bindings') if isinstance(raw.get('bindings'), dict) else {}
    for cap in CAPABILITIES:
        item = raw_bindings.get(cap['key'])
        if not isinstance(item, dict):
            continue
        pid = str(item.get('provider_id') or '').strip()
        mid = str(item.get('model_id') or '').strip()[:160]
        if pid and mid:
            bindings[cap['key']] = {'provider_id': pid, 'model_id': mid}
    return {'version': 2, 'providers': providers, 'bindings': bindings}


def migrate_state() -> dict:
    """旧版单端点配置 → 一个 p_default 提供方 + chat 绑定。"""
    data = settings.read_credentials()
    base = settings.env_base() or settings.norm_base(data.get('base_url')) or settings.tokenhub_base()
    cached = clean_models(data.get('models'))
    stored_base = settings.norm_base(data.get('models_base_url') or '')
    if cached and stored_base == base:
        models = cached
    elif base == settings.tokenhub_base():
        models = clean_models([dict(m) for m in settings.TOKENHUB_MODELS])
    else:
        models = []
    preferred = str(settings.load_user_settings().get('default_model') or '').strip()
    if preferred and all(m['id'] != preferred for m in models):
        models.insert(0, clean_models([{'id': preferred, 'name': preferred}])[0])
    provider = {
        'id': DEFAULT_PROVIDER_ID,
        'name': infer_name(base),
        'base_url': base,
        'enabled': True,
        'preset': '',
        'protocol': 'openai',
        'models': models,
        'health': dict(HEALTH_IDLE),
        'created_at': 0.0,
    }
    bindings = {'chat': {'provider_id': DEFAULT_PROVIDER_ID, 'model_id': preferred}} if preferred else {}
    return {'version': 2, 'providers': [provider], 'bindings': bindings}


def load_state() -> dict:
    try:
        raw = json.loads(settings.PROVIDERS_FILE.read_text(encoding='utf-8'))
    except Exception:
        raw = None
    if not isinstance(raw, dict) or not isinstance(raw.get('providers'), list):
        raw = migrate_state()
    return normalize_state(raw)


def save_state(state: dict) -> None:
    settings.PROVIDERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    settings.PROVIDERS_FILE.write_text(
        json.dumps(normalize_state(state), ensure_ascii=False, indent=2), encoding='utf-8')
