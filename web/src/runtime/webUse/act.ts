import { clickCursor, trackPointer } from './cursor'
import { allowed, hit, settle, topPoint, type Surface } from './dom'
import { WebUseActionError } from './errors'
import { writable } from './observe'
import { modalAllows } from './semantics'

export function pointerEvent(win: Window & typeof globalThis, type: string, init: MouseEventInit) {
  try {
    return new win.PointerEvent(type, {
      ...init, pointerId: 1, pointerType: 'mouse', isPrimary: true,
      width: 1, height: 1,
    })
  } catch {
    return new win.MouseEvent(type, init)
  }
}

export function click(view: Surface, target: Element, x: number, y: number, count = 1) {
  const anchor = target.closest('a[href]') as HTMLAnchorElement | null
  if (anchor && (anchor.target && anchor.target !== '_self' || anchor.hasAttribute('download') ||
      !['http:', 'https:'].includes(anchor.protocol) || anchor.origin !== location.origin)) {
    throw Error('网页操作不会打开外部地址、下载或新窗口')
  }
  if (target.matches(':disabled,[aria-disabled=true]')) throw Error('目标不可用')
  const win = view.doc.defaultView as Window & typeof globalThis
  const element = target as HTMLElement
  if (typeof element.focus === 'function') element.focus({ preventScroll: true })
  const init: MouseEventInit = {
    bubbles: true, cancelable: true, composed: true, clientX: x, clientY: y,
    button: 0, detail: 1, view: win,
  }
  // MouseEvent can quantize client coordinates. Check and show the point the page receives.
  const { clientX, clientY } = new win.MouseEvent('click', init)
  const base = { ...init, clientX, clientY }
  const reachable = () => {
    const actual = hit(view, clientX, clientY)
    return actual && target.contains(actual) && modalAllows(view, actual)
  }
  const obstructed = () => new WebUseActionError('target_obstructed', '聚焦后点击位置已被遮挡')
  if (!reachable()) throw obstructed()
  target.dispatchEvent(pointerEvent(win, 'pointerover', { ...base, buttons: 0 }))
  for (let detail = 1; detail <= count; detail++) {
    const event = { ...base, detail }
    // The first click may open a modal, navigate, or move the element.
    if (!reachable()) {
      if (detail > 1) return
      throw obstructed()
    }
    const clicked = new win.MouseEvent('click', event)
    const cursorPosition = topPoint(view, clicked.clientX, clicked.clientY)
    target.dispatchEvent(pointerEvent(win, 'pointerdown', { ...event, buttons: 1 }))
    target.dispatchEvent(new win.MouseEvent('mousedown', { ...event, buttons: 1 }))
    target.dispatchEvent(pointerEvent(win, 'pointerup', { ...event, buttons: 0 }))
    target.dispatchEvent(new win.MouseEvent('mouseup', { ...event, buttons: 0 }))
    target.dispatchEvent(clicked)
    clickCursor(cursorPosition)
  }
  if (count === 2 && allowed(view, target)) {
    target.dispatchEvent(new win.MouseEvent('dblclick', { ...base, detail: 2 }))
  }
}

