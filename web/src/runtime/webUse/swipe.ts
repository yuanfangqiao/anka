import { samplePath, type Point } from './act'
import { wait } from './actionReview'
import { trackPointer } from './cursor'
import { allowed, hit, rectOf, settle, styleOf, type Surface } from './dom'
import { WebUseActionError } from './errors'
import { scopedScroller, scrollBy, viewportScroller } from './scroll'
import { modalAllows } from './semantics'
import { resolvePoint } from './targets'

export function swipeEndpoints(view: Surface, target: Element, direction: string): [Point, Point] {
  const box = rectOf(target)
  const left = Math.max(box.left, 0), top = Math.max(box.top, 0)
  const right = Math.min(box.left + box.width, view.doc.documentElement.clientWidth)
  const bottom = Math.min(box.top + box.height, view.doc.documentElement.clientHeight)
  const x = (left + right) / 2, y = (top + bottom) / 2
  const horizontal = direction === 'left' || direction === 'right'
  const sign = direction === 'up' || direction === 'left' ? -1 : 1
  const dx = horizontal ? (right - left) * .32 * sign : 0
  const dy = horizontal ? 0 : (bottom - top) * .32 * sign
  const from = { x: x - dx, y: y - dy }
  const { element } = resolvePoint(view, undefined, from)
  if (!target.contains(element)) throw new WebUseActionError('target_obstructed', '滑动起点未命中指定区域')
  return [from, { x: x + dx, y: y + dy }]
}

function touchScrollAllowed(view: Surface, source: Element, scroller: Element, dx: number, dy: number) {
  const axis = Math.abs(dx) > Math.abs(dy) ? 'pan-x' : 'pan-y'
  const direction = axis === 'pan-x' ? (dx > 0 ? 'pan-right' : 'pan-left') : (dy > 0 ? 'pan-down' : 'pan-up')
  for (let el: Element | null = source; el; el = el.parentElement) {
    const action = styleOf(view, el).touchAction
    if (action && action !== 'auto' && action !== 'manipulation' &&
        !action.split(/\s+/).some(value => value === axis || value === direction)) return false
    if (el === scroller || el === view.root) break
  }
  return true
}

export async function swipe(view: Surface, from: Point, to: Point, signal: AbortSignal, check: () => void) {
  const dx = from.x - to.x, dy = from.y - to.y
  if (Math.hypot(dx, dy) < 12) throw Error('滑动距离至少为 12 个页面像素')
  const source = resolvePoint(view, undefined, from).element
  const win = view.doc.defaultView!
  const horizontal = Math.abs(dx) > Math.abs(dy)
  const scroller = scopedScroller(view, source, horizontal ? dx : 0, horizontal ? 0 : dy) ?? viewportScroller(view)
  const canScroll = scroller && touchScrollAllowed(view, source, scroller, dx, dy)
  const before = { left: scroller?.scrollLeft ?? 0, top: scroller?.scrollTop ?? 0 }
  const touchSupported = typeof win.Touch === 'function' && typeof win.TouchEvent === 'function'
  function dispatch(phase: 'start' | 'move' | 'end' | 'cancel', point: Point) {
    const active = phase === 'start' || phase === 'move'
    const coords = { clientX: point.x, clientY: point.y }
    const events = { bubbles: true, composed: true, cancelable: phase !== 'cancel' }
    let pointerAllowed = true
    const pointer = typeof win.PointerEvent === 'function'
      ? new win.PointerEvent('pointer' + ({ start: 'down', move: 'move', end: 'up', cancel: 'cancel' }[phase]), {
        ...coords, ...events, pointerId: 2, pointerType: 'touch', isPrimary: true,
        button: phase === 'move' || phase === 'cancel' ? -1 : 0, buttons: active ? 1 : 0, pressure: active ? .5 : 0,
      }) : undefined
    if (pointer) {
      if (phase !== 'cancel') trackPointer(view, pointer)
      pointerAllowed = source.dispatchEvent(pointer)
    }
    if (!touchSupported) return pointerAllowed
    const touch = new win.Touch({ ...coords, target: source, identifier: 2,
      pageX: point.x + win.scrollX, pageY: point.y + win.scrollY })
    if (!pointer && phase !== 'cancel') trackPointer(view, touch)
    return source.dispatchEvent(new win.TouchEvent('touch' + phase, {
      ...events, changedTouches: [touch], touches: active ? [touch] : [], targetTouches: active ? [touch] : [],
    })) && pointerAllowed
  }
  const path = samplePath([from, to], 28, 18)
  let point = from
  let defaultAllowed = dispatch('start', from)
  try {
    for (const next of path.slice(1)) {
      await settle(signal)
      check()
      const receiver = hit(view, next.x, next.y)
      if (!allowed(view, source) || !receiver || !modalAllows(view, receiver)) {
        throw new WebUseActionError('target_obstructed', '滑动路径被遮住或已离开应用')
      }
      point = next
      defaultAllowed = dispatch('move', point) && defaultAllowed
    }
    defaultAllowed = dispatch('end', to) && defaultAllowed
  } catch (error) {
    dispatch('cancel', point)
    signal.throwIfAborted()
    throw new WebUseActionError('partial_action', error instanceof Error ? error.message : '滑动中断，请重新观察')
  }
  if (!scroller) return { dx: 0, dy: 0 }
  await wait(45, signal)
  check()
  const movement = { dx: scroller.scrollLeft - before.left, dy: scroller.scrollTop - before.top }
  if (!canScroll || !defaultAllowed || movement.dx || movement.dy || !allowed(view, source)) return movement
  return scrollBy(scroller, horizontal ? dx : 0, horizontal ? 0 : dy, signal)
}
