"""Pydantic 视图模型 —— 与前端 services/api.ts 的契约"""

from pydantic import BaseModel, Field


class Health(BaseModel):
    status: str
    plugins_total: int
    plugins_active: int
    # M17.10 新增（只增不改，向后兼容）：PWA 版本巡检
    front_build: str | None = None   # 当前伺服的前端构建号（dist/version.json）
    api_build: str | None = None     # 后端自身构建号（git sha）


class PluginInfo(BaseModel):
    name: str
    state: str            # PENDING/LOADING/ACTIVE/FAILED/DISPOSED/UNLOADING
    inject: list[str]
    provide: list[str]
    is_service: bool
    effects: int
    # M6 新增（只增不改，向后兼容）
    system: bool = False          # 系统插件（可禁用不可卸载）
    source: str = 'infra'         # infra | app（system 插件不走 cordis，不进本列表）
    has_ui: bool = False
    requires_restart: bool = False
    # P2 新增（只增不改）：page 类也进列表，便于展示版本与「加载更新」
    version: str = ''
    kind: str = 'app'             # infra | app | page
    requires_build: bool = False  # 声明了 build.steps（安装/更新时现场构建）


class AvailablePlugin(BaseModel):
    """可安装：扫描 plugins/ 目录发现但尚未安装"""
    id: str
    name: str
    version: str
    icon: str
    description: str = ''
    errors: list[str] = []
    # P1 新增（只增不改）：manifest v2 视图
    kind: str = 'app'             # infra | app | page
    codes: list[str] = []         # 稳定错误码，与 errors 一一对应
    requires_build: bool = False  # manifest 声明了 build.steps


class InstallResult(BaseModel):
    name: str
    ok: bool
    state: str = ''
    requires_restart: bool = False
    message: str | None = None
    code: str | None = None       # P1：稳定错误码（E_*），成功时为 None


class GitInstallRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)


class AppInfo(BaseModel):
    """GET /api/apps —— 前端宿主加载清单（仅已安装的 app 插件）"""
    id: str
    title: str
    icon: str
    route: str
    entry: str                      # app: 编译产物/源码入口；page: 静态页入口
    style: str = ''                 # app: 插件自带样式 /plugin-dist/<id>/index.css；page/dev: ''
    dock_order: int
    has_sidebar: bool
    kind: str = 'app'               # M11：app（setup(uiCtx)）| page（iframe 静态页）
    version: str = ''
    runtime: dict = {}


class AppCallRequest(BaseModel):
    method: str
    args: dict = {}


class PluginActionResult(BaseModel):
    name: str
    ok: bool
    state: str
    cascaded: list[str] = []
    message: str | None = None


class ChatRequest(BaseModel):
    message: str
    model: str = 'default'
    max_turns: int | None = None      # 未指定时由对话模式决定默认轮数
    session_id: str | None = None     # M15：多会话（缺省则新建）
    images: list[str] = []            # M17.9：随消息发送的图片（data URL，支持多张，vision）
    web_client_id: str | None = None  # 显式网页操作模式；只能绑定此用户的在线窗口


class ChatStarted(BaseModel):
    """POST /api/chat 的响应（M17）：run 已启动，事件走 /api/runs/{id}/stream"""
    run_id: str
    session_id: str


class RunInfo(BaseModel):
    """GET /api/runs —— run 摘要（活动 run 可供页面刷新后重挂）"""
    id: str
    session_id: str
    preview: str
    model: str
    active: bool
    created_at: float


class SessionSummary(BaseModel):
    """GET /api/sessions —— 会话摘要"""
    id: str
    title: str
    updated_at: float
    count: int = 0


class ChatMessage(BaseModel):
    """会话历史气泡（user/assistant + 工具卡）"""
    role: str
    text: str = ''
    tools: list[dict] = []
    images: list[str] = []            # M17.9：用户消息附带的图片（API URL / 旧 data URL）
    attachments: list[dict] = []      # 图片元数据（名称、类型、大小、尺寸）


class SessionDetail(BaseModel):
    id: str
    title: str
    messages: list[ChatMessage]


class ModelInfo(BaseModel):
    """OpenAI 兼容模型清单项（M13）"""
    id: str
    name: str


class SettingsPayload(BaseModel):
    """POST /api/settings —— 写入：api_key / base_url / models / default_model / home_app"""
    api_key: str | None = Field(default=None, max_length=8192)
    base_url: str | None = Field(default=None, max_length=2048)
    models: list[ModelInfo] | None = None
    default_model: str | None = Field(default=None, max_length=160)
    # M17.12：首页应用 id；'' = 清除偏好（跟随默认）
    home_app: str | None = None


class SettingsView(BaseModel):
    """GET /api/settings —— 脱敏视图（绝不回传完整 Key）"""
    models: list[ModelInfo]
    default_model: str
    base_url: str
    protocol: str = 'openai'
    has_key: bool
    api_key_masked: str | None = None
    # M17.12：首页应用 id（未设置时为 None）
    home_app: str | None = None


class ErrorBody(BaseModel):
    error: str
    message: str


# ─── 模型服务 v2：多提供方 / 模型 / 能力绑定 ──────────────

class ProviderModel(BaseModel):
    id: str
    label: str | None = None
    modalities: list[str] = []
    caps: list[str] = []
    context: int | None = None
    enabled: bool = True
    source: str = 'remote'
    adapter: str = 'openai'


class ProviderHealth(BaseModel):
    status: str = 'unverified'
    message: str = ''
    checked_at: str | None = None
    latency_ms: int | None = None


class ProviderView(BaseModel):
    id: str
    name: str
    base_url: str
    enabled: bool
    preset: str = ''
    protocol: str = 'openai'
    models: list[ProviderModel]
    health: ProviderHealth
    has_key: bool
    api_key_masked: str | None = None
    managed_by_env: bool = False
    created_at: float = 0


class BindingView(BaseModel):
    provider_id: str
    model_id: str
    provider_name: str = ''
    model_label: str = ''
    ref: str
    available: bool = True


class ModelServiceView(BaseModel):
    providers: list[ProviderView]
    bindings: dict[str, BindingView]
    capabilities: list[dict]


class ProviderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    base_url: str = Field(max_length=2048)
    api_key: str | None = Field(default=None, max_length=8192)
    preset: str | None = Field(default=None, max_length=40)
    models: list[ProviderModel] | None = None


class ProviderUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=60)
    base_url: str | None = Field(default=None, max_length=2048)
    api_key: str | None = Field(default=None, max_length=8192)
    enabled: bool | None = None


class ProviderTestPayload(BaseModel):
    model: str | None = Field(default=None, max_length=200)


class ProbePayload(BaseModel):
    base_url: str = Field(max_length=2048)
    api_key: str | None = Field(default=None, max_length=8192)
    model: str | None = Field(default=None, max_length=200)


class ProbeResult(BaseModel):
    ok: bool
    message: str = ''
    latency_ms: int | None = None
    models: list[ProviderModel] = []
    sample: str | None = None


class ManualModelPayload(BaseModel):
    id: str = Field(min_length=1, max_length=160)
    label: str | None = Field(default=None, max_length=160)
    modalities: list[str] | None = None


class ModelUpdatePayload(BaseModel):
    enabled: bool | None = None
    label: str | None = Field(default=None, max_length=160)
    modalities: list[str] | None = None


class BindingPayload(BaseModel):
    provider_id: str = Field(min_length=1, max_length=64)
    model_id: str = Field(min_length=1, max_length=160)
