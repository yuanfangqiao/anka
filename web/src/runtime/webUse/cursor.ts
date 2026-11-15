import { shallowRef } from 'vue'
import { settle, topPoint, type Surface } from './dom'
import { wait } from './actionReview'
import type { Point } from './act'

export const agentCursor = shallowRef<(Point & { gliding?: boolean })>()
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

export function moveCursor(view: Surface, point: Point) {
  queuePosition(topPoint(view, point.x, point.y))
}

/** A visual approach from the last actual position. Input still requires a fresh hit check. */
export async function approachCursor(position: Point, signal: AbortSignal, act: () => void) {
  const previous = agentCursor.value
  if (previous && Math.hypot(previous.x - position.x, previous.y - position.y) > 12 &&
      !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    agentCursor.value = { ...position, gliding: true }
    try {
      await settle(signal)
      await wait(165, signal)
      act()
    } catch (error) {
      if (!signal.aborted && agentCursor.value?.gliding) agentCursor.value = previous
      throw error
    }
  } else act()
}

export function clickCursor(point: Point) {
  queuePosition(point)
  agentClick.value = { ...point, key: ++sequence }
  window.clearTimeout(pulseTimer)
  pulseTimer = window.setTimeout(() => { agentClick.value = undefined }, 340)
}

export function resetCursor() {
  cancelAnimationFrame(frame)
  frame = 0
  next = undefined
  window.clearTimeout(pulseTimer)
  agentCursor.value = undefined
  agentClick.value = undefined
}
