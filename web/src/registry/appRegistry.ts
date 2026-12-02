/**
 * 运行时应用注册表（M7：App 自绘布局，内核不再保存工作栏组件）。
 * 系统插件与应用插件经同一个 uiCtx 注册，壳层只渲染 dock 与主窗口。
 */
import { computed, markRaw, reactive, type Component } from 'vue'
import * as LucideIcons from 'lucide-vue-next'
import type { RuntimePolicy } from '../runtime/contracts'

export interface AppMeta {
  id: string
  title: string
  icon: string | Component
  route: string
  order: number
  system: boolean
  inDock: boolean
  /** page 类全屏应用：壳层不渲染顶部栏、不预留 56px 空位 */
  fullscreen?: boolean
  component: Component
  runtime?: RuntimePolicy
  load?: () => Promise<void>
}

/** 用稳定色相区分使用默认图标的应用。 */
export function appHue(id: string): number {
  let h = 0
  for (const c of id) h = (h * 31 + c.charCodeAt(0)) % 360
  return h
}

const dockTileColors = new Map([
  ['settings', '#6a8bbc'],
  ['chat', '#5a99a4'],
  ['anka-jot', '#bd798a'],
  ['notes', '#7e9f8a'],
  ['explore', '#b58668'],
  ['anka-architecture-design', '#8b779f'],
  ['pomodoro-timer', '#b2776b'],
  ['anka-cicd', '#648795'],
  ['tetris', '#7d759e'],
  ['llm-workbench', '#96768b'],
])

export function appTileStyle(app: AppMeta) {
  const color = dockTileColors.get(app.id) ?? `hsl(${appHue(app.id)} 27% 50%)`
  return { '--dock-tile-color': color }
}

const apps = reactive<AppMeta[]>([])

function toPascal(icon: string): string {
  return icon
    .split('-')
    .map((s) => s.charAt(0).toUpperCase() + s.slice(1))
    .join('')
}

/** 是否为可用的 lucide 图标名：emoji（如 🍅）等自定义写法返回 false */
export function isLucideIconName(icon: string): boolean {
  return Object.prototype.hasOwnProperty.call(LucideIcons, toPascal(icon))
}

export function resolveIcon(icon: string | Component): Component {
  if (typeof icon !== 'string') return icon
  return (LucideIcons as unknown as Record<string, Component>)[toPascal(icon)] ?? LucideIcons.Package
}

const dockApps = computed(() =>
  apps.filter((a) => a.inDock).sort((a, b) => a.order - b.order),
)

/** 首个非系统 dock 应用（空系统时为 undefined → 显示空态） */
const firstUserApp = computed(() => dockApps.value.find((a) => !a.system))

function addApp(meta: AppMeta) {
  const normalized = { ...meta, component: markRaw(meta.component) }
  const i = apps.findIndex((a) => a.id === meta.id)
  if (i >= 0) apps.splice(i, 1, normalized)
  else apps.push(normalized)
}

function removeApp(id: string) {
  const i = apps.findIndex((a) => a.id === id)
  if (i >= 0) apps.splice(i, 1)
}

/** 覆盖已注册应用的图标：manifest 是唯一权威（见 PLUGIN-SPEC §2.1） */
function setIcon(id: string, icon: string | Component) {
  const app = apps.find((a) => a.id === id)
  if (app) app.icon = icon
}

export const registry = {
  apps,
  dockApps,
  firstUserApp,
  addApp,
  removeApp,
  setIcon,
  isLucideIconName,
  resolveIcon,
  /** M17.12：按 id 查找已注册应用（消除各调用方散落的 apps.find） */
  byId: (id: string) => apps.find((a) => a.id === id),
}
