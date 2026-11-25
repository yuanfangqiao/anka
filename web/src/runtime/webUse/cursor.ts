import { shallowRef } from 'vue'
import { requireForeground, settle, topPoint, type Surface } from './dom'
import type { Point } from './act'

export const agentCursor = shallowRef<Point>()
export const agentCursorHome = shallowRef<HTMLElement | null>(null)
export const arrivalLabel = shallowRef('')
export const agentAim = shallowRef<Point>()
export const agentEntry = shallowRef<Point & { key: number }>()
export const agentClick = shallowRef<(Point & { key: number })>()
let next: Point | undefined
let frame = 0
let pulseTimer = 0
let entryTimer = 0
let sequence = 0

function queuePosition(point: Point) {
  arrivalLabel.value = ''
  next = point
  if (frame) return
  frame = requestAnimationFrame(() => {
    agentCursor.value = next
    next = undefined
    frame = 0
  })
}

export function trackPointer(view: Surface, event: Pick<MouseEvent, 'clientX' | 'clientY'>) {
  queuePosition(topPoint(view, event.clientX, event.clientY))
}

function cancelPendingMove() {
  cancelAnimationFrame(frame)
  frame = 0
  next = undefined
}

/** Preview a moving target without changing the last confirmed cursor position. */
export async function aimCursor(locate: () => Point | undefined, signal: AbortSignal) {
  requireForeground(signal)
  let target = locate()
  if (!target || matchMedia('(prefers-reduced-motion: reduce)').matches) return target
  const home = agentCursorHome.value?.getBoundingClientRect()
  const from = agentCursor.value ?? (home ? { x: home.x, y: home.y } : target)
  const distance = Math.hypot(target.x - from.x, target.y - from.y)
  if (distance < 5) return target
  const duration = Math.min(420, 180 + distance * .36)
  const start = performance.now()
  try {
    agentAim.value = from
    for (;;) {
      await settle(signal)
      requireForeground(signal)
      target = locate()
      if (!target) return
      const t = (performance.now() - start) / duration
      if (t >= 1) return target
      const progress = 1 - (1 - t) ** 3
      agentAim.value = { x: from.x + (target.x - from.x) * progress, y: from.y + (target.y - from.y) * progress }
    }
  } finally {
    agentAim.value = undefined
  }
}

export function markEntry(point: Point, label = '') {
  arrivalLabel.value = label
  cancelPendingMove()
  clearCursorClick()
  agentCursor.value = point
  agentEntry.value = { ...point, key: ++sequence }
  entryTimer = window.setTimeout(() => { agentEntry.value = undefined }, 380)
}

export function clickCursor(point: Point) {
  arrivalLabel.value = ''
  cancelPendingMove()
  clearCursorClick()
  agentCursor.value = point
  agentClick.value = { ...point, key: ++sequence }
  pulseTimer = window.setTimeout(clearCursorClick, 340)
}

export function clearCursorClick() {
  window.clearTimeout(pulseTimer)
  window.clearTimeout(entryTimer)
  agentClick.value = undefined
  agentEntry.value = undefined
}

export function resetCursor() {
  arrivalLabel.value = ''
  cancelPendingMove()
  clearCursorClick()
  agentAim.value = undefined
  agentCursor.value = undefined
}
