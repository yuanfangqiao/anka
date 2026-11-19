import type {
  TrajectoryAttachment, TrajectoryPayload, TrajectoryRawEvent,
} from '../system/chat/trajectory/types'

export interface Health {
  status: string
  plugins_total: number
  plugins_active: number
  /** M17.10：当前部署的前端构建号 / 后端构建号（PWA 版本巡检） */
  front_build?: string
  api_build?: string
}

export interface PluginInfo {
  name: string
  state: string
  inject: string[]
  provide: string[]
  is_service: boolean
  effects: number
  system?: boolean
  source?: 'infra' | 'app'
  has_ui?: boolean
  requires_restart?: boolean
  /** P2：page 类也进列表，便于展示版本与「加载更新」 */
  version?: string
  kind?: 'infra' | 'app' | 'page'
  requires_build?: boolean
}

export interface AvailablePlugin {
  id: string
  name: string
  version: string
  icon: string
  description: string
  errors: string[]
  kind?: 'infra' | 'app' | 'page'
  codes?: string[]
  /** 源码型插件：安装时现场构建（dist 不入库） */
  requires_build?: boolean
}

export interface InstallResult {
  name: string
  ok: boolean
  state: string
  requires_restart: boolean
  message?: string
}

export interface AppInfo {
  id: string
  title: string
  icon: string
  route: string
  entry: string
  /** 插件自带样式（.plugin-dist/<id>/index.css）；dev/page 类为空——样式随源码走 */
  style?: string
  dock_order: number
  has_sidebar: boolean
  kind?: 'app' | 'page'      // M11：page = 静态页 iframe 应用（无需 setup）
  version?: string
  runtime?: import('../runtime/contracts').RuntimePolicy
}

export interface PluginActionResult {
  name: string
  ok: boolean
  state: string
  cascaded: string[]
  message?: string
}

export interface ModelInfo {
  id: string
  name: string
}

export interface SettingsView {
  models: ModelInfo[]
  default_model: string
  base_url: string
  /** 接入协议；当前仅 OpenAI Chat Completions 兼容 */
  protocol?: string
  has_key: boolean
  api_key_masked?: string | null
  /** M17.12：首页应用 id（未设置时为 undefined/null） */
  home_app?: string | null
}


// ─── 模型服务 v2：多提供方 / 模型 / 能力绑定 ──────────────
export interface ProviderModel {
  id: string
  label?: string | null
  modalities: string[]
  caps: string[]
  context?: number | null
  enabled: boolean
  source: string
  adapter: string
}

export interface ProviderHealth {
  status: string
  message: string
  checked_at: string | null
  latency_ms: number | null
}

export interface Provider {
  id: string
  name: string
  base_url: string
  enabled: boolean
  preset: string
  protocol: string
  models: ProviderModel[]
  health: ProviderHealth
  has_key: boolean
  api_key_masked?: string | null
  managed_by_env: boolean
  created_at: number
}

export interface Binding {
  provider_id: string
  model_id: string
  provider_name: string
  model_label: string
  ref: string
  available: boolean
}

export interface CapabilityMeta {
  key: string
  title: string
  modality: 'text' | 'speech' | 'image' | '3d'
  hint: string
}

export interface ModelService {
  providers: Provider[]
  bindings: Record<string, Binding>
  capabilities: CapabilityMeta[]
}

export interface ProbeResult {
  ok: boolean
  message: string
  latency_ms?: number | null
  models: ProviderModel[]
  sample?: string | null
}

export interface ProviderPayload {
  name: string
  base_url: string
  api_key?: string
  preset?: string
  models?: { id: string; label?: string; modalities?: string[]; enabled?: boolean }[]
}

export interface ConnectionTest {
  ok: boolean
  model?: string
  sample?: string
  error?: string
}

// M15：多会话（由 append-only 会话日志投影）
export interface ToolCard {
  name: string
  id?: string
  args: Record<string, unknown>
  result: string
  trace?: {
    app?: string
    action?: string
    target?: string
    source?: string
    code?: string
    status: string
    elapsed_ms: number
    model: string
    expected?: string
    changed_pixels?: number
    strokes?: number
  }
}

export interface SessionSummary {
  id: string
  title: string
  updated_at: number
  count: number
}

