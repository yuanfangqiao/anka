import { moveCursor } from './cursor'
import { allowed, reachablePoint, scrollable, settle, styleOf, type Surface } from './dom'
import { WebUseActionError } from './errors'
import { modalAllows } from './semantics'

export function scopedScroller(view: Surface, target?: Element, dx = 0, dy = 0) {
  for (let el = target; el && allowed(view, el) && modalAllows(view, el); el = el.parentElement ?? undefined) {
    const css = styleOf(view, el)
    if ((dx !== 0 && el.scrollWidth > el.clientWidth + 2 && /auto|scroll/.test(css.overflowX)) ||
        (dy !== 0 && el.scrollHeight > el.clientHeight + 2 && /auto|scroll/.test(css.overflowY)) ||
        (!dx && !dy && scrollable(el, css))) return el
    if (el === view.root) break
  }
  return undefined
}

export function viewportScroller(view: Surface) {
  const el = view.frame ? view.doc.scrollingElement : view.host.closest('[data-app-window]')
  if (!el || !modalAllows(view, el) || (!view.frame && !scrollable(el))) return undefined
  return el
}

export async function scrollBy(scroller: Element, dx: number, dy: number, signal: AbortSignal) {
  signal.throwIfAborted()
  const before = { left: scroller.scrollLeft, top: scroller.scrollTop }
  scroller.scrollBy({ left: dx, top: dy, behavior: 'instant' })
  const started = performance.now()
  let stable = started
  let last = before
  do {
    await settle(signal)
    const point = { left: scroller.scrollLeft, top: scroller.scrollTop }
    if (point.left !== last.left || point.top !== last.top) stable = performance.now()
    last = point
  } while (performance.now() - started < 1000 && performance.now() - stable < 100)
  return { dx: last.left - before.left, dy: last.top - before.top }
}

export async function scroll(view: Surface, target: Element | undefined, elements: Iterable<Element>,
                             dx: number, dy: number, signal: AbortSignal) {
  const scroller = target ? scopedScroller(view, target, dx, dy)
    : [...elements].find(el => scopedScroller(view, el, dx, dy) === el) ?? viewportScroller(view)
  if (!scroller) throw new WebUseActionError('scroll_target_unavailable', '指定区域无法按这个方向滚动，请重新选择滚动目标')
  const point = reachablePoint(view, scroller)
  if (point) moveCursor(view, point)
  const movement = await scrollBy(scroller, dx, dy, signal)
  return { performed: 'scroll', ...movement, observeAgain: true,
    feedback: { status: movement.dx || movement.dy ? 'confirmed' : 'unconfirmed' } }
}
