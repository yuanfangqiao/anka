"""
会话管理 API（M15）。

数据源是 session-log 插件的 append-only 日志（data/ai/sessions/*.jsonl）：
- GET    /api/sessions            会话摘要列表（按最近更新倒序）
- GET    /api/sessions/{id}       会话完整气泡历史
- GET    /api/sessions/{id}/trajectory  按轮次/步骤投影的轨迹（只读）
- DELETE /api/sessions/{id}       删除会话
"""

import re

from fastapi import APIRouter, HTTPException

from .. import trajectory, trajectory_store
from ..plugins import session_log
from ..schemas import ChatMessage, SessionDetail, SessionSummary

router = APIRouter(tags=['sessions'])


@router.get('/sessions', response_model=list[SessionSummary])
async def list_sessions() -> list:
    return session_log.list_sessions()


@router.get('/sessions/{session_id}', response_model=SessionDetail)
async def get_session(session_id: str) -> SessionDetail:
    messages = session_log.session_messages(session_id)
    if not messages:
        raise HTTPException(status_code=404,
                            detail={'error': 'not_found',
                                    'message': f'会话 {session_id} 不存在或为空'})
    title = next((m['text'][:24] for m in messages
                  if m['role'] == 'user' and m['text']), '新会话')
    return SessionDetail(
        id=session_id, title=title,
        messages=[ChatMessage(**m) for m in messages],
    )


@router.get('/sessions/{session_id}/trajectory')
async def get_trajectory(session_id: str) -> dict:
    """按轮次 / 步骤投影会话日志（轨迹标签页的只读数据源）。"""
    if not re.fullmatch(r'[a-f0-9]{32}', session_id):
        raise HTTPException(status_code=404,
                            detail={'error': 'not_found',
                                    'message': f'会话 {session_id} 不存在或为空'})
    data = trajectory.build(session_id)
    if data is None:
        raise HTTPException(status_code=404,
                            detail={'error': 'not_found',
                                    'message': f'会话 {session_id} 不存在或为空'})
    return data


@router.get('/sessions/{session_id}/trajectory/raw/{index}')
async def get_trajectory_raw(session_id: str, index: int) -> dict:
    """按事件序号返回轨迹里的一条原始日志（请求/响应原样查看）。"""
    if not re.fullmatch(r'[a-f0-9]{32}', session_id):
        raise HTTPException(status_code=404,
                            detail={'error': 'not_found', 'message': '会话不存在'})
    data = trajectory_store.raw_event(session_id, index)
    if data is None:
        raise HTTPException(status_code=404,
                            detail={'error': 'not_found', 'message': '事件不存在'})
    return data


@router.delete('/sessions/{session_id}')
async def delete_session(session_id: str) -> dict:
    return {'ok': session_log.delete_session(session_id)}
