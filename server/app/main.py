"""
FastAPI 应用入口。

- lifespan 内 bootstrap 插件内核（持锁 + to_thread）
- /api/* 业务路由
- 生产形态：托管 web/dist（/assets 静态目录 + SPA 深链回退 index.html）
"""

import asyncio
import logging
import re
from contextlib import asynccontextmanager
from time import perf_counter

_IMPORT_STARTED = perf_counter()

from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import (HTMLResponse, JSONResponse,
                               RedirectResponse)

from . import auth, deps, settings
from .static_assets import CompressedStaticFiles, StaticCompressionMiddleware, static_file
from .api import (apps, attachments, chat, health, model_service_api, plugins, runs,
                 sessions, settings_api, sync_api, web_use)
from .logging_conf import setup_logging
from .rooms import api as room_api, pages as room_pages
from .rooms.security import guest_asset
from .devices import api as device_api, pages as device_pages
from .startup_trace import phase

log = logging.getLogger('agentos')


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    with phase('后端应用启动'):
        with phase('等待内核锁'):
            await deps.kernel_lock.acquire()
        try:
            await asyncio.to_thread(
                deps.manager.bootstrap,
                settings.PLUGIN_CONFIG,
                settings.PLUGINS_PACKAGE,
            )
        finally:
            deps.kernel_lock.release()
    # M17.10：启动时记录版本戳，便于排查多终端版本偏斜
    log.info('Anka ready, dist=%s (exists=%s), front_build=%s, api_build=%s',
             settings.DIST_DIR, settings.DIST_DIR.is_dir(),
             health.get_front_build(), health.API_BUILD)
    yield


app = FastAPI(title='Anka', lifespan=lifespan)
app.add_middleware(StaticCompressionMiddleware)

# M18：应用层鉴权 —— 放行登录相关、健康检查（版本巡检需要且无敏感数据）、
# 壳静态资源（登录页在壳内渲染）；保护其余 /api/* 与插件产物。
# 注意：HTTP 中间件不覆盖 WebSocket，sync_api.py 单独校验。
_PUBLIC = ('/api/auth/', '/api/health', '/api/rooms/', '/api/devices/')
_PROTECTED = ('/api/', '/plugins/', '/plugin-dist/')


@app.middleware('http')
async def auth_guard(request, call_next):
    path = request.url.path
    if (path.startswith(_PROTECTED) and not path.startswith(_PUBLIC)
            and auth.current_user(request) is None and not guest_asset(request)):
        return JSONResponse(
            {'detail': {'error': 'unauthorized',
                        'message': '未登录或会话已过期'}},
            status_code=401)
    return await call_next(request)


app.include_router(auth.router, prefix='/api')
# M18：登录页（后端直出，不走 SPA；置于 spa_fallback 之前）
app.include_router(auth.page_router)
app.include_router(health.router, prefix='/api')
app.include_router(plugins.router, prefix='/api/plugins')
app.include_router(apps.router, prefix='/api')
app.include_router(chat.router, prefix='/api')
app.include_router(attachments.router, prefix='/api')
app.include_router(runs.router, prefix='/api')
app.include_router(sessions.router, prefix='/api')
app.include_router(settings_api.router, prefix='/api')
app.include_router(model_service_api.router, prefix='/api')
app.include_router(sync_api.router, prefix='/api')
app.include_router(web_use.router, prefix='/api')
app.include_router(room_api.router)
app.include_router(room_pages.router)
app.include_router(device_api.router)
app.include_router(device_pages.router)

_DIST = settings.DIST_DIR
if (_DIST / 'assets').is_dir():
    app.mount('/assets', CompressedStaticFiles(directory=_DIST / 'assets'), name='assets')

# M9：插件前端「安装时编译」产物（.plugin-dist/<id>/index.js）
settings.PLUGIN_DIST_DIR.mkdir(parents=True, exist_ok=True)
app.mount('/plugin-dist', CompressedStaticFiles(directory=settings.PLUGIN_DIST_DIR),
          name='plugin-dist')

# M11：插件目录静态伺服（dev 由 vite 中间件承担，prod 走这里；
# 与 dev URL 契约一致，page 类静态页应用的入口即 /plugins/<id>/index.html）

