"""只读附件文件路由（内容寻址，浏览器 <img> 直接使用）。"""

import re

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from .. import attachments

router = APIRouter(tags=['attachments'])

_ID = re.compile(r'[a-f0-9]{64}')


@router.get('/attachments/{attachment_id}')
async def get_attachment(attachment_id: str) -> FileResponse:
    if not _ID.fullmatch(attachment_id):
        raise HTTPException(status_code=404, detail='attachment not found')
    path = attachments.path_of(attachment_id)
    if path is None:
        raise HTTPException(status_code=404, detail='attachment not found')
    meta = attachments.metadata(attachment_id)
    name = str(meta.get('name') or 'image').replace('"', '')
    return FileResponse(
        path,
        media_type=meta.get('mime') or 'application/octet-stream',
        headers={
            'Cache-Control': 'private, max-age=31536000, immutable',
            'Content-Disposition': f'inline; filename="{name}"',
        },
    )
