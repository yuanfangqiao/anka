"""Content-addressed chat attachments (images from users and web observations).

Session logs keep only an immutable reference (`anka-attachment://<sha256>`) plus
display metadata; bytes live under `data/ai/attachments/<sha[:2]>/`. This mirrors
DSH's attachment seam at a smaller scale:
- capture: data URL -> validated bytes -> SHA-256 object + JSON metadata
- hydrate: reference -> data URL exactly when an LLM request needs the bytes
- serve: `/api/attachments/<id>` for the browser

Legacy sessions with inline data URLs still work: projections describe them on
the fly and never rewrite the log.
"""

import base64
import binascii
import hashlib
import json
import os
import time
from collections import OrderedDict
from pathlib import Path
from tempfile import NamedTemporaryFile

from app import attachment_image, settings

URI_PREFIX = 'anka-attachment://'
_DATA_URL_CACHE: OrderedDict[str, str] = OrderedDict()
_CAPTURE_IDS: OrderedDict[str, str] = OrderedDict()
_CACHE_ENTRIES = 24
MAX_BYTES = 32 * 1024 * 1024
FORMATS = {
    'image/png': 'png',
    'image/jpeg': 'jpg',
    'image/gif': 'gif',
    'image/webp': 'webp',
}


def _root() -> Path:
    return settings.ATTACHMENTS_DIR


def _parse_data_url(url: str) -> tuple[str, bytes]:
    header, _, encoded = url.partition(',')
    if ';base64' not in header:
        raise ValueError('attachment must be base64 data URL')
    mime = header[5:].split(';', 1)[0] or 'application/octet-stream'
    try:
        data = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError('invalid base64 attachment') from exc
    if not data:
        raise ValueError('empty attachment')
    if len(data) > MAX_BYTES:
        raise ValueError('attachment too large')
    return mime, data


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        try:
            temp.write(data)
            temp.flush()
            os.fsync(temp.fileno())
            os.replace(temp.name, path)
        finally:
            if os.path.exists(temp.name):
                os.unlink(temp.name)


def save_bytes(data: bytes, mime: str, *, name: str | None = None,
               source: str = 'chat') -> dict:
    """Store immutable bytes and return their public descriptor."""
    if not data or len(data) > MAX_BYTES:
        raise ValueError('attachment size out of range')
    digest = hashlib.sha256(data).hexdigest()
    extension = FORMATS.get(mime, 'bin')
    root = _root()
    target = root / digest[:2] / f'{digest}.{extension}'
    meta_path = root / digest[:2] / f'{digest}.json'
    if not target.is_file():
        _atomic_write(target, data)
    if not meta_path.is_file():
        width, height = attachment_image.image_size(data, mime)
        meta = {
            'id': digest,
            'mime': mime,
            'ext': extension,
            'bytes': len(data),
            'width': width,
            'height': height,
            'name': name or f'image.{extension}',
            'source': source,
            'created_at': int(time.time()),
            'url': f'/api/attachments/{digest}',
        }
        _atomic_write(meta_path, json.dumps(meta, ensure_ascii=False).encode('utf-8'))
    return metadata(digest)


def save_data_url(url: str, *, name: str | None = None, source: str = 'chat') -> dict:
    mime, data = _parse_data_url(url)
    return save_bytes(data, mime, name=name, source=source)


def metadata(attachment_id: str) -> dict:
    path = _root() / attachment_id[:2] / f'{attachment_id}.json'
    try:
        meta = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        meta = {'id': attachment_id}
    meta.setdefault('url', f'/api/attachments/{attachment_id}')
    return meta


def path_of(attachment_id: str) -> Path | None:
    meta = metadata(attachment_id)
    extension = meta.get('ext')
    if not isinstance(extension, str):
        return None
    path = _root() / attachment_id[:2] / f'{attachment_id}.{extension}'
    return path if path.is_file() else None


def data_url(attachment_id: str) -> str | None:
    """Hydrate one reference for an LLM request (small LRU cache)."""
    cached = _DATA_URL_CACHE.get(attachment_id)
    if cached is not None:
        _DATA_URL_CACHE.move_to_end(attachment_id)
        return cached
    path = path_of(attachment_id)
    if path is None:
        return None
    meta = metadata(attachment_id)
    mime = meta.get('mime') or 'application/octet-stream'
    encoded = base64.b64encode(path.read_bytes()).decode('ascii')
    url = f'data:{mime};base64,{encoded}'
    _DATA_URL_CACHE[attachment_id] = url
    if len(_DATA_URL_CACHE) > _CACHE_ENTRIES:
        _DATA_URL_CACHE.popitem(last=False)
    return url


def is_reference(url: object) -> bool:
    return isinstance(url, str) and url.startswith(URI_PREFIX)