@app.api_route('/plugins/{plugin_id}/{page_path:path}', methods=['GET', 'HEAD'], include_in_schema=False)
async def serve_plugin_html(plugin_id: str, page_path: str, request: Request):
    """page 类插件 HTML 伺服：改写绝对路径，适配构建时 base="/" 的产物。

    场景：第三方打包好的静态页（如 excalidraw）构建时默认 base="/"，
    其 index.html 引用 /assets/xxx.js。挂上 /plugins/<id>/ 后浏览器
    从站点根 /assets 找 → 404（且会拿到主应用的资源）。
    修复：伺服 .html 时把 src="/X" href="/X" 改写为 src="/plugins/<id>/<dir>/X"。
    其他资源（.js/.css/.png/...）由下面 mount('/plugins') 正常伺服。
    """
    if not page_path.endswith('.html'):
        # 非 HTML 走 StaticFiles mount
        root = (settings.APP_PLUGINS_DIR / plugin_id).resolve()
        target = (root / page_path).resolve()
        if not target.is_relative_to(root):
            raise HTTPException(status_code=404)
        if target.is_file():
            return static_file(target, request)
        raise HTTPException(status_code=404, detail=f'{plugin_id}/{page_path}')

    root = (settings.APP_PLUGINS_DIR / plugin_id).resolve()
    target = (root / page_path).resolve()
    if not target.is_relative_to(root):
        raise HTTPException(status_code=404)
    if not target.is_file():
        raise HTTPException(status_code=404, detail=f'{plugin_id}/{page_path}')

    # 挂载前缀：HTML 所在目录的 URL 路径（末尾带 /）
    url_prefix = f'/plugins/{plugin_id}/{page_path.rsplit("/", 1)[0] + "/" if "/" in page_path else ""}'
    html = target.read_text(encoding='utf-8')
    # 注入 <base>：处理相对路径 + 处理所有以 / 开头的资源
    base_tag = f'<base href="{url_prefix}">'
    if '<base' not in html:
        html = re.sub(r'(<head[^>]*>)', r'\1' + base_tag, html, count=1)
    # 把 src="/X" href="/X" 改写为 src="{prefix}X" —— 跳过 /plugins/、/api/、http(s)
    def _rewrite(m):
        attr, quote, path = m.group(1), m.group(2), m.group(3)
        if path.startswith(('//', '/plugins/', '/api/')) or path.split('?', 1)[0] == '/anka-sdk.js':
            return m.group(0)
        return f'{attr}={quote}{url_prefix}{path.lstrip("/")}{quote}'
    html = re.sub(r'(src|href)=(["\'])(/[^"\']*)\2', _rewrite, html)
    return HTMLResponse(html, headers={'Cache-Control': 'no-cache'})


app.mount('/plugins', CompressedStaticFiles(directory=settings.APP_PLUGINS_DIR),
          name='plugins')

# M17.10：SW 入口文件禁用 HTTP 缓存（见 spa_fallback）
_NO_CACHE = {'Cache-Control': 'no-cache, no-store, must-revalidate'}


@app.get('/{full_path:path}', include_in_schema=False)
async def spa_fallback(full_path: str, request: Request):
    """SPA 深链回退：已构建文件直接返回，其余回 index.html"""
    if full_path.startswith('api/'):
        raise HTTPException(status_code=404,
                            detail={'error': 'not_found',
                                    'message': f'/api/{full_path[4:]} 不存在'})
    # M18：未登录的页面导航（无扩展名路径）直接 302 到登录页——
    # 连空壳都不加载；静态资源（含 sw.js/manifest/icons）保持公开
    if auth.current_user(request) is None and '.' not in full_path.rsplit('/', 1)[-1]:
        back = quote('/' + full_path if full_path else '/', safe='')
        return RedirectResponse(f'/login?redirect={back}', status_code=302)
    if _DIST.is_dir():
        if full_path:
            target = _DIST / full_path
            if target.is_file():
                # M17.10：入口三件套与 SW 运行时禁缓存——浏览器/CDN 缓存住
                # sw.js 就永远检测不到新版本；hash 资源（/assets/*）不受影响
                if (target.name in ('sw.js', 'index.html', 'manifest.webmanifest')
                        or target.name.startswith('workbox-')):
                    return static_file(target, request, cache_control=_NO_CACHE['Cache-Control'])
                return static_file(target, request)
        index = _DIST / 'index.html'
        if index.is_file():
            return static_file(index, request, cache_control=_NO_CACHE['Cache-Control'])
    return JSONResponse({
        'detail': '前端未构建：cd web && npm run build；开发态请用 vite dev（localhost:5173）',
    })


setup_logging()
log.info('[startup] 应用模块导入与路由注册完成，耗时=%.3fs',
         perf_counter() - _IMPORT_STARTED)