export interface SessionMessage {
  role: string
  text: string
  tools: ToolCard[]
  images?: string[]          // M17.9：用户消息附带的图片（API URL / 旧 data URL）
  attachments?: TrajectoryAttachment[]  // 图片元数据（名称、类型、大小、尺寸）
  reasoning?: string         // M19：该轮模型的思考链（DeepSeek harness 式折叠展示）
  reasoning_ms?: number      // 思考耗时（毫秒），无则前端按块内计时兜底
}

export interface SessionDetail {
  id: string
  title: string
  messages: SessionMessage[]
}

// M17：对话 run（服务端常驻执行，断连不取消，可重放续传）
export interface ChatStarted {
  run_id: string
  session_id: string
}

export interface RunInfo {
  id: string
  session_id: string
  preview: string
  model: string
  active: boolean
  created_at: number
}

export class ApiError extends Error {
  constructor(
    message: string,
    public status = 0,
  ) {
    super(message)
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(path, {
      headers: { 'Content-Type': 'application/json' },
      ...init,
    })
  } catch (e) {
    console.error('api network error', e)
    throw new ApiError('无法连接后端（M2 后可用）', 0)
  }
  if (!res.ok) {
    // 401 属「会话失效/未登录」的正常探测结果，不作为错误噪音
    if (res.status !== 401) console.error('api http error', res.status)
    // 优先透出后端 detail.message（插件业务校验信息）
    let detail = ''
    try {
      const body = await res.json()
      detail = typeof body?.detail === 'string' ? body.detail : body?.detail?.message ?? ''
    } catch { /* 非 JSON 响应 */ }
    // M18：会话失效统一落登录页（跳过 auth 接口与登录页自身，防重定向循环）
    if (res.status === 401 && !path.startsWith('/api/auth/')
        && location.pathname !== '/login') {
      const redirect = encodeURIComponent(location.pathname + location.search)
      location.assign(`/login?redirect=${redirect}`)
    }
    throw new ApiError(detail || `请求失败（HTTP ${res.status}）`, res.status)
  }
  return (await res.json()) as T
}

