"""Event-loop-owned browser peers, callable from the synchronous Agent worker."""
import asyncio
import base64
import concurrent.futures
import json
import secrets
from dataclasses import dataclass

MAX_FRAME = 64 * 1024
MAX_IMAGE = 1024 * 1024
COMMAND_TIMEOUT = 24
PAUSE_TIMEOUT = 600
RECOVERABLE_OBSERVATION_ERRORS = frozenset({
    'stale_observation', 'canvas_image_missing', 'wrong_image_source', 'canvas_obstructed',
    'invalid_canvas_target', 'image_capture_failed', 'target_obstructed', 'unchanged_retry',
    'target_unstable', 'partial_action', 'resume_required',
    'scroll_target_unavailable', 'drop_refused',
    'action_timeout',
})


class WebUseError(Exception):
    def __init__(self, message='', code=None):
        super().__init__(message)
        self.code = code


class WebUsePaused(WebUseError):
    pass


@dataclass
class Observation:
    text: str
    image: str
    before_image: str | None = None

    def __str__(self):
        return self.text


class Peer:
    def __init__(self, user, socket):
        self.id = secrets.token_urlsafe(24)
        self.user = user
        self.socket = socket
        self.loop = asyncio.get_running_loop()
        self.lease = None
        self.pending = None
        self.closed = False
        self.resumed = asyncio.Event()
        self.resumed.set()

    def reserve(self):
        if self.closed or self.lease is not None:
            raise WebUseError('这个窗口已有网页操作任务，或已经断开')
        self.lease = secrets.token_urlsafe(18)
        self.resumed.set()
        return self.lease

    def release(self, lease):
        if self.lease == lease:
            self.lease = None
            self.resumed.set()

    def abort(self):
        self.closed = True
        self.resumed.set()
        if self.pending and not self.pending['future'].done():
            self.pending['future'].set_exception(WebUseError('浏览器连接已断开'))

    def receive(self, message):
        control = message.get('type')
        if control in ('pause', 'resume'):
            if self.lease and not self.closed and message.get('lease', self.lease) == self.lease:
                if control == 'resume':
                    self.resumed.set()
                else:
                    self.resumed.clear()
                    if self.pending and not self.pending['future'].done():
                        self.pending['future'].set_exception(WebUsePaused())
            return
        pending = self.pending
        if not pending or message.get('id') != pending['id'] or message.get('type') != 'result':
            return
        future = pending['future']
        if future.done():
            return
        if message.get('ok') is True and isinstance(message.get('data'), dict):
            future.set_result(message['data'])
        else:
            code = message.get('code')
            future.set_exception(WebUseError(
                str(message.get('error') or '浏览器执行失败')[:400],
                code if isinstance(code, str) and code in RECOVERABLE_OBSERVATION_ERRORS else None,
            ))

    def image_slot(self, request_id, slot='after'):
        p = self.pending
        if self.closed or not p or p['id'] != request_id or slot not in p['image_slots'] or p['future'].done():
            raise WebUseError('截图请求已结束')
        if slot in p['images']:
            raise WebUseError('截图已经上传')
        return p

    async def wait_for_resume(self, lease):
        try:
            await asyncio.wait_for(self.resumed.wait(), PAUSE_TIMEOUT)
        except TimeoutError:
            raise WebUseError('接管等待超时，网页操作已暂停') from None
        if self.closed or self.lease != lease:
            raise WebUseError('浏览器连接已失效')

    async def request(self, lease, command, args):
        if not self.resumed.is_set():
            await self.wait_for_resume(lease)
            if command not in ('observe', 'list_apps'):
                raise WebUseError('用户已接管过页面。请重新观察并核对当前状态，再决定是否操作',
                                  'resume_required')
        if self.closed or self.lease != lease or self.pending is not None:
            raise WebUseError('浏览器连接已失效或正在执行动作')
        request_id = secrets.token_urlsafe(18)
        future = self.loop.create_future()
        slots = ()
        if command == 'stroke':
            slots = ('before', 'after')
        elif command == 'observe' and args.get('image') is True:
            slots = ('after',)
        elif command in ('tap', 'double_tap', 'press') or (
                command in ('hover', 'drag', 'swipe') and
                (args.get('reviewImage') is True or 'x' in args or 'from' in args)):
            slots = ('after',)
        pending = {'id': request_id, 'future': future, 'images': {}, 'image_slots': slots}
        self.pending = pending
        try:
            await asyncio.wait_for(self.socket.send_json({
                'type': 'command', 'id': request_id, 'lease': lease, 'command': command, 'args': args,
            }), 4)
            result = await asyncio.wait_for(future, COMMAND_TIMEOUT)
            text = json.dumps(result, ensure_ascii=False, allow_nan=False)
            if 'after' in pending['images'] and isinstance(result.get('image'), dict):
                def url(slot):
                    mime, data = pending['images'][slot]
                    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"

                return Observation(text, url('after'), url('before') if 'before' in pending['images'] else None)
            return text
        except WebUsePaused:
            await self.wait_for_resume(lease)
            raise WebUseError('此动作被接管中断，可能已产生效果。请先重新观察并核对结果',
                              'resume_required') from None
        except (TimeoutError, asyncio.CancelledError):
            if not self.closed:
                try:
                    await asyncio.wait_for(self.socket.send_json({'type': 'cancel', 'id': request_id}), 1)
                except Exception:
                    self.abort()
            raise
        finally:
            if not future.done():
                future.cancel()
            elif not future.cancelled():
                future.exception()
            self.pending = None

    def call(self, lease, cancel, command, args):
        if cancel.is_set() or self.closed:
            raise WebUseError('网页操作已停止')
        coroutine = self.request(lease, command, args)
        try:
            future = asyncio.run_coroutine_threadsafe(coroutine, self.loop)
        except RuntimeError:
            coroutine.close()
            raise WebUseError('浏览器连接已关闭') from None
        while True:
            if cancel.is_set():
                future.cancel()
                raise WebUseError('网页操作已停止')
            try:
                return future.result(.1)
            except concurrent.futures.TimeoutError:
                if future.done():
                    raise WebUseError('浏览器响应超时；请重新观察后再操作', 'action_timeout') from None
