"""OpenAI-compatible model settings: persistence, endpoint switching and masking."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import settings

TOKENHUB = 'https://api.lkeap.cloud.tencent.com/plan/v3'


class ModelSettingsTests(unittest.TestCase):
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

    def test_default_endpoint_keeps_builtin_models(self):
        self.assertEqual(settings.get_base_url(), TOKENHUB)
        self.assertEqual(len(settings.get_models()), 13)
        self.assertEqual(settings.get_default_model(), 'tc-code-latest')

    def test_custom_endpoint_and_cached_models(self):
        settings.set_provider(
            base_url='https://api.deepseek.com/',
            api_key='sk-1234567890abcdef',
            models=[{'id': 'deepseek-flash', 'name': 'DeepSeek Flash'},
                    {'id': 'deepseek-v4-pro'}])
        self.assertEqual(settings.get_base_url(), 'https://api.deepseek.com')
        self.assertEqual(settings.get_api_key(), 'sk-1234567890abcdef')
        self.assertEqual(settings.masked_api_key(), 'sk-123...cdef')
        self.assertEqual([m['id'] for m in settings.get_models()],
                         ['deepseek-flash', 'deepseek-v4-pro'])
        # The old TokenHub default must not be sent to the new endpoint.
        self.assertEqual(settings.get_default_model(), 'deepseek-flash')

        # Re-saving the same endpoint keeps the cached list.
        settings.set_provider(base_url='https://api.deepseek.com')
        self.assertEqual(len(settings.get_models()), 2)

    def test_endpoint_switch_drops_cached_models_and_default(self):
        settings.set_provider(base_url='https://a.example/v1',
                              models=[{'id': 'model-a'}])
        settings.save_user_settings({'default_model': 'custom-model'})
        self.assertEqual(settings.get_default_model(), 'custom-model')
        settings.set_provider(base_url='https://b.example/v1')
        self.assertEqual(settings.get_models(), [])
        self.assertEqual(settings.get_default_model(), '')
        # Going back to the builtin TokenHub endpoint must not resurrect it either.
        settings.set_provider(base_url=TOKENHUB)
        self.assertEqual(settings.get_default_model(), 'tc-code-latest')

    def test_manual_default_survives_without_model_list(self):
        settings.set_provider(base_url='http://127.0.0.1:11434/v1')
        settings.save_user_settings({'default_model': 'qwen2.5'})
        self.assertEqual(settings.get_default_model(), 'qwen2.5')
        self.assertEqual([m['id'] for m in settings.get_models()], ['qwen2.5'])

    def test_manual_default_wins_over_partial_model_list(self):
        settings.set_provider(base_url='https://api.deepseek.com',
                              models=[{'id': 'deepseek-flash'}])
        settings.save_user_settings({'default_model': 'deepseek-reasoner'})
        self.assertEqual(settings.get_default_model(), 'deepseek-reasoner')
        self.assertEqual([m['id'] for m in settings.get_models()],
                         ['deepseek-reasoner', 'deepseek-flash'])

    def test_legacy_credential_key_and_env_precedence(self):
        self.credentials.write_text(
            json.dumps({'tokenhub_api_key': 'sk-legacy'}), encoding='utf-8')
        self.assertEqual(settings.get_api_key(), 'sk-legacy')
        with patch.dict(os.environ, {'AGENTOS_OPENAI_KEY': 'sk-env'}):
            self.assertEqual(settings.get_api_key(), 'sk-env')

    def test_env_base_override_does_not_wipe_cached_models(self):
        with patch.dict(os.environ, {'AGENTOS_OPENAI_BASE_URL': 'https://env.example/v1'}):
            settings.set_provider(base_url='https://env.example/v1',
                                  models=[{'id': 'env-model'}])
            settings.set_provider(base_url='https://ignored.example/v1')
            self.assertEqual(settings.get_base_url(), 'https://env.example/v1')
            self.assertEqual([m['id'] for m in settings.get_models()], ['env-model'])

    def test_invalid_base_url_is_rejected(self):
        for value in ('ftp://example.com', 'https://user:pass@example.com', ''):
            with self.assertRaises(ValueError):
                settings.set_provider(base_url=value)
        self.assertFalse(self.credentials.exists())


if __name__ == '__main__':
    unittest.main()
