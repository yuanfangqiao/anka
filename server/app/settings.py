"""服务端配置 —— 插件启用表（对应 cordis.yml）+ 端口/静态目录"""

import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

# Shell variables take precedence over the optional local development file.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / '.env', override=False)

# 插件启用表：key 为插件名，value 传给 apply(ctx, config)
# 书写顺序无所谓，Loader 按 inject/provide 拓扑排序
PLUGIN_CONFIG: dict = {
    'llm-runtime': {},
    'llm-echo': {
        'echo_prefix': '[ECHO]',
        'provider': 'echo',
    },
    'llm-openai': {},
    'tools-runtime': {},
    'tool-bash': {},
    'agent-loop': {},
    'llm-logger': {},
    'harness-tools': {},
    'web-use': {},
    'speech-input': {},
    'harness-guard': {},
    'session-log': {},
    'sync-store': {},
    'sync-hub': {},
    'rooms': {},
    'devices': {},
}

PLUGINS_PACKAGE = 'app.plugins'

HOST = os.environ.get('HOST', '0.0.0.0')
PORT = int(os.environ.get('PORT', '8000'))

# web/dist 相对 server/app/settings.py：parents[2] = 项目根
DIST_DIR = PROJECT_ROOT / 'web' / 'dist'


def _project_path(variable: str, default: Path) -> Path:
    path = Path(os.environ.get(variable) or default).expanduser()
    return (path if path.is_absolute() else PROJECT_ROOT / path).resolve()


DATA_DIR = _project_path('ANKA_DATA_DIR', PROJECT_ROOT / 'data')
SYSTEM_CONFIG_DIR = DATA_DIR / 'system' / 'config'
SYSTEM_DATABASES_DIR = DATA_DIR / 'system' / 'databases'
SYSTEM_STATE_DIR = DATA_DIR / 'system' / 'state'
SESSIONS_DIR = DATA_DIR / 'ai' / 'sessions'
ATTACHMENTS_DIR = DATA_DIR / 'ai' / 'attachments'
ROOM_PUBLIC_URL = os.environ.get('ANKA_PUBLIC_URL', '')


def app_data_dir(app_id: str) -> Path:
    """应用持久数据根；只解析路径，实际写入时再创建需要的子目录。"""
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]*', app_id):
        raise ValueError('无效应用 ID')
    return DATA_DIR / 'apps' / app_id


# App 插件模型（M6）
APP_PLUGINS_DIR = _project_path('ANKA_PLUGINS_DIR', PROJECT_ROOT / 'plugins')
SYSTEM_PLUGINS_DIR = PROJECT_ROOT / 'system-plugins'  # 系统插件标记（UI 静态捆入内核）
INSTALLED_FILE = SYSTEM_STATE_DIR / 'installed.json'  # 仅作旧安装记录导入来源
DEFAULT_INSTALLED = ['notes', 'explore']              # 首次运行的默认安装集

# 插件安装事件源（P1）：JSONL append-only + 快照，唯一事实来源
LEDGER_FILE = SYSTEM_STATE_DIR / 'ledger.jsonl'
LEDGER_SNAPSHOT = SYSTEM_STATE_DIR / 'ledger.snapshot.json'
PLUGIN_BACKUP_DIR = SYSTEM_STATE_DIR / 'plugin-backups'
LEDGER_COMPACT_EVERY = int(os.environ.get('ANKA_LEDGER_COMPACT_EVERY', '500'))
PACKAGE_DIR = PROJECT_ROOT / 'dist-packages'          # CLI pack 产物目录

# 插件前端管线（M9）
WEB_DIR = PROJECT_ROOT / 'web'
PLUGIN_DIST_DIR = PROJECT_ROOT / '.plugin-dist'       # 插件「安装时编译」产物缓存
# 开发标记：run_dev.py（非 --prod）置 AGENTOS_DEV=1 ——
# dev 下插件源码由 vite 中间件按需编译，不做安装时构建
AGENT_DEV = os.environ.get('AGENTOS_DEV', '') == '1'

# 壳层配置（M10.4，经 GET /api/config 下发给前端）
SHELL_CONFIG = {
    'mobile_dock_max': int(os.environ.get('MOBILE_DOCK_MAX', '5')),  # 手机 dock 最多可见应用数，超出横滑
}

# ─── OpenAI 兼容模型服务（M13）────────────────────────────
# 凭据 seam：Base URL / Key / 模型清单只写存储 + 脱敏视图 + 每次请求解析。
CREDENTIALS_FILE = SYSTEM_CONFIG_DIR / 'credentials.json'
USER_SETTINGS_FILE = SYSTEM_CONFIG_DIR / 'settings.json'

# ─── 多端同步（M16）────────────────────────────────────
# 单文件 SQLite（WAL）：快照 + op-log，支持追帧与回放
SYNC_DB = SYSTEM_DATABASES_DIR / 'agentos.db'
ROOMS_DB = SYSTEM_DATABASES_DIR / 'rooms.sqlite3'
SYNC_LOG_KEEP = 500          # op-log 保留条数，超出则压缩进快照
# 入站护栏：图片走独立上传接口，WS 只传引用（不做这条上线必炸）
SYNC_MAX_MSG = 256 * 1024    # 单条 WS 入站消息上限（字节）
SYNC_MAX_POINTS = 2000       # 单笔画点数上限

