"""Durable storage for Quickdraw images referenced by document snapshots."""

import hashlib
import os
from tempfile import NamedTemporaryFile

from app import settings

APP_ID = 'anka-quickdraw'
MAX_IMAGE_BYTES = 24 * 1024 * 1024
FORMATS = {
    'image/png': ('png', lambda data: data.startswith(b'\x89PNG\r\n\x1a\n')),
    'image/jpeg': ('jpg', lambda data: data.startswith(b'\xff\xd8\xff')),
    'image/gif': ('gif', lambda data: data.startswith((b'GIF87a', b'GIF89a'))),
    'image/webp': ('webp', lambda data: data.startswith(b'RIFF') and data[8:12] == b'WEBP'),
}


def save_image(media_type: str, data: bytearray) -> str:
    extension, matches_format = FORMATS[media_type]
    if not matches_format(data):
        raise ValueError('image does not match its content type')
    digest = hashlib.sha256(data).hexdigest()
    relative = f'images/{digest[:2]}/{digest}.{extension}'
    target = settings.app_data_dir(APP_ID) / 'files' / relative
    if not target.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=target.parent, delete=False) as temp:
            try:
                temp.write(data)
                temp.flush()
                os.fsync(temp.fileno())
                os.replace(temp.name, target)
            finally:
                if os.path.exists(temp.name):
                    os.unlink(temp.name)
    return f'/api/apps/{APP_ID}/files/{relative}'
