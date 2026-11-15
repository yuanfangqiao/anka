"""多提供方注册表：迁移、模型解析、能力绑定与删除保护。"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import settings


class ProviderStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.credentials = root / 'credentials.json'
        self.user_settings = root / 'settings.json'
        self.providers = root / 'providers.json'
        self.patches = [
            patch.object(settings, 'CREDENTIALS_FILE', self.credentials),
            patch.object(settings, 'PROVIDERS_FILE', self.providers),
            patch.object(settings, 'USER_SETTINGS_FILE', self.user_settings),
            patch.dict(os.environ, {
                'AGENTOS_OPENAI_BASE_URL': '',
                'AGENTOS_TOKENHUB_URL': '',
                'AGENTOS_OPENAI_KEY': '',
                'AGENTOS_TOKENHUB_KEY': '',
            }),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.tmp.cleanup()

    def write_legacy(self, base_url, key=None, models=None, default=None):
        data = {'base_url': base_url}
        if key:
            data['api_key'] = key
        if models is not None:
            data['models'] = models
            data['models_base_url'] = base_url.rstrip('/')
        self.credentials.write_text(json.dumps(data), encoding='utf-8')
        self.user_settings.write_text(
            json.dumps({'default_model': default} if default else {}), encoding='utf-8')

    def test_legacy_config_migrates_into_default_provider(self):
        self.write_legacy('https://api.deepseek.com', 'sk-legacy-123456789',
                          [{'id': 'deepseek-flash', 'name': 'DeepSeek Flash'}],
                          default='deepseek-flash')
        providers = settings.list_providers()
        self.assertEqual(len(providers), 1)
        self.assertEqual(providers[0]['id'], settings.DEFAULT_PROVIDER_ID)
        self.assertEqual(providers[0]['name'], 'DeepSeek')
        self.assertEqual(providers[0]['models'][0]['id'], 'deepseek-flash')
        self.assertEqual(providers[0]['models'][0]['modalities'], ['text'])
        self.assertTrue(providers[0]['has_key'])
        self.assertEqual(providers[0]['api_key_masked'], 'sk-leg...6789')
        self.assertEqual(settings.get_default_model(), 'deepseek-flash')
        self.assertEqual(settings.list_bindings()['chat']['model_id'], 'deepseek-flash')
        # 迁移只读，不落盘
        self.assertFalse(self.providers.exists())

    def test_second_provider_does_not_touch_first(self):
        settings.set_provider(base_url='https://api.deepseek.com',
                              api_key='sk-deep-123456',
                              models=[{'id': 'deepseek-flash'}])
        second = settings.create_provider(
            name='MiniMax', base_url='https://api.minimax.chat/v1',
            api_key='sk-mini-abcdef', preset='minimax',
            models=[{'id': 'MiniMax-M3'}, {'id': 'speech-02-hd'}])
        self.assertEqual(len(settings.list_providers()), 2)
        self.assertEqual(second['name'], 'MiniMax')
        self.assertTrue(self.providers.exists())
        # 第一个提供方端点与模型不受影响
        self.assertEqual(settings.get_base_url(), 'https://api.deepseek.com')
        self.assertEqual([m['id'] for m in settings.list_providers()[0]['models']],
                         ['deepseek-flash'])
        self.assertEqual(second['models'][1]['modalities'], ['speech'])

    def test_binding_and_resolution_routes_to_provider(self):
        settings.set_provider(base_url='https://api.deepseek.com',
                              api_key='sk-deep',
                              models=[{'id': 'deepseek-flash'}])
        mini = settings.create_provider(name='MiniMax', base_url='https://api.minimax.chat/v1',
                                        api_key='sk-mini', models=[{'id': 'MiniMax-M3'}])
        bindings = settings.set_binding('chat', mini['id'], 'MiniMax-M3')
        self.assertEqual(bindings['chat']['provider_id'], mini['id'])
        ref = settings.get_default_model()
        self.assertEqual(ref, f'{mini["id"]}::MiniMax-M3')
        target = settings.resolve_model_ref(ref)
        self.assertEqual(target['base_url'], 'https://api.minimax.chat/v1')
        self.assertEqual(target['api_key'], 'sk-mini')
        self.assertEqual(target['model_id'], 'MiniMax-M3')
        # 模型清单里跨提供方出现，默认提供方在前
        models = settings.get_models()
        self.assertEqual(models[0]['id'], ref)
        self.assertIn('deepseek-flash', [m['id'] for m in models])

    def test_plain_model_resolves_to_chat_provider(self):
        settings.set_provider(base_url='https://api.deepseek.com', api_key='sk-deep',
                              models=[{'id': 'deepseek-flash'}])
        target = settings.resolve_model_ref('deepseek-flash')
        self.assertEqual(target['provider_id'], settings.DEFAULT_PROVIDER_ID)
        self.assertEqual(target['base_url'], 'https://api.deepseek.com')

    def test_legacy_model_selection_preserves_provider_with_duplicate_id(self):
        settings.set_provider(base_url='https://api.deepseek.com', api_key='sk-deep',
                              models=[{'id': 'deepseek-flash'}])
        other = settings.create_provider(name='Other', base_url='https://other.example/v1',
                                         api_key='sk-other', models=[{'id': 'deepseek-flash'}])
        other_ref = f'{other["id"]}::deepseek-flash'
        settings.set_binding('chat', other['id'], 'deepseek-flash')
        self.assertEqual(settings.resolve_model_ref(other_ref)['api_key'], 'sk-other')
        self.assertEqual(settings.resolve_model_ref('deepseek-flash')['api_key'], 'sk-deep')

        settings.set_chat_model('deepseek-flash')
        binding = settings.list_bindings()['chat']
        self.assertEqual(binding['provider_id'], settings.DEFAULT_PROVIDER_ID)
        self.assertTrue(binding['available'])

    def test_repairs_legacy_chat_binding_with_missing_model(self):
        settings.set_provider(base_url='https://api.deepseek.com',
                              models=[{'id': 'deepseek-flash'}])
        other = settings.create_provider(name='Kimi', base_url='https://api.moonshot.cn/v1',
                                         models=[{'id': 'kimi-k3'}])
        state = json.loads(self.providers.read_text(encoding='utf-8'))
        state['version'] = 2
        state['bindings']['chat'] = {'provider_id': other['id'], 'model_id': 'deepseek-flash'}
        self.providers.write_text(json.dumps(state), encoding='utf-8')
        settings.save_user_settings({'default_model': 'deepseek-flash'})

        binding = settings.list_bindings()['chat']
        self.assertTrue(binding['available'])
        self.assertEqual(binding['provider_id'], settings.DEFAULT_PROVIDER_ID)
        self.assertEqual(settings.get_default_model(), 'deepseek-flash')
        self.assertEqual(settings.resolve_model_ref(binding['ref'])['base_url'],
                         'https://api.deepseek.com')

        settings.set_binding('chat', other['id'], 'kimi-k3')
        self.assertEqual(settings.get_default_model(), f'{other["id"]}::kimi-k3')

    def test_binding_rejects_wrong_modality(self):
        provider = settings.create_provider(
            name='MiniMax', base_url='https://api.minimax.chat/v1',
            models=[{'id': 'image-01'}, {'id': 'MiniMax-M3'}])
        with self.assertRaises(ValueError):
            settings.set_binding('chat', provider['id'], 'image-01')
        image = settings.set_binding('image_gen', provider['id'], 'image-01')
        self.assertEqual(image['image_gen']['model_id'], 'image-01')

    def test_disabled_model_keeps_binding_but_blocks_resolution(self):
        provider = settings.create_provider(name='DeepSeek', base_url='https://api.deepseek.com',
                                            models=[{'id': 'deepseek-flash'}])
        settings.set_binding('chat', provider['id'], 'deepseek-flash')
        settings.update_provider_model(provider['id'], 'deepseek-flash', enabled=False)
        self.assertIn('chat', settings.list_bindings())
        self.assertFalse(settings.list_bindings()['chat']['available'])
        with self.assertRaises(ValueError):
            settings.resolve_model_ref(f'{provider["id"]}::deepseek-flash')

    def test_delete_is_blocked_until_unbound(self):
        provider = settings.create_provider(name='DeepSeek', base_url='https://api.deepseek.com',
                                            models=[{'id': 'deepseek-flash'}])
        settings.set_binding('chat', provider['id'], 'deepseek-flash')
        with self.assertRaises(ValueError):
            settings.delete_provider(provider['id'])
        result = settings.delete_provider(provider['id'], force=True)
        self.assertEqual(result['unbound'], ['chat'])
        self.assertEqual(settings.list_bindings(), {})

    def test_sync_merges_and_keeps_manual_models(self):
        provider = settings.create_provider(name='DeepSeek', base_url='https://api.deepseek.com')
        settings.add_provider_model(provider['id'], 'my-local-model', label='本地模型')
        settings.sync_provider_models(provider['id'],
                                      [{'id': 'deepseek-flash'}, {'id': 'deepseek-reasoner'}])
        ids = [m['id'] for m in settings.get_provider(provider['id'])['models']]
        self.assertEqual(ids, ['deepseek-flash', 'deepseek-reasoner', 'my-local-model'])
        self.assertEqual(settings.get_provider(provider['id'])['health']['status'], 'ok')

    def test_remove_model_clears_binding(self):
        provider = settings.create_provider(name='DeepSeek', base_url='https://api.deepseek.com',
                                            models=[{'id': 'deepseek-flash'}])
        settings.set_binding('chat', provider['id'], 'deepseek-flash')
        result = settings.remove_provider_model(provider['id'], 'deepseek-flash')
        self.assertEqual(result['unbound'], ['chat'])
        self.assertEqual(settings.list_bindings(), {})

    def test_rate_limited_health_recovers_on_success(self):
        provider = settings.create_provider(name='Kimi', base_url='https://api.moonshot.cn/v1')
        settings.set_provider_health(provider['id'], 'rate_limited', 'HTTP 429')
        self.assertEqual(settings.get_provider(provider['id'])['health']['status'], 'rate_limited')
        settings.mark_provider_ok(provider['id'])
        self.assertEqual(settings.get_provider(provider['id'])['health']['status'], 'ok')

    def test_modality_inference(self):
        self.assertEqual(settings.infer_modalities('speech-02-hd'), ['speech'])
        self.assertEqual(settings.infer_modalities('whisper-1'), ['speech'])
        self.assertEqual(settings.infer_modalities('image-01'), ['image'])
        self.assertEqual(settings.infer_modalities('gpt-4o'), ['text'])
        self.assertEqual(settings.infer_modalities('qwen-vl-max'), ['text', 'image'])
        self.assertEqual(settings.infer_modalities('hunyuan3d-2'), ['3d'])

    def test_capability_list_shape(self):
        keys = [c['key'] for c in settings.CAPABILITIES]
        self.assertEqual(keys, ['chat', 'embedding', 'tts', 'asr',
                                'image_gen', 'vision', '3d_gen'])
        for cap in settings.CAPABILITIES:
            self.assertIn(cap['modality'], settings.MODALITIES)


if __name__ == '__main__':
    unittest.main()
