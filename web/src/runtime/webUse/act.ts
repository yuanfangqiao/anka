import { allowed, feedback, settle, type Surface } from './dom'
import { writable } from './observe'

function pointerEvent(win: Window & typeof globalThis, type: string, init: MouseEventInit) {
  try {
    return new win.PointerEvent(type, {
      ...init, pointerId: 1, pointerType: 'mouse', isPrimary: true,
      width: 1, height: 1,
    })
  } catch {
    return new win.MouseEvent(type, init)
  }
}

export function click(view: Surface, target: Element, x: number, y: number) {
  const anchor = target.closest('a[href]') as HTMLAnchorElement | null
  if (anchor && (anchor.target && anchor.target !== '_self' || anchor.hasAttribute('download') ||
      !['http:', 'https:'].includes(anchor.protocol) || anchor.origin !== location.origin)) {
    throw Error('网页操作不会打开外部地址、下载或新窗口')
  }
  if (target.matches(':disabled,[aria-disabled=true]')) throw Error('目标不可用')
  feedback(view, x, y)
  const win = view.doc.defaultView as Window & typeof globalThis
  const element = target as HTMLElement
  if (typeof element.focus === 'function') element.focus({ preventScroll: true })
  const base: MouseEventInit = {
    bubbles: true, cancelable: true, composed: true, clientX: x, clientY: y,
    button: 0, detail: 1, view: win,
  }
  target.dispatchEvent(pointerEvent(win, 'pointerover', { ...base, buttons: 0 }))
  target.dispatchEvent(pointerEvent(win, 'pointerdown', { ...base, buttons: 1 }))
  target.dispatchEvent(new win.MouseEvent('mousedown', { ...base, buttons: 1 }))
  target.dispatchEvent(pointerEvent(win, 'pointerup', { ...base, buttons: 0 }))
  target.dispatchEvent(new win.MouseEvent('mouseup', { ...base, buttons: 0 }))
  target.dispatchEvent(new win.MouseEvent('click', { ...base, buttons: 0 }))
}

export function fill(view: Surface, el: Element, value: string) {
  if (!writable(el)) throw Error('目标不是可填写的文字输入框')
  const win = view.doc.defaultView as Window & typeof globalThis
  const target = el as HTMLElement
  target.focus({ preventScroll: true })
  if (!allowed(view, target)) throw Error('输入框在聚焦时已经变化')

  if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') {
    const proto = el.tagName === 'INPUT' ? win.HTMLInputElement.prototype : win.HTMLTextAreaElement.prototype
    Object.getOwnPropertyDescriptor(proto, 'value')!.set!.call(el, value)
    if ((el as HTMLInputElement).value !== value) throw Error('输入框拒绝了指定的值')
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
    selection.removeAllRanges()
    selection.addRange(range)
    try {
      inserted = view.doc.execCommand('insertText', false, value)
    } catch {
      inserted = false
    }
  }
  if (!inserted) {
    if (typeof target.innerText === 'string') target.innerText = value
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

/** Draw one freehand/shape stroke by dispatching a real pointer path. */
export async function stroke(view: Surface, target: Element, points: Point[],
                            signal: AbortSignal) {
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
  target.dispatchEvent(pointerEvent(win, 'pointerover', at(first, 0)))
  target.dispatchEvent(pointerEvent(win, 'pointerdown', at(first, 1)))
  target.dispatchEvent(new win.MouseEvent('mousedown', at(first, 1)))
  for (let i = 1; i < points.length; i++) {
    await settle(signal)
    const point = points[i]
    target.dispatchEvent(pointerEvent(win, 'pointermove', at(point, 1)))
    target.dispatchEvent(new win.MouseEvent('mousemove', at(point, 1)))
  }
  const last = points[points.length - 1]
  target.dispatchEvent(pointerEvent(win, 'pointerup', at(last, 0)))
  target.dispatchEvent(new win.MouseEvent('mouseup', at(last, 0)))
}
