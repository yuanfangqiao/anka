"""Regression coverage for live discovery and installing a Git checkout."""

import json
import shutil
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import auth, deps, settings
from app.main import app
from app.plugin_manager import PluginManager


class PluginManagementTests(unittest.TestCase):
    def setUp(self):
        contexts = ExitStack()
        self.addCleanup(contexts.close)
        root = Path(contexts.enter_context(tempfile.TemporaryDirectory()))
        self.plugins = root / 'plugins'
        self.plugins.mkdir()
        for key, value in {
            'APP_PLUGINS_DIR': self.plugins,
            'INSTALLED_FILE': root / 'installed.json',
            'LEDGER_FILE': root / 'ledger.jsonl',
            'LEDGER_SNAPSHOT': root / 'ledger.snapshot.json',
            'DEFAULT_INSTALLED': [],
        }.items():
            contexts.enter_context(patch.object(settings, key, value))
        contexts.enter_context(patch.object(deps, 'manager', PluginManager()))
        contexts.enter_context(patch.object(auth, '_secret_cache', b'plugin-management-tests'))
        contexts.enter_context(patch.object(auth, 'DEBUG_DISABLE_AUTH', False))
        self.broadcast = contexts.enter_context(patch('app.api.plugins.broadcast_shell_event'))
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def authenticate(self):
        self.client.cookies.set(auth.COOKIE_NAME, auth.create_session('plugin-test'))

    def test_available_rescans_after_folders_are_added_and_removed(self):
        self.authenticate()
        self.assertEqual(self.client.get('/api/plugins/available').json(), [])
        broken = self.plugins / 'broken'
        broken.mkdir()
        (broken / 'plugin.json').write_text(json.dumps({'id': 'broken', 'ui': {'dock': []},
                                                         'page': {'entry': 123}}))
        page = self.plugins / 'new-page'
        page.mkdir()
        (page / 'index.html').write_text('<h1>New page</h1>')

        response = self.client.get('/api/plugins/available')
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        found = {item['id']: item for item in response.json()}
        self.assertEqual(set(found), {'broken', 'new-page'})
        self.assertTrue(found['broken']['errors'])
        self.assertEqual(found['new-page']['errors'], [])

        shutil.rmtree(page)
        self.assertEqual([item['id'] for item in self.client.get('/api/plugins/available').json()],
                         ['broken'])

    def test_install_git_uses_manifest_id_and_rejects_duplicate_without_overwriting(self):
        url = 'https://github.com/owner/different-repo-name.git'
        self.assertEqual(self.client.post('/api/plugins/install-git', json={'url': url}).status_code, 401)
        self.authenticate()

        def clone(_, checkout):
            checkout.mkdir()
            (checkout / 'plugin.json').write_text(json.dumps({
                'id': 'git-page', 'name': 'Git page', 'version': '1.0.0',
                'kind': 'page', 'page': {'entry': 'index.html'},
            }))
            (checkout / 'index.html').write_text('<h1>Git page</h1>')

        with patch('app.plugin_git._clone', side_effect=clone):
            result = self.client.post('/api/plugins/install-git', json={'url': url})
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()['state'], 'PAGE')
            self.assertEqual(self.client.get('/api/apps').json()[0]['id'], 'git-page')
            self.assertEqual(self.client.get('/api/plugins/available').json(), [])
            self.broadcast.assert_awaited_once_with(
                {'type': 'plugins-changed', 'action': 'install', 'name': 'git-page'})

            page = self.plugins / 'git-page/index.html'
            page.write_text('local changes')
            duplicate = self.client.post('/api/plugins/install-git', json={'url': url})
            self.assertEqual(duplicate.status_code, 409)
            self.assertEqual(duplicate.json()['detail']['code'], 'E_ALREADY_INSTALLED')
            self.assertEqual(page.read_text(), 'local changes')
            self.assertEqual(list(self.plugins.iterdir()), [page.parent])

    def test_invalid_url_or_invalid_checkout_never_publishes_a_folder(self):
        self.authenticate()
        with patch('app.plugin_git._clone', side_effect=lambda _, path: path.mkdir()) as clone:
            for url in ('file:///tmp/repo.git', 'https://token@github.com/owner/repo.git'):
                result = self.client.post('/api/plugins/install-git', json={'url': url})
                self.assertEqual(result.status_code, 422)
                self.assertEqual(result.json()['detail']['code'], 'E_GIT_URL')
            clone.assert_not_called()

            result = self.client.post('/api/plugins/install-git',
                                      json={'url': 'https://github.com/owner/no-plugin.git'})
            self.assertEqual(result.status_code, 422)
            self.assertEqual(list(self.plugins.iterdir()), [])
            self.broadcast.assert_not_awaited()
