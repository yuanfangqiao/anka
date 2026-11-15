"""Quickdraw uploads persist independently of the document message size."""

import hashlib
import json
import sqlite3
import struct
import tempfile
import unittest
import zlib
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import auth, deps, settings
from app.cordis import Loader, RootContext
from app.main import app
from app.plugins import sync_images

UPLOAD = '/api/sync/quickdraw/image'
SOCKET = '/api/sync/ws/test?app=quickdraw&file=images'


def large_png():
    def chunk(kind, body):
        return (struct.pack('!I', len(body)) + kind + body
                + struct.pack('!I', zlib.crc32(kind + body)))

    header = struct.pack('!IIBBBBB', 512, 256, 8, 2, 0, 0, 0)
    row = b'\x00' + b'\x11\x55\x99' * 512
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header)
            + chunk(b'IDAT', zlib.compress(row * 256, level=0))
            + chunk(b'IEND', b''))


class QuickdrawImagesTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.db = self.root / 'databases/agentos.db'
        self.enterContext(patch.object(settings, 'DATA_DIR', self.root))
        self.enterContext(patch.object(settings, 'SYNC_DB', self.db))
        self.enterContext(patch.object(auth, '_secret_cache', b'quickdraw-image-tests'))
        self.enterContext(patch.object(auth, 'DEBUG_DISABLE_AUTH', False))
        # Exercise the actual hub and SQLite store without booting unrelated plugins.
        context = RootContext()
        Loader(context).bootstrap({'sync-hub': {}})
        self.enterContext(patch.object(deps.manager, 'ctx', context))
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def login(self, client):
        client.cookies.set(auth.COOKIE_NAME, auth.create_session('quickdraw-test'))

    def upload(self, data, media_type='image/png'):
        return self.client.post(UPLOAD, content=data, headers={'Content-Type': media_type})

    def test_upload_then_sync_and_open_from_fresh_session(self):
        image = large_png()
        self.assertGreater(len(image), settings.SYNC_MAX_MSG)
        self.assertEqual(self.upload(image).status_code, 401)
        self.login(self.client)
        response = self.upload(image)
        self.assertEqual(response.status_code, 200)
        url = response.json()['src']
        digest = hashlib.sha256(image).hexdigest()
        self.assertEqual(url, f'/api/apps/anka-quickdraw/files/images/{digest[:2]}/{digest}.png')
        self.assertEqual(self.upload(image).json()['src'], url)
        target = self.root / f'apps/anka-quickdraw/files/images/{digest[:2]}/{digest}.png'
        self.assertEqual(target.read_bytes(), image)
        self.assertEqual(list(target.parent.iterdir()), [target])

        added = {
            'asset:1': {'id': 'asset:1', 'typeName': 'asset', 'src': url},
            'shape:1': {'id': 'shape:1', 'typeName': 'shape', 'type': 'image',
                        'props': {'assetId': 'asset:1'}},
        }
        with self.client.websocket_connect(SOCKET) as ws:
            ws.receive_json()
            ws.send_json({'type': 'doc', 'diff': {'added': added}})
            self.assertEqual(ws.receive_json()['type'], 'ack')

        with closing(sqlite3.connect(self.db)) as connection:
            snapshot, = connection.execute('SELECT snapshot FROM sync_doc').fetchone()
        self.assertEqual(json.loads(snapshot)['document']['store'], added)
        with closing(TestClient(app)) as fresh:
            self.assertEqual(fresh.get(url).status_code, 401)
            self.login(fresh)
            with fresh.websocket_connect(SOCKET) as ws:
                self.assertEqual(ws.receive_json()['snapshot']['document']['store'], added)
            self.assertEqual(fresh.get(url).content, image)

    def test_invalid_uploads_leave_no_files(self):
        self.login(self.client)
        self.assertEqual(self.upload(b'<svg/>', 'image/svg+xml').status_code, 415)
        self.assertEqual(self.upload(b'invalid').status_code, 422)
        with patch.object(sync_images, 'MAX_IMAGE_BYTES', 64):
            self.assertEqual(self.upload(large_png()).status_code, 413)
        self.assertFalse((self.root / 'apps').exists())