export const api = {
  // M18：鉴权（me 始终 200，username=null 表示未登录）
  me: () => request<{ username: string | null }>('/api/auth/me'),
  login: (username: string, password: string) =>
    request<{ username: string }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  logout: () => request<{ ok: boolean }>('/api/auth/logout', { method: 'POST' }),

  health: () => request<Health>('/api/health'),
  // 壳层配置（内核所有，如 mobile_dock_max）
  config: () => request<Record<string, number>>('/api/config'),
  plugins: () => request<PluginInfo[]>('/api/plugins'),
  enablePlugin: (name: string) =>
    request<PluginActionResult>(`/api/plugins/${encodeURIComponent(name)}/enable`, { method: 'POST' }),
  disablePlugin: (name: string) =>
    request<PluginActionResult>(`/api/plugins/${encodeURIComponent(name)}/disable`, { method: 'POST' }),
  // M6：App 插件
  availablePlugins: () => request<AvailablePlugin[]>('/api/plugins/available', { cache: 'no-store' }),
  installPlugin: (name: string) =>
    request<InstallResult>(`/api/plugins/${encodeURIComponent(name)}/install`, { method: 'POST' }),
  installGitPlugin: (url: string) =>
    request<InstallResult>('/api/plugins/install-git', { method: 'POST', body: JSON.stringify({ url }) }),
  uninstallPlugin: (name: string) =>
    request<PluginActionResult>(`/api/plugins/${encodeURIComponent(name)}/uninstall`, { method: 'POST' }),
  /** 源码型 page 插件：拉取源码后点「加载更新」重跑 build.steps（dist 不入库） */
  buildPlugin: (name: string) =>
    request<PluginActionResult>(`/api/plugins/${encodeURIComponent(name)}/build`, { method: 'POST' }),
  apps: () => request<AppInfo[]>('/api/apps'),
  getAppState: (id: string) =>
    request<Record<string, unknown>>(`/api/apps/${encodeURIComponent(id)}/state`),
  callApp: (id: string, method: string, args: Record<string, unknown> = {}, options?: { signal?: AbortSignal }) =>
    request<{ ok: boolean; result: unknown }>(`/api/apps/${encodeURIComponent(id)}/call`, {
      method: 'POST',
      body: JSON.stringify({ method, args }),
      signal: options?.signal,
    }),
  // M13：OpenAI 兼容模型服务
  settings: () => request<SettingsView>('/api/settings'),
  saveSettings: (payload: {
    api_key?: string
    base_url?: string
    models?: ModelInfo[]
    default_model?: string
    home_app?: string
  }) =>
    request<SettingsView>('/api/settings', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  /** 拉取 {base_url}/models 并缓存；可带未保存的 base_url / api_key */
  fetchModels: (payload: { base_url?: string; api_key?: string } = {}) =>
    request<SettingsView>('/api/settings/models', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  testConnection: (payload: {
    base_url?: string
    api_key?: string
    default_model?: string
  } = {}) =>
    request<ConnectionTest>('/api/settings/test', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // M23：模型服务 v2（多提供方 / 模型 / 能力绑定）
  modelService: () => request<ModelService>('/api/model-service'),
  transcribe: (audio: Blob, signal: AbortSignal) =>
    request<{ text: string }>('/api/model-service/transcribe', {
      method: 'POST', headers: { 'Content-Type': audio.type }, body: audio, signal,
    }),
  probeProvider: (payload: { base_url: string; api_key?: string; model?: string }) =>
    request<ProbeResult>('/api/model-service/probe', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  createProvider: (payload: ProviderPayload) =>
    request<Provider>('/api/model-service/providers', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateProvider: (id: string, payload: {
    name?: string
    base_url?: string
    api_key?: string
    enabled?: boolean
  }) =>
    request<Provider>(`/api/model-service/providers/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteProvider: (id: string, force = false) =>
    request<{ removed: string; unbound: string[] }>(
      `/api/model-service/providers/${encodeURIComponent(id)}?force=${force ? 'true' : 'false'}`,
      { method: 'DELETE' },
    ),
  testProvider: (id: string, model?: string) =>
    request<{ ok: boolean; message: string; latency_ms?: number | null; model?: string; status: string }>(
      `/api/model-service/providers/${encodeURIComponent(id)}/test`,
      { method: 'POST', body: JSON.stringify({ model }) },
    ),
  syncProviderModels: (id: string) =>
    request<Provider>(`/api/model-service/providers/${encodeURIComponent(id)}/models/sync`, {
      method: 'POST',
    }),
  addProviderModel: (id: string, payload: { id: string; label?: string; modalities?: string[] }) =>
    request<Provider>(`/api/model-service/providers/${encodeURIComponent(id)}/models`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateProviderModel: (id: string, modelId: string, payload: {
    enabled?: boolean
    label?: string
    modalities?: string[]
  }) =>
    request<Provider>(
      `/api/model-service/providers/${encodeURIComponent(id)}/models/${encodeURIComponent(modelId)}`,
      { method: 'PATCH', body: JSON.stringify(payload) },
    ),
  deleteProviderModel: (id: string, modelId: string) =>
    request<{ provider: Provider; unbound: string[] }>(
      `/api/model-service/providers/${encodeURIComponent(id)}/models/${encodeURIComponent(modelId)}`,
      { method: 'DELETE' },
    ),
  bindCapability: (capability: string, providerId: string, modelId: string) =>
    request<ModelService>(`/api/model-service/bindings/${encodeURIComponent(capability)}`, {
      method: 'PUT',
      body: JSON.stringify({ provider_id: providerId, model_id: modelId }),
    }),
  unbindCapability: (capability: string) =>
    request<ModelService>(`/api/model-service/bindings/${encodeURIComponent(capability)}`, {
      method: 'DELETE',
    }),

  // M15：会话管理
  sessions: () => request<SessionSummary[]>('/api/sessions'),
  sessionMessages: (id: string) =>
    request<SessionDetail>(`/api/sessions/${encodeURIComponent(id)}`),
  sessionTrajectory: (id: string) =>
    request<TrajectoryPayload>(`/api/sessions/${encodeURIComponent(id)}/trajectory`),
  sessionTrajectoryRaw: (id: string, index: number) =>
    request<TrajectoryRawEvent>(
      `/api/sessions/${encodeURIComponent(id)}/trajectory/raw/${encodeURIComponent(String(index))}`),
  deleteSession: (id: string) =>
    request<{ ok: boolean }>(`/api/sessions/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    }),
  // M17：对话 run（启动与事件流分离；断连不取消，stop 才终止）
  startChat: (payload: {
    message: string
    model?: string
    session_id?: string
    images?: string[]
    web_client_id?: string
  }) =>
    request<ChatStarted>('/api/chat', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  runs: () => request<RunInfo[]>('/api/runs'),
  stopRun: (id: string) =>
    request<{ ok: boolean }>(`/api/runs/${encodeURIComponent(id)}/stop`, {
      method: 'POST',
    }),
}
