"""模型服务的纯元数据：模态、能力、能力推断与清单规整。

无副作用、不读文件，便于 providers / provider_models / model_service 共用。
"""

from urllib.parse import urlsplit


DEFAULT_PROVIDER_ID = 'p_default'
PROVIDER_SEP = '::'

MODALITIES = {'text': '文本', 'speech': '语音', 'image': '图像', '3d': '3D'}

CAPABILITIES: list[dict] = [
    {'key': 'chat', 'title': '对话', 'modality': 'text', 'hint': '通用文本与工具调用'},
    {'key': 'embedding', 'title': '嵌入', 'modality': 'text', 'hint': '检索与向量化'},
    {'key': 'tts', 'title': '语音合成', 'modality': 'speech', 'hint': '文本转语音'},
    {'key': 'asr', 'title': '语音识别', 'modality': 'speech', 'hint': '语音转文本'},
    {'key': 'image_gen', 'title': '图像生成', 'modality': 'image', 'hint': '文生图'},
    {'key': 'vision', 'title': '图像理解', 'modality': 'image', 'hint': '图片输入'},
    {'key': '3d_gen', 'title': '3D 生成', 'modality': '3d', 'hint': '文生 3D'},
]

CAPABILITY_BY_KEY = {c['key']: c for c in CAPABILITIES}

_HOST_NAMES = {
    'api.deepseek.com': 'DeepSeek',
    'api.minimax.chat': 'MiniMax',
    'api.minimaxi.com': 'MiniMax',
    'api.lkeap.cloud.tencent.com': 'TokenHub',
    'api.openai.com': 'OpenAI',
    'api.anthropic.com': 'Anthropic',
    'dashscope.aliyuncs.com': '通义千问',
    'open.bigmodel.cn': '智谱',
    'api.moonshot.cn': 'Moonshot',
    '127.0.0.1': '本地服务',
    'localhost': '本地服务',
}


def mask_key(key: str | None) -> str | None:
    """脱敏：只暴露前 6 后 4 位，绝不回传完整 Key。"""
    if not key:
        return None
    if len(key) <= 10:
        return '****'
    return f'{key[:6]}...{key[-4:]}'


def infer_name(base_url: str) -> str:
    host = urlsplit(str(base_url or '').strip().rstrip('/')).hostname or ''
    return _HOST_NAMES.get(host) or host or '未命名提供方'


def infer_modalities(model_id: str, label: str = '') -> list[str]:
    """按 ID 猜模态：只用于发现式导入，用户可在模型行里改。"""
    text = f'{model_id} {label}'.lower()
    if any(k in text for k in ('3d', 'tripo', 'hunyuan3d', 'meshy', 'rodin')):
        return ['3d']
    if any(k in text for k in ('whisper', 'paraformer', 'sensevoice', 'transcribe', '-asr')):
        return ['speech']
    if any(k in text for k in ('tts', 'speech', 'audio', 'voice', 'cosyvoice', 'sambert')):
        return ['speech']
    if any(k in text for k in ('dall-e', 'dalle', 'imagen', 'flux', 'seedream', 'kolors',
                                'cogview', 'stable-diffusion', 'image-', '-image')):
        return ['image']
    if any(k in text for k in ('vl', 'vision', 'ocr', 'omni', 'multimodal')):
        return ['text', 'image']
    return ['text']


def infer_caps(model_id: str, label: str, modalities: list[str]) -> list[str]:
    text = f'{model_id} {label}'.lower()
    caps: list[str] = []
    if modalities == ['speech']:
        return ['asr'] if any(k in text for k in ('whisper', 'asr', 'paraformer')) else ['tts']
    if modalities == ['3d']:
        return ['3d_gen']
    if modalities == ['image']:
        return ['image_gen']
    caps.append('stream')
    if 'image' in modalities:
        caps.append('vision')
    if 'embed' not in text:
        caps.append('tools')
    if any(k in text for k in ('reason', 'thinking', '-r1', 'o1', 'o3')):
        caps.append('reasoning')
    return caps


def clean_models(models, source: str | None = None) -> list[dict]:
    """去重、截断并补齐模态/能力元数据（remote 与 manual 都走这里）。"""
    cleaned: list[dict] = []
    seen: set[str] = set()
    for item in models if isinstance(models, list) else []:
        if not isinstance(item, dict):
            continue
        model_id = str(item.get('id') or '').strip()[:160]
        if not model_id or model_id in seen:
            continue
        seen.add(model_id)
        label = str(item.get('label') or item.get('name') or model_id).strip()[:160] or model_id
        mods = [m for m in (item.get('modalities') or []) if m in MODALITIES]
        if not mods:
            mods = infer_modalities(model_id, label)
        caps = item.get('caps')
        if not isinstance(caps, list):
            caps = infer_caps(model_id, label, mods)
        context = item.get('context')
        try:
            context = int(context) if context else None
        except (TypeError, ValueError):
            context = None
        cleaned.append({
            'id': model_id,
            'label': label,
            'modalities': [str(m)[:8] for m in mods][:4],
            'caps': [str(c)[:24] for c in caps][:8],
            'context': context,
            'enabled': bool(item.get('enabled', True)),
            'source': str(item.get('source') or source or 'remote')[:12],
            'adapter': str(item.get('adapter') or 'openai')[:24],
        })
    return cleaned[:200]