def reference_id(url: str) -> str:
    return url[len(URI_PREFIX):]


_LEGACY_CACHE: dict[str, dict] = {}


def describe_data_url(url: str, *, name: str | None = None) -> dict:
    """Metadata for a legacy inline image, without writing it to the store."""
    mime, data = _parse_data_url(url)
    digest = hashlib.sha256(data).hexdigest()
    cached = _LEGACY_CACHE.get(digest)
    if cached is not None:
        return cached
    width, height = attachment_image.image_size(data, mime)
    meta = {
        'id': digest,
        'mime': mime,
        'ext': FORMATS.get(mime, 'bin'),
        'bytes': len(data),
        'width': width,
        'height': height,
        'name': name or 'image.' + FORMATS.get(mime, 'bin'),
        'source': 'legacy',
        'url': url,
    }
    _LEGACY_CACHE[digest] = meta
    return meta


def _capture_part(part: dict, index: int, source: str) -> dict:
    if part.get('type') != 'image_url':
        return part
    known = part.get('attachment')
    if isinstance(known, dict) and isinstance(known.get('id'), str):
        return {**part, 'image_url': {'url': f'{URI_PREFIX}{known["id"]}'}}
    image = part.get('image_url') or {}
    url = image.get('url')
    if is_reference(url):
        meta = metadata(reference_id(url))
        return {**part, 'attachment': meta}
    if not isinstance(url, str) or not url.startswith('data:'):
        return part
    capture_key = hashlib.sha256(
        (str(_root()) + '\0' + url).encode('ascii', 'ignore')).hexdigest()
    cached_id = _CAPTURE_IDS.get(capture_key)
    if cached_id is not None:
        meta = metadata(cached_id)
        if meta.get('mime'):
            _CAPTURE_IDS.move_to_end(capture_key)
            return {**part, 'image_url': {'url': f'{URI_PREFIX}{cached_id}'},
                    'attachment': meta}
        _CAPTURE_IDS.pop(capture_key, None)
    try:
        mime, data = _parse_data_url(url)
        extension = FORMATS.get(mime, 'bin')
        name = f'image.{extension}' if index == 1 else f'image-{index}.{extension}'
        meta = save_bytes(data, mime, name=name, source=source)
        _CAPTURE_IDS[capture_key] = meta['id']
        if len(_CAPTURE_IDS) > _CACHE_ENTRIES * 4:
            _CAPTURE_IDS.popitem(last=False)
        return {**part, 'image_url': {'url': f'{URI_PREFIX}{meta["id"]}'},
                'attachment': meta}
    except (ValueError, OSError):
        return part


def capture_messages(messages: list, *, source: str = 'chat') -> list:
    """Deep-copy messages, replacing inline image data URLs with references."""
    out: list = []
    image_index = 0
    for message in messages:
        copy = dict(message)
        content = copy.get('content')
        if isinstance(content, list):
            parts = []
            for part in content:
                if isinstance(part, dict) and part.get('type') == 'image_url':
                    image_index += 1
                    parts.append(_capture_part(part, image_index, source))
                else:
                    parts.append(part)
            copy['content'] = parts
        out.append(copy)
    return out


def hydrate_part(part: dict) -> dict:
    if part.get('type') != 'image_url':
        return part
    image = part.get('image_url') or {}
    url = image.get('url')
    if not is_reference(url):
        return part
    hydrated = data_url(reference_id(url))
    # Provider payloads must only contain the OpenAI content-part fields.
    return {'type': 'image_url', 'image_url': {'url': hydrated}} if hydrated else part


def hydrate_messages(messages: list) -> list:
    out: list = []
    for message in messages:
        copy = dict(message)
        content = copy.get('content')
        if isinstance(content, list):
            copy['content'] = [hydrate_part(part) if isinstance(part, dict) else part
                               for part in content]
        out.append(copy)
    return out


def image_parts(content) -> list[dict]:
    if not isinstance(content, list):
        return []
    return [part for part in content
            if isinstance(part, dict) and part.get('type') == 'image_url']


def collect_attachments(content) -> list[dict]:
    out = []
    for part in image_parts(content):
        meta = part_attachment(part)
        if meta:
            out.append(meta)
    return out


def part_attachment(part: dict) -> dict | None:
    """Descriptor for an image part, including legacy inline data URLs."""
    attachment = part.get('attachment')
    if isinstance(attachment, dict):
        return attachment
    image = part.get('image_url') or {}
    url = image.get('url')
    if is_reference(url):
        return metadata(reference_id(url))
    if isinstance(url, str) and url.startswith('data:'):
        try:
            return describe_data_url(url)
        except ValueError:
            return None
    return None
