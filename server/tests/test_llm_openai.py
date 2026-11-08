"""llm-openai 流式错误处理：429/4xx 不能被 httpx ResponseNotRead 吞掉，且可重试。"""
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app import settings
from app.plugins.llm_openai import OpenAIAdapter


class _Upstream(BaseHTTPRequestHandler):
    """可编排响应序列的最小上游；每次请求弹出一条脚本。"""

    protocol_version = 'HTTP/1.1'
    script: list = []
    calls: list = []

    def log_message(self, *args):  # noqa: A003 - 静默测试日志
        pass

    def do_POST(self):  # noqa: N802 - BaseHTTPRequestHandler 约定
        cls = type(self)
        length = int(self.headers.get('content-length') or 0)
        cls.calls.append({'path': self.path, 'body': self.rfile.read(length)})
        item = cls.script.pop(0) if cls.script else {'status': 500, 'body': 'script exhausted'}

        if item.get('sse'):
            self.send_response(item.get('status', 200))
            self.send_header('content-type', 'text/event-stream')
            self.send_header('connection', 'close')
            self.end_headers()
            for chunk in item['sse']:
                self.wfile.write(chunk.encode())
                self.wfile.flush()
            return

        payload = (item.get('body') or '').encode()
        self.send_response(item.get('status', 200))
        self.send_header('content-type', 'application/json')
        self.send_header('content-length', str(len(payload)))
        for key, value in (item.get('headers') or {}).items():
            self.send_header(key, value)
        self.send_header('connection', 'close')
        self.end_headers()
        self.wfile.write(payload)


SSE_OK = [
    'data: {"choices":[{"delta":{"content":"你"}}]}\n\n',
    'data: {"choices":[{"delta":{"content":"好"}}]}\n\n',
    'data: [DONE]\n\n',
]


class LlmStreamErrorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), _Upstream)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        _Upstream.script = []
        _Upstream.calls = []
        self.tmp = TemporaryDirectory()
        root = Path(self.tmp.name)
        self.patches = [
            patch.object(settings, 'PROVIDERS_FILE', root / 'providers.json'),
            patch.object(settings, 'CREDENTIALS_FILE', root / 'credentials.json'),
            patch.object(settings, 'USER_SETTINGS_FILE', root / 'settings.json'),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.tmp.cleanup()

    def adapter(self) -> OpenAIAdapter:
        return OpenAIAdapter(base_url=f'http://127.0.0.1:{self.port}/v1', api_key='sk-test')

    def collect(self, model='kimi-test') -> str:
        chunks = list(self.adapter().stream([{'role': 'user', 'content': 'hi'}], model=model))
        return ''.join(chunk.get('content', '') for chunk in chunks if chunk.get('type') == 'text')

    def test_rate_limit_body_is_read_and_retried(self):
        body = json.dumps({'error': {'message': 'rate limit exceeded'}})
        _Upstream.script = [
            {'status': 429, 'body': body, 'headers': {'retry-after': '0'}},
            {'status': 429, 'body': body, 'headers': {'retry-after': '0'}},
            {'status': 429, 'body': body, 'headers': {'retry-after': '0'}},
        ]
        text = self.collect()
        self.assertIn('429', text)
        self.assertIn('限流', text)
        self.assertIn('rate limit exceeded', text)
        self.assertIn('已自动重试 2 次', text)
        self.assertNotIn('ResponseNotRead', text)
        self.assertEqual(len(_Upstream.calls), 3)

    def test_retry_then_success(self):
        _Upstream.script = [
            {'status': 429, 'body': '{"error":{"message":"slow down"}}',
             'headers': {'retry-after': '0'}},
            {'status': 200, 'sse': SSE_OK},
        ]
        self.assertEqual(self.collect(), '你好')
        self.assertEqual(len(_Upstream.calls), 2)
        self.assertIn(b'"model":"kimi-test"', _Upstream.calls[0]['body'])

    def test_bad_request_is_surfaced_without_retry(self):
        _Upstream.script = [{
            'status': 400,
            'body': json.dumps({'error': {'message': 'invalid tool schema'}}),
        }]
        text = self.collect()
        self.assertIn('400', text)
        self.assertIn('invalid tool schema', text)
        self.assertEqual(len(_Upstream.calls), 1)

    def test_server_error_is_retried(self):
        _Upstream.script = [
            {'status': 500, 'body': '<html>oops</html>'},
            {'status': 200, 'sse': SSE_OK},
        ]
        self.assertEqual(self.collect(), '你好')
        self.assertEqual(len(_Upstream.calls), 2)

    def test_sse_error_payload_is_surfaced(self):
        _Upstream.script = [{'status': 200, 'sse': [
            'data: {"error":{"message":"quota exceeded"}}\n\n',
        ]}]
        text = self.collect()
        self.assertIn('quota exceeded', text)
        self.assertNotIn('没有返回内容', text)

    def test_empty_stream_is_reported(self):
        _Upstream.script = [{'status': 200, 'sse': ['data: [DONE]\n\n']}]
        text = self.collect()
        self.assertIn('没有返回内容', text)

    def test_stream_passthrough(self):
        _Upstream.script = [{'status': 200, 'sse': SSE_OK}]
        self.assertEqual(self.collect(), '你好')
        self.assertEqual(len(_Upstream.calls), 1)


if __name__ == '__main__':
    unittest.main()
