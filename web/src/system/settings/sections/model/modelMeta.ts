/**
 * 模型服务 v2 展示元数据：模态、健康状态、模型 → 能力映射。
 * 只放纯函数与常量，便于各子组件共用，避免逻辑散落。
 */
import type { Provider, ProviderHealth, ProviderModel } from '../../../../services/api'

export type Modality = 'text' | 'speech' | 'image' | '3d'

export const MODALITY_ORDER: Modality[] = ['text', 'speech', 'image', '3d']

export const MODALITY_LABEL: Record<Modality, string> = {
  text: '文本',
  speech: '语音',
  image: '图像',
  '3d': '3D',
}

/** 模态色：与 tokens 的主色/青/琥珀/紫对齐 */
export const MODALITY_CLASS: Record<Modality, { chip: string; tile: string }> = {
  text: { chip: 'bg-brand/10 text-brand', tile: 'bg-brand/10 text-brand' },
  speech: { chip: 'bg-brand-cyan/15 text-brand-cyan', tile: 'bg-brand-cyan/15 text-brand-cyan' },
  image: { chip: 'bg-warn/15 text-warn', tile: 'bg-warn/15 text-warn' },
  '3d': { chip: 'bg-[#8b5cf6]/15 text-[#8b5cf6]', tile: 'bg-[#8b5cf6]/15 text-[#8b5cf6]' },
}

const PALETTE = ['#4d6bfe', '#ff5a3c', '#0fb5b2', '#8b5cf6', '#d9931b', '#10a37f']
const PRESET_COLORS: Record<string, string> = {
  deepseek: '#4d6bfe',
  minimax: '#ff5a3c',
  hunyuan: '#0052d9',
  openai: '#10a37f',
  ollama: '#4b5563',
}
const NAME_COLORS: [RegExp, string][] = [
  [/deepseek/i, '#4d6bfe'],
  [/minimax/i, '#ff5a3c'],
  [/混元|hunyuan/i, '#0052d9'],
  [/openai/i, '#10a37f'],
  [/ollama|本地/i, '#4b5563'],
]

/** 提供方圆标颜色：预设优先，其次按 id 稳定取色，避免每次渲染跳色 */
export function providerColor(provider: { id: string; preset?: string; name?: string }): string {
  const preset = (provider.preset || '').toLowerCase()
  if (PRESET_COLORS[preset]) return PRESET_COLORS[preset]
  for (const [pattern, color] of NAME_COLORS) {
    if (pattern.test(provider.name || '')) return color
  }
  let hash = 0
  for (const char of provider.id || '') hash = (hash * 31 + char.charCodeAt(0)) % 997
  return PALETTE[hash % PALETTE.length]
}

export function providerInitial(name: string): string {
  const text = (name || '').trim()
  if (!text) return '?'
  const latin = text.match(/[A-Za-z0-9]/)
  if (latin) return latin[0].toUpperCase()
  return text.slice(0, 1)
}

export interface HealthMeta {
  label: string
  cls: string
  dot: string
}

const HEALTH: Record<string, HealthMeta> = {
  ok: { label: '已连接', cls: 'bg-ok/15 text-ok', dot: 'bg-ok' },
  unverified: { label: '待验证', cls: 'bg-warn/15 text-warn', dot: 'bg-warn' },
  auth: { label: '认证失败', cls: 'bg-err/15 text-err', dot: 'bg-err' },
  endpoint: { label: '端点不可达', cls: 'bg-err/15 text-err', dot: 'bg-err' },
  rate_limited: { label: '限流', cls: 'bg-warn/15 text-warn', dot: 'bg-warn' },
  error: { label: '连接失败', cls: 'bg-err/15 text-err', dot: 'bg-err' },
  disabled: { label: '已停用', cls: 'bg-bg-2 text-ink-2', dot: 'bg-ink-2' },
}

export function healthMeta(provider: Provider): HealthMeta {
  if (!provider.enabled) return HEALTH.disabled
  if (!provider.has_key && provider.health.status === 'unverified') {
    return { label: '未配置 Key', cls: 'bg-bg-2 text-ink-2', dot: 'bg-ink-2' }
  }
  return HEALTH[provider.health?.status] ?? HEALTH.unverified
}

export function healthDetail(health: ProviderHealth): string {
  if (health.latency_ms != null) return `${health.latency_ms} ms`
  if (health.status === 'ok') return '已验证'
  if (health.checked_at) return '上次检查失败'
  return '尚未检查'
}

/** 可用模型：启用提供方下的启用模型 */
export function availableModels(providers: Provider[]): { provider: Provider; model: ProviderModel }[] {
  return providers
    .filter((p) => p.enabled)
    .flatMap((provider) => provider.models.filter((m) => m.enabled).map((model) => ({ provider, model })))
}

export function modelsByModality(providers: Provider[], modality: Modality) {
  return availableModels(providers).filter(({ model }) => model.modalities.includes(modality))
}

/** 模型在界面上的"主能力"：用于"设为××默认"和默认标记 */
export function primaryCapability(model: ProviderModel): string {
  const mods = model.modalities ?? []
  const caps = model.caps ?? []
  if (mods.includes('3d')) return '3d_gen'
  if (mods.includes('speech')) return caps.includes('asr') ? 'asr' : 'tts'
  if (mods.includes('image') && !mods.includes('text')) return 'image_gen'
  if (mods.includes('image')) return 'vision'
  if (caps.includes('embedding') || /embed/i.test(model.id)) return 'embedding'
  return 'chat'
}

export function fmtTime(iso: string | null | undefined): string {
  if (!iso) return ''
  const ts = Date.parse(iso)
  if (!Number.isFinite(ts)) return ''
  const diff = Date.now() - ts
  if (diff < 60_000) return '刚刚'
  if (diff < 3_600_000) return `${Math.floor(diff / 60_000)} 分钟前`
  if (diff < 86_400_000) return `${Math.floor(diff / 3_600_000)} 小时前`
  return new Date(ts).toLocaleDateString('zh-CN', { month: 'numeric', day: 'numeric' })
}

export function modelCounts(provider: Provider): { modality: Modality; count: number }[] {
  const counts = new Map<Modality, number>()
  for (const model of provider.models) {
    if (!model.enabled) continue
    for (const modality of model.modalities) {
      counts.set(modality as Modality, (counts.get(modality as Modality) ?? 0) + 1)
    }
  }
  return MODALITY_ORDER.filter((m) => counts.has(m)).map((m) => ({ modality: m, count: counts.get(m)! }))
}

export function modalityLabel(value: string): string {
  return MODALITY_LABEL[value as Modality] ?? value
}

export function modalityChip(value: string): string {
  return MODALITY_CLASS[value as Modality]?.chip ?? 'bg-bg-2 text-ink-2'
}

export const CAP_LABEL: Record<string, string> = {
  stream: '流式',
  tools: '工具调用',
  reasoning: '推理',
  vision: '视觉',
  tts: '语音合成',
  asr: '语音识别',
  image_gen: '文生图',
  '3d_gen': '3D 生成',
  embedding: '嵌入',
}

export function capLabel(cap: string): string {
  return CAP_LABEL[cap] ?? cap
}
