import { canvasPictureRect, type Picture } from './capture'
import { allowed, hit, reachablePoint, rectOf, settle, topPoint, type Surface } from './dom'
import { aimCursor } from './cursor'
import { WebUseActionError } from './errors'
import { sameRect } from './observationState'
import { modalAllows } from './semantics'
import type { Point } from './act'

export function checkPicture(view: Surface, picture: Omit<Picture, 'blob'>) {
  if (!allowed(view, picture.source) || !sameRect(rectOf(picture.source), picture.sourceRect) ||
      (picture.scope === 'canvas' &&
       !sameRect(canvasPictureRect(picture.source as HTMLCanvasElement, picture.region), picture.rect))) {
    throw new WebUseActionError('stale_observation', '图像坐标映射已变化，请重新观察')
  }
}

export function picturePoint(picture: Omit<Picture, 'blob'> | undefined, x: unknown, y: unknown) {
  if (!picture || typeof x !== 'number' || typeof y !== 'number' || !(x >= 0 && x <= 1 && y >= 0 && y <= 1)) {
    throw new WebUseActionError('canvas_image_missing', '请使用元素 ID，或先获取图片再按图中比例操作')
  }
  const r = picture.rect
  return { x: r.left + Math.min(r.width - .5, x * r.width), y: r.top + Math.min(r.height - .5, y * r.height) }
}

export function resolvePoint(view: Surface, element: Element | undefined, point?: Point) {
  const p = element ? reachablePoint(view, element) : point
  const actual = p && hit(view, p.x, p.y)
  if (!p || !actual || !modalAllows(view, actual) || (element && !element.contains(actual))) {
    throw new WebUseActionError('target_obstructed', '目标被遮挡或在活动弹窗之外，请重新观察')
  }
  return { element: element ?? actual, point: p }
}

export async function aimClick(view: Surface, target: Element, signal: AbortSignal, imagePoint?: Point) {
  const locate = () => {
    const { point, element } = resolvePoint(view, imagePoint ? undefined : target, imagePoint)
    if (element !== target) throw new WebUseActionError('stale_observation', '图像落点的控件已变化，请重新观察')
    return point
  }
  await aimCursor(() => {
    const { x, y } = locate()
    return topPoint(view, x, y)
  }, signal)
  return locate()
}

export async function waitStable(view: Surface, target: Element, signal: AbortSignal) {
  const start = performance.now()
  let bounds = rectOf(target)
  do {
    await settle(signal)
    if (!allowed(view, target)) throw new WebUseActionError('stale_observation', '正在等待的目标已变化')
    const latest = rectOf(target)
    if (sameRect(bounds, latest)) return
    bounds = latest
  } while (performance.now() - start < 350)
  throw new WebUseActionError('target_unstable', '目标仍在移动，请重新观察')
}
