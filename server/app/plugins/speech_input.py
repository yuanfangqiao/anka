"""Transcribe a short recording through the configured ASR model."""
import httpx

from app import settings
from app.cordis import Service

name = 'speech-input'
MAX_AUDIO = 8 * 1024 * 1024
AUDIO_EXTENSIONS = {'audio/webm': 'webm', 'audio/mp4': 'm4a', 'audio/ogg': 'ogg',
                    'audio/wav': 'wav', 'audio/x-wav': 'wav'}


class SpeechInput(Service):
    def __init__(self, ctx):
        super().__init__(ctx, name)

    def target(self):
        binding = settings.list_bindings().get('asr')
        if not binding or not binding['available']:
            raise ValueError('请先在设置的模型服务中绑定语音识别模型')
        return settings.resolve_model_ref(binding['ref'])

    async def transcribe(self, audio, mime, target):
        base = target['base_url'].rstrip('/').removesuffix('/chat/completions')
        if not base.endswith('/audio/transcriptions'):
            base += '/audio/transcriptions'
        key = target['api_key']
        headers = {'Authorization': f'Bearer {key}'} if key else {}
        async with httpx.AsyncClient(timeout=45, follow_redirects=False) as client:
            response = await client.post(base, headers=headers,
                                         data={'model': target['model_id']},
                                         files={'file': ('voice.' + AUDIO_EXTENSIONS[mime], audio, mime)})
            response.raise_for_status()
        try:
            text = response.json()['text'].strip()
        except (ValueError, KeyError, TypeError, AttributeError):
            raise RuntimeError('语音识别服务返回了无效结果') from None
        return text[:12000]
