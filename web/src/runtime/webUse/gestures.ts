import { pointerEvent, samplePath, type Point } from './act'
import { watchCommandClicks } from './clickFeedback'
import { trackPointer } from './cursor'
import { allowed, hit, settle, type Surface } from './dom'
import { WebUseActionError } from './errors'
import { modalAllows } from './semantics'

const eventAt = (view: Surface, p: Point, buttons = 0): MouseEventInit => ({
  bubbles: true, cancelable: true, composed: true, button: 0, buttons,
  clientX: p.x, clientY: p.y, view: view.doc.defaultView,
})

export function hover(view: Surface, target: Element, p: Point) {
  const win = view.doc.defaultView!
  const event = eventAt(view, p)
  for (const type of ['pointerover', 'pointerenter', 'pointermove']) {
    const pointer = pointerEvent(win, type, { ...event, bubbles: type !== 'pointerenter' })
    if (type === 'pointermove') trackPointer(view, pointer)
    target.dispatchEvent(pointer)
  }
  for (const type of ['mouseover', 'mouseenter', 'mousemove']) {
    target.dispatchEvent(new win.MouseEvent(type, { ...event, bubbles: type !== 'mouseenter' }))
  }
}

export function press(view: Surface, target: Element, chord: string, signal: AbortSignal) {
  const win = view.doc.defaultView!
  const [modifier, last] = chord.split('+')
  const key = (last ?? modifier) === 'Space' ? ' ' : last ?? modifier
  const event = { key, ctrlKey: modifier === 'Control', metaKey: modifier === 'Meta',
    bubbles: true, cancelable: true, composed: true }
  ;(target as HTMLElement).focus?.({ preventScroll: true })
  if (!allowed(view, target)) throw new WebUseActionError('stale_observation', '聚焦后目标已变化')
  // Dispatch only inside the app. Browser shortcuts and native text defaults
  // cannot be produced here. Use web_fill for editing field values.
  const stopClickFeedback = watchCommandClicks(view, signal)
  try {
    target.dispatchEvent(new win.KeyboardEvent('keydown', event))
    target.dispatchEvent(new win.KeyboardEvent('keyup', event))
  } finally {
    stopClickFeedback()
  }
}

export async function drag(view: Surface, source: Element, destination: Element, from: Point, to: Point,
                           signal: AbortSignal, check: () => void) {
  const win = view.doc.defaultView!
  const nativeSource = source.closest<HTMLElement>('[draggable=true]')
  const htmlDrag = nativeSource && allowed(view, nativeSource) &&
    typeof win.DataTransfer === 'function' && typeof win.DragEvent === 'function'
  if (htmlDrag) {
    const transfer = new win.DataTransfer()
    const dispatch = (el: Element, type: string, p: Point) => {
      const event = new win.DragEvent(type, { ...eventAt(view, p), dataTransfer: transfer })
      if (type === 'dragstart' || type === 'dragenter') trackPointer(view, event)
      return el.dispatchEvent(event)
    }
    if (!dispatch(nativeSource, 'dragstart', from)) {
      throw new WebUseActionError('drop_refused', '应用取消了拖动')
    }
    try {
      await settle(signal)
      check()
      const receiver = hit(view, to.x, to.y)
      if (!receiver || !modalAllows(view, receiver) || !destination.contains(receiver)) {
        throw new WebUseActionError('target_obstructed', '拖放目标已变化或被遮挡')
      }
      dispatch(receiver, 'dragenter', to)
      if (dispatch(receiver, 'dragover', to)) {
        throw new WebUseActionError('drop_refused', '目标区域未接受放置，请重新选择目标')
      }
      dispatch(receiver, 'drop', to)
    } finally {
      dispatch(nativeSource, 'dragend', to)
    }
    return
  }

  const path = samplePath([from, to], 12, 128)
  let current = source
  let point = from
  const down = pointerEvent(win, 'pointerdown', eventAt(view, from, 1))
  trackPointer(view, down)
  source.dispatchEvent(down)
  source.dispatchEvent(new win.MouseEvent('mousedown', eventAt(view, from, 1)))
  try {
    for (const p of path.slice(1)) {
      await settle(signal)
      check()
      const target = hit(view, p.x, p.y)
      if (!target || !modalAllows(view, target)) {
        throw new WebUseActionError('target_obstructed', '拖动路径进入不可操作区域')
      }
      point = p
      if (current !== target) {
        target.dispatchEvent(pointerEvent(win, 'pointerover', eventAt(view, point, 1)))
      }
      current = target
      const move = pointerEvent(win, 'pointermove', eventAt(view, point, 1))
      trackPointer(view, move)
      current.dispatchEvent(move)
      current.dispatchEvent(new win.MouseEvent('mousemove', eventAt(view, point, 1)))
    }
    if (!destination.contains(current)) throw new WebUseActionError('target_obstructed', '未到达指定拖放目标')
    current.dispatchEvent(pointerEvent(win, 'pointerup', eventAt(view, point)))
    current.dispatchEvent(new win.MouseEvent('mouseup', eventAt(view, point)))
  } catch (error) {
    source.dispatchEvent(pointerEvent(win, 'pointercancel', eventAt(view, point)))
    source.dispatchEvent(new win.MouseEvent('mouseup', eventAt(view, point)))
    if (signal.aborted) throw error
    throw new WebUseActionError('partial_action', '拖动已中断，界面可能已变化，请先重新观察')
  }
}
