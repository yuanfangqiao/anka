"""Content-addressed attachments: store, capture, hydrate, metadata."""
import base64
import json
import tempfile
import unittest
from pathlib import Path

from app import attachments, settings, trajectory
from app.plugins import session_log

PNG = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wl2n0kAAAAASUVORK5CYII='
)
DATA_URL = 'data:image/png;base64,' + base64.b64encode(PNG).decode()


class AttachmentTests(unittest.TestCase):
    def setUp(self):
        self._old = settings.ATTACHMENTS_DIR
        self._old_sessions = session_log._SESSIONS_DIR
        self.tmp = tempfile.TemporaryDirectory()
        settings.ATTACHMENTS_DIR = Path(self.tmp.name) / 'attachments'
        session_log._SESSIONS_DIR = Path(self.tmp.name) / 'sessions'

    def tearDown(self):
        settings.ATTACHMENTS_DIR = self._old
        session_log._SESSIONS_DIR = self._old_sessions
        self.tmp.cleanup()

    def test_store_metadata_and_dedup(self):
        first = attachments.save_data_url(DATA_URL, name='shot.png', source='user')
        second = attachments.save_data_url(DATA_URL)
        self.assertEqual(first['id'], second['id'])
        self.assertEqual(first['mime'], 'image/png')
        self.assertEqual((first['width'], first['height']), (1, 1))
        self.assertEqual(first['name'], 'shot.png')
        self.assertEqual(first['url'], f'/api/attachments/{first["id"]}')
        path = attachments.path_of(first['id'])
        self.assertIsNotNone(path)
        self.assertEqual(path.read_bytes(), PNG)

    def test_capture_replaces_base64_and_hydrates(self):
        messages = [{'role': 'user', 'content': [
            {'type': 'text', 'text': 'look'},
            {'type': 'image_url', 'image_url': {'url': DATA_URL}},
        ]}]
        captured = attachments.capture_messages(messages)
        part = captured[0]['content'][1]
        self.assertTrue(part['image_url']['url'].startswith('anka-attachment://'))
        self.assertNotIn('data:image', json.dumps(captured))
        self.assertEqual(part['attachment']['width'], 1)
        hydrated = attachments.hydrate_messages(captured)
        self.assertEqual(hydrated[0]['content'][1]['image_url']['url'], DATA_URL)

    def test_chat_projection_and_trajectory_use_attachment_urls(self):
        session = 'a1' * 16
        session_log.bind(session)
        try:
            list(session_log._record_stream(
                {'model': 'm', 'messages': [{'role': 'user', 'content': [
                    {'type': 'text', 'text': 'look'},
                    {'type': 'image_url', 'image_url': {'url': DATA_URL}},
                ]}]},
                lambda: iter([{'type': 'text', 'content': 'ok'}]),
            ))
        finally:
            session_log.unbind()

        messages = session_log.session_messages(session)
        self.assertTrue(messages[0]['images'][0].startswith('/api/attachments/'))
        item = messages[0]['attachments'][0]
        self.assertEqual((item['width'], item['height']), (1, 1))
        self.assertEqual(item['mime'], 'image/png')

        data = trajectory.build(session)
        cell = data['turns'][0]['groups'][0]['cells'][0]
        self.assertEqual(cell['attachments'][0]['id'], item['id'])
        self.assertTrue(cell['images'][0].startswith('/api/attachments/'))

    def test_legacy_data_url_is_described_without_writing(self):
        meta = attachments.describe_data_url(DATA_URL)
        self.assertEqual(meta['source'], 'legacy')
        self.assertEqual(meta['url'], DATA_URL)
        self.assertEqual(meta['bytes'], len(PNG))
        self.assertFalse(any(Path(self.tmp.name).rglob('*.png')))


if __name__ == '__main__':
    unittest.main()