export function fill(view: Surface, el: Element, value: string, append = false) {
  if (!writable(el)) throw Error('目标不是可填写的文字输入框')
  const win = view.doc.defaultView as Window & typeof globalThis
  const target = el as HTMLElement
  target.focus({ preventScroll: true })
  if (!allowed(view, target)) throw Error('输入框在聚焦时已经变化')

  if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') {
    const proto = el.tagName === 'INPUT' ? win.HTMLInputElement.prototype : win.HTMLTextAreaElement.prototype
    const input = el as HTMLInputElement
    const expected = append ? input.value + value : value
    Object.getOwnPropertyDescriptor(proto, 'value')!.set!.call(el, expected)
    if (input.value !== expected) throw Error('输入框拒绝了指定的值')
    el.dispatchEvent(new win.InputEvent('input', { bubbles: true, composed: true,
      inputType: 'insertReplacementText', data: value }))
    el.dispatchEvent(new win.Event('change', { bubbles: true }))
    return
  }

  // contenteditable：优先用 execCommand，ProseMirror / TipTap 等富文本才认。
  const selection = win.getSelection()
  let inserted = false
  if (selection) {
    const range = view.doc.createRange()
    range.selectNodeContents(target)
    if (append) range.collapse(false)
    selection.removeAllRanges()
    selection.addRange(range)
    try {
      inserted = view.doc.execCommand('insertText', false, value)
    } catch {
      inserted = false
    }
  }
  if (!inserted) {
    if (append) target.append(view.doc.createTextNode(value))
    else if (typeof target.innerText === 'string') target.innerText = value
    else target.textContent = value
    target.dispatchEvent(new win.InputEvent('input', { bubbles: true, composed: true,
      inputType: 'insertReplacementText', data: value }))
  }
  if (selection) {
    const range = view.doc.createRange()
    range.selectNodeContents(target)
    range.collapse(false)
    selection.removeAllRanges()
    selection.addRange(range)
  }
  target.dispatchEvent(new win.Event('change', { bubbles: true }))
}


export type Point = { x: number; y: number }

export function samplePath(points: Point[], spacing = 4, limit = 768) {
  const length = points.slice(1).reduce((sum, p, i) =>
    sum + Math.hypot(p.x - points[i].x, p.y - points[i].y), 0)
  const step = Math.max(spacing, length / Math.max(1, limit - points.length))
  return [points[0], ...points.slice(1).flatMap((end, i) => {
    const start = points[i]
    const dx = end.x - start.x, dy = end.y - start.y
    const n = Math.ceil(Math.hypot(dx, dy) / step)
    return Array.from({ length: n }, (_, j) => {
      if (j + 1 === n) return end
      const fraction = (j + 1) / n
      return { x: start.x + dx * fraction, y: start.y + dy * fraction }
    })
  })]
}

/** Deliver a sampled pointer path inside the app document. */
export async function stroke(view: Surface, target: Element, points: Point[],
                            signal: AbortSignal, check: (point: Point, frame: boolean) => void,
                            started: () => void) {
  if (points.length < 2) throw Error('一笔至少需要 2 个点')
  const win = view.doc.defaultView as Window & typeof globalThis
  const element = target as HTMLElement
  if (typeof element.focus === 'function') element.focus({ preventScroll: true })
  const base: MouseEventInit = {
    bubbles: true, cancelable: true, composed: true, button: 0, detail: 1, view: win,
  }
  const at = (p: Point, buttons: number): MouseEventInit => ({
    ...base, clientX: p.x, clientY: p.y, buttons,
  })
  const first = points[0]
  check(first, true)
  target.dispatchEvent(pointerEvent(win, 'pointerover', at(first, 0)))
  check(first, true)
  const down = pointerEvent(win, 'pointerdown', at(first, 1))
  trackPointer(view, down)
  target.dispatchEvent(down)
  started()
  target.dispatchEvent(new win.MouseEvent('mousedown', at(first, 1)))
  let point = first
  try {
    for (let i = 1; i < points.length; i++) {
      // Yield between groups so app rendering and user takeover get time to run.
      const frame = (i - 1) % 16 === 0
      if (frame) await settle(signal)
      signal.throwIfAborted()
      point = points[i]
      check(point, frame)
      const move = pointerEvent(win, 'pointermove', at(point, 1))
      trackPointer(view, move)
      target.dispatchEvent(move)
      target.dispatchEvent(new win.MouseEvent('mousemove', at(point, 1)))
    }
    target.dispatchEvent(pointerEvent(win, 'pointerup', at(point, 0)))
    target.dispatchEvent(new win.MouseEvent('mouseup', at(point, 0)))
  } catch (error) {
    target.dispatchEvent(pointerEvent(win, 'pointercancel', at(point, 0)))
    throw error
  }
}
