
import { computed, onBeforeUnmount, onMounted, ref, watch, type Ref } from 'vue'
import { useRoute } from 'vue-router'
import { appTileStyle, registry, type AppMeta } from '../../registry/appRegistry'
import { shellConfig } from '../../composables/useShellSync'
import { useAppNavigation } from '../../services/navigation'

import { useDockMenu } from './useDockMenu'
import { useToast } from '../../composables/useToast'
import { detectPlatform } from '../../system/useInstallPrompt'

const MOBILE_DOCK_ORDER = ['settings', 'chat', 'anka-jot', 'notes']

// 基准图标仍为 36px；电脑缩放后为 24px，图标净间距 8px、两侧留白 10px。
const desktopSpacing = { icon: 36, gap: 12, padding: 15, border: 2 }

export function useDock(props: { readonly desktop?: boolean; readonly reservedWidth?: number }, minimized: Ref<boolean>) {


const route = useRoute()
const menu = useDockMenu()
const { warn } = useToast()
const navigation = useAppNavigation()
const { apps, dockApps, resolveIcon } = registry
// iPad 使用桌面布局，但继续沿用触屏端的原始尺寸与间距。
const computerDock = computed(() => Boolean(props.desktop) && detectPlatform() === 'desktop')
const dockScale = computed(() => computerDock.value ? 2 / 3 : 1)

const mobileShortcuts = computed(() => {
  const limit = Math.max(1, Math.min(4, shellConfig.value.mobile_dock_max ?? 4))
  const preferred = MOBILE_DOCK_ORDER.flatMap(id => dockApps.value.filter(app => app.id === id))
  const remaining = dockApps.value.filter(app => !MOBILE_DOCK_ORDER.includes(app.id))
  return [...preferred, ...remaining].slice(0, limit)
})

// ---- 每页容量：桌面完全按浏览器宽度测算，尽可能多展示 ---------------------------
// 宽度与容量都按同一套间距计算，电脑放宽留白；iPad 保留原来的 42px 槽位。
// 92% 视口宽、1000px 为缩放前的上限，少量应用时胶囊随内容收紧。
const MAX_DOCK_W = 1000
const winWidth = ref(window.innerWidth)
function onResize() {
  winWidth.value = window.innerWidth
}

onMounted(() => {
  window.addEventListener('resize', onResize, { passive: true })
})

const scroller = ref<HTMLElement | null>(null)
const maxWidthPx = computed(() => Math.min(
  Math.round(winWidth.value * 0.92), MAX_DOCK_W,
  Math.floor((winWidth.value - (props.reservedWidth ?? 0) - 24) / dockScale.value),
))
const capacity = computed(() =>
  Math.max(3, Math.floor(computerDock.value
    ? (maxWidthPx.value - desktopSpacing.padding * 2 - desktopSpacing.border + desktopSpacing.gap)
      / (desktopSpacing.icon + desktopSpacing.gap)
    : (maxWidthPx.value - 24) / 42)),
)

// 胶囊宽度必须显式计算：内容层全部 absolute inset-0（高度过渡交叉淡化），
// max-content 会塌缩成 0（只剩 2px 边框），图标从中心点向右溢出渲染。
// 非分页电脑态使用实际图标、间距、内边距与边框求和，避免两端裁切。
const pillWidth = computed(() => {
  if (expanded.value || paged.value) return `${maxWidthPx.value}px`
  if (computerDock.value) {
    const count = dockApps.value.length
    return `${count * desktopSpacing.icon + Math.max(0, count - 1) * desktopSpacing.gap
      + desktopSpacing.padding * 2 + desktopSpacing.border}px`
  }
  return `${dockApps.value.length * 42 + 14}px`
})

// ---- dock 分页（横滑） -----------------------------------------------------
const paged = computed(() => dockApps.value.length > capacity.value)
const pages = computed<AppMeta[][]>(() => {
  const out: AppMeta[][] = []
  for (let i = 0; i < dockApps.value.length; i += capacity.value) {
    out.push(dockApps.value.slice(i, i + capacity.value))
  }
  return out
})
const pageCount = computed(() => pages.value.length)

const pageIndex = ref(0)
watch(pageCount, () => {
  pageIndex.value = 0
  scroller.value?.scrollTo({ left: 0 })
})

function onScroll() {
  const el = scroller.value
  if (!el?.clientWidth) return
  pageIndex.value = Math.round(el.scrollLeft / el.clientWidth)
}
function goPage(i: number) {
  const el = scroller.value
  el?.scrollTo({ left: i * el.clientWidth, behavior: 'smooth' })
}

function isActive(path: string) {
  return registry.byId(route.meta.appId as string)?.route === path
}
function open(app: AppMeta) {
  if (menu.consumeLongPress(app.id)) return
  if (!props.desktop) expanded.value = false
  void navigation.switchApp(app.id).catch(error => warn(String(error.message ?? error)))
}

// ---- 全部应用：移动端独立抽屉，桌面端半屏分页 -------------------------------
const expanded = ref(false)
const unregisterBack = navigation.registerOverlay({
  canGoBack: () => expanded.value,
  back: () => { expanded.value = false },
})
// 收窄态：dock 缩成一根 iOS 式白线（下滑手势或点底边触发，点白线/空白恢复）
watch(() => dockApps.value.length, count => { if (!count) minimized.value = false })
const allApps = computed(() => [...apps].sort((a, b) => a.order - b.order))
const mobileDrawerApps = computed(() => {
  const shortcuts = new Set(mobileShortcuts.value.map(app => app.id))
  return allApps.value.filter(app => !shortcuts.has(app.id))
})
watch(() => props.desktop, () => {
  expanded.value = false
  minimized.value = false
})
const expandedHeight = computed(() => Math.min(Math.round(window.innerHeight * 0.5), 520))
const gridCols = computed(() => (props.desktop ? 6 : 5))

// 每页行数由半屏高度推导（行高 ≈ 瓷贴48 + 名称14 + 间距20 = 82，把手+内边距 ≈ 40）
const gridRows = computed(() => Math.max(2, Math.floor((expandedHeight.value - 40) / 82)))
const gridPages = computed<AppMeta[][]>(() => {
  const per = gridRows.value * gridCols.value
  const out: AppMeta[][] = []
  for (let i = 0; i < allApps.value.length; i += per) {
    out.push(allApps.value.slice(i, i + per))
  }
  return out
})
const gridPageCount = computed(() => gridPages.value.length)

const gridScroller = ref<HTMLElement | null>(null)
const gridPageIndex = ref(0)
watch(gridPageCount, () => {
  gridPageIndex.value = 0
  gridScroller.value?.scrollTo({ top: 0 })
})

function onGridScroll() {
  const el = gridScroller.value
  if (!el?.clientHeight) return
  gridPageIndex.value = Math.round(el.scrollTop / el.clientHeight)
}
function goGridPage(i: number) {
  const el = gridScroller.value
  el?.scrollTo({ top: i * el.clientHeight, behavior: 'smooth' })
}

function openFromGrid(app: AppMeta) {
  if (menu.consumeLongPress(app.id)) return
  void navigation.switchApp(app.id).catch(error => warn(String(error.message ?? error)))
  expanded.value = false
}

function minimize() {
  expanded.value = false
  minimized.value = true
}

// 交互（桌面）：顶轨点圆点 = 跳页、点空白 = 展开；点胶囊左右 22% 空白 = 翻页
function onTrackClick(e: MouseEvent) {
  if ((e.target as HTMLElement).closest('button')) return
  expanded.value = true
}
function onNavClick(e: MouseEvent) {
  if (expanded.value || !paged.value) return
  const t = e.target as HTMLElement
  if (t.closest('button')) return
  const el = e.currentTarget as HTMLElement
  const bounds = el.getBoundingClientRect()
  const x = e.clientX - bounds.left
  if (x < bounds.width * 0.22 && pageIndex.value > 0) goPage(pageIndex.value - 1)
  else if (x > bounds.width * 0.78 && pageIndex.value < pageCount.value - 1) {
    goPage(pageIndex.value + 1)
  }
}

// 单次触摸只切换一档。抽屉内容区的竖向滚动留给应用列表。
let touchStart: { x: number; y: number } | undefined
function gestureStart(event: TouchEvent) {
  const touch = event.touches[0]
  touchStart = event.touches.length === 1 ? { x: touch.clientX, y: touch.clientY } : undefined
}
function verticalSwipe(event: TouchEvent) {
  if (!touchStart || event.touches.length !== 1) return 0
  const touch = event.touches[0]
  const dy = touch.clientY - touchStart.y
  if (Math.abs(dy) < 28 || Math.abs(dy) < Math.abs(touch.clientX - touchStart.x) * 1.2) return 0
  touchStart = undefined
  return dy
}
function gestureMove(event: TouchEvent) {
  if (expanded.value) return
  const dy = verticalSwipe(event)
  if (minimized.value) {
    if (dy < 0) minimized.value = false
  } else if (dy < 0) {
    expanded.value = true
  } else if (dy > 0) {
    minimize()
  }
}
function headerGestureMove(event: TouchEvent) {
  if (expanded.value && verticalSwipe(event) > 0) expanded.value = false
}

function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape') expanded.value = false
}
watch(expanded, (v) => {
  document.documentElement.style.overflow = v ? 'hidden' : ''
  if (v) window.addEventListener('keydown', onKey)
  else window.removeEventListener('keydown', onKey)
})
onBeforeUnmount(() => {
  unregisterBack()
  document.documentElement.style.overflow = ''
  window.removeEventListener('keydown', onKey)
  window.removeEventListener('resize', onResize)
})

return { computerDock, dockScale, desktopSpacing, apps, dockApps, resolveIcon, appTileStyle, mobileShortcuts, mobileDrawerApps, maxWidthPx, capacity, pillWidth, paged, pages, pageCount, scroller, pageIndex, onScroll, goPage, isActive, open, expanded, minimized, allApps, expandedHeight, gridCols, gridRows, gridPages, gridPageCount, gridScroller, gridPageIndex, onGridScroll, goGridPage, openFromGrid, minimize, onTrackClick, onNavClick, gestureStart, gestureMove, headerGestureMove, menu }
}
