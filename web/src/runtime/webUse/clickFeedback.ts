import { clickCursor } from './cursor'
import { hit, reachablePoint, topPoint, visible, type Surface } from './dom'
import { modalAllows } from './semantics'

/** Track clicks produced by the current command, including elements activated by click(). */
export function watchCommandClicks(view: Surface, signal: AbortSignal, onLanding?: () => void) {
  const win = view.doc.defaultView!
  function onClick(event: MouseEvent) {
    const target = event.composedPath()[0]
    if (event.isTrusted || signal.aborted || !(target instanceof win.Element) ||
        !visible(view, target) || !modalAllows(view, target)) return

    if (event.clientX === 0 && event.clientY === 0 && event.detail === 0) {
      const point = reachablePoint(view, target)
      if (point) {
        clickCursor(topPoint(view, point.x, point.y))
        onLanding?.()
      }
      return
    }
    const receiver = hit(view, event.clientX, event.clientY)
    if (receiver && target.contains(receiver)) {
      clickCursor(topPoint(view, event.clientX, event.clientY))
      onLanding?.()
    }
  }
  view.doc.addEventListener('click', onClick, true)
  return () => view.doc.removeEventListener('click', onClick, true)
}