# 默认端点保持 TokenHub（开箱即用）；设置页可改成任意 OpenAI 兼容服务。
LEGACY_TOKENHUB_BASE_URL = 'https://api.lkeap.cloud.tencent.com/plan/v3'
DEFAULT_BASE_URL = (
    os.environ.get('AGENTOS_OPENAI_BASE_URL')
    or os.environ.get('AGENTOS_TOKENHUB_URL')
    or LEGACY_TOKENHUB_BASE_URL
)
TOKENHUB_BASE_URL = DEFAULT_BASE_URL  # 旧常量别名，避免外部脚本失效

# 内置模型清单只用于默认 TokenHub 端点；自定义端点通过 GET /models 拉取。
TOKENHUB_MODELS = [
    {'id': 'tc-code-latest', 'name': 'Auto'},
    {'id': 'deepseek-v4-flash-202605', 'name': 'DeepSeek-V4-Flash 正式版 原厂直供'},
    {'id': 'deepseek-v4-pro-202606', 'name': 'DeepSeek-V4-Pro 正式版 原厂直供'},
    {'id': 'minimax-m2.7', 'name': 'MiniMax-M2.7'},
    {'id': 'minimax-m3', 'name': 'MiniMax-M3'},
    {'id': 'glm-5', 'name': 'GLM-5'},
    {'id': 'glm-5.1', 'name': 'GLM-5.1'},
    {'id': 'glm-5.2', 'name': 'GLM-5.2'},
    {'id': 'glm-5.3', 'name': 'GLM-5.3'},
    {'id': 'glm-5.3-flash', 'name': 'GLM-5.3-Flash'},
    {'id': 'hy4-preview', 'name': 'Hy4 preview'},
    {'id': 'kimi-k2.7-code', 'name': 'Kimi K2.7 Code'},
    {'id': 'kimi-k3', 'name': 'Kimi K3'},
]

DEFAULT_MODEL = os.environ.get('AGENTOS_DEFAULT_MODEL', 'tc-code-latest')
_LEGACY_MODEL_IDS = {m['id'] for m in TOKENHUB_MODELS}


def _credentials() -> dict:
    try:
        data = json.loads(CREDENTIALS_FILE.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write_credentials(data: dict) -> None:
    CREDENTIALS_FILE.parent.mkdir(parents=True, exist_ok=True)
    CREDENTIALS_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def normalize_base_url(value: str) -> str:
    """校验并规整 OpenAI 兼容端点：只接受 http(s)，不带账号、查询或片段。"""
    url = str(value or '').strip().rstrip('/')
    if not url or len(url) > 2048:
        raise ValueError('Base URL 不能为空且不能超过 2048 字符')
    parts = urlsplit(url)
    if parts.scheme not in ('http', 'https') or not parts.hostname:
        raise ValueError('Base URL 必须是 http(s) 地址')
    if parts.username or parts.password:
        raise ValueError('Base URL 不能包含账号密码')
    if parts.query or parts.fragment:
        raise ValueError('Base URL 不能包含查询参数或片段')
    return url



def norm_base(value: str) -> str:
    try:
        return normalize_base_url(value)
    except ValueError:
        return ''

def tokenhub_base() -> str:
    return norm_base(LEGACY_TOKENHUB_BASE_URL)

def env_base() -> str | None:
    for name in ('AGENTOS_OPENAI_BASE_URL', 'AGENTOS_TOKENHUB_URL'):
        value = (os.environ.get(name) or '').strip()
        if value:
            return norm_base(value) or None
    return None

def env_key() -> str | None:
    for name in ('AGENTOS_OPENAI_KEY', 'AGENTOS_TOKENHUB_KEY'):
        value = (os.environ.get(name) or '').strip()
        if value:
            return value
    return None


def read_credentials() -> dict:
    """粗粒度读取（含完整 Key）；只在服务端内部使用，绝不直接回传。"""
    return _credentials()


def write_credentials(data: dict) -> None:
    _write_credentials(data)


# ─── 配置路径 ─────────────────────────────────────────────
PROVIDERS_FILE = SYSTEM_CONFIG_DIR / 'providers.json'


def load_user_settings() -> dict:
    try:
        data = json.loads(USER_SETTINGS_FILE.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_user_settings(data: dict) -> None:
    USER_SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    USER_SETTINGS_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


# ─── 兼容导出：模型服务实现已拆分，settings 继续提供同名入口 ──
from .model_meta import (  # noqa: E402
    CAPABILITIES, DEFAULT_PROVIDER_ID, MODALITIES, PROVIDER_SEP, clean_models,
    infer_caps, infer_modalities, infer_name, mask_key,
)
from .providers import (  # noqa: E402
    create_provider, default_provider_id, delete_provider, get_provider,
    list_providers, model_ref, provider_api_key, provider_view, split_ref,
    update_provider,
)
from .provider_models import (  # noqa: E402
    add_provider_model, mark_provider_failure, mark_provider_ok,
    remove_provider_model, set_provider_health, sync_provider_models,
    update_provider_model,
)
from .model_service import (  # noqa: E402
    clear_binding, get_api_key, get_base_url, get_default_model, get_models,
    list_bindings, masked_api_key, resolve_model_ref, set_api_key, set_binding,
    set_chat_model, set_provider,
)
