import { shallowRef } from 'vue'
import { topPoint, type Surface } from './dom'
import type { Point } from './act'

export const agentCursor = shallowRef<Point>()
export const agentClick = shallowRef<(Point & { key: number })>()
let next: Point | undefined
let frame = 0
let pulseTimer = 0
let sequence = 0

function queuePosition(point: Point) {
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

export function clickCursor(point: Point) {
  cancelPendingMove()
  agentCursor.value = point
  agentClick.value = { ...point, key: ++sequence }
  window.clearTimeout(pulseTimer)
  pulseTimer = window.setTimeout(clearCursorClick, 340)
}

export function clearCursorClick() {
  window.clearTimeout(pulseTimer)
  agentClick.value = undefined
}

export function resetCursor() {
  cancelPendingMove()
  clearCursorClick()
  agentCursor.value = undefined
}
