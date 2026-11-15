import { toCanvas } from 'html-to-image'
import { MAIN_CANVAS, PRIVATE, rectOf, visible, type Surface } from './dom'
import { WebUseActionError } from './errors'

const MAX_EDGE = 1280
const MAX_BYTES = 1024 * 1024

export type Picture = { blob: Blob; scope: 'canvas' | 'dom'; source: Element;
  rect: ReturnType<typeof rectOf>; sourceRect: ReturnType<typeof rectOf>;
  width: number; height: number; region?: Region }
export type Region = [number, number, number, number]
export type UploadImage = (blob: Blob, slot?: 'after' | 'before') => Promise<void>

function boundedSize(width: number, height: number) {
  const scale = Math.min(1, MAX_EDGE / Math.max(width, height))
  return [Math.max(1, Math.round(width * scale)), Math.max(1, Math.round(height * scale))] as const
}

function readableCanvas(choices: HTMLCanvasElement[]) {
  // Quickdraw-style boards often pair the real canvas with a transparent
  // overlay canvas. Prefer the first one that actually has pixels.
  for (const el of choices) {
    try {
      const ctx = el.getContext('2d', { willReadFrequently: true })
      if (!ctx) continue
      const data = ctx.getImageData(0, 0, el.width, el.height).data
      for (let i = 3; i < data.length; i += 4) if (data[i]) return el
    } catch { /* tainted canvas: let the caller report the real error */ }
  }
  return choices.find(el => el.ownerDocument.defaultView!.getComputedStyle(el).pointerEvents !== 'none') ?? choices[0]
}

export function encode(canvas: HTMLCanvasElement) {
  return new Promise<Blob>((resolve, reject) => {
    canvas.toBlob(blob => {
      if (!blob || blob.size > MAX_BYTES) reject(Error('图片无法导出或超过大小限制'))
      else resolve(blob)
    }, 'image/jpeg', .88)
  })
}

export function canvasRect(source: HTMLCanvasElement) {
  const box = rectOf(source)
  const css = source.ownerDocument.defaultView!.getComputedStyle(source)
  if (css.objectFit !== 'fill' || !source.offsetWidth || !source.offsetHeight) {
    throw Error('画布布局无法换算到画面坐标')
  }
  const x = box.width / source.offsetWidth
  const y = box.height / source.offsetHeight
  const pl = parseFloat(css.paddingLeft) || 0
  const pr = parseFloat(css.paddingRight) || 0
  const pt = parseFloat(css.paddingTop) || 0
  const pb = parseFloat(css.paddingBottom) || 0
  return { left: box.left + (source.clientLeft + pl) * x, top: box.top + (source.clientTop + pt) * y,
    width: (source.clientWidth - pl - pr) * x, height: (source.clientHeight - pt - pb) * y }
}

function cropRect(box: ReturnType<typeof rectOf>, region?: Region) {
  if (!region) return box
  const [x, y, width, height] = region
  return { left: box.left + x * box.width, top: box.top + y * box.height,
    width: box.width * width, height: box.height * height }
}

export const canvasPictureRect = (source: HTMLCanvasElement, region?: Region) => cropRect(canvasRect(source), region)

export function sampleCanvas(source: HTMLCanvasElement, region?: Region) {
  const rect = canvasPictureRect(source, region)
  const [x, y, w, h] = region ?? [0, 0, 1, 1]
  const [width, height] = boundedSize(source.width * w, source.height * h)
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d', { willReadFrequently: true })!
  ctx.fillStyle = '#fff'
  ctx.fillRect(0, 0, width, height)
  ctx.drawImage(source, source.width * x, source.height * y, source.width * w, source.height * h, 0, 0, width, height)
  const pixels = ctx.getImageData(0, 0, width, height).data
  return { canvas, pixels, rect, width, height }
}

export async function capture(view: Surface, scope: unknown, canvasTarget?: Element, region?: Region): Promise<Picture> {
  if (scope === 'canvas') {
    const choices = Array.from(view.root.querySelectorAll('canvas')).filter(el =>
      visible(view, el) && el.width && el.height)
    const primary = choices.find(el => el.matches(MAIN_CANVAS))
    if (canvasTarget && !choices.some(el => el === canvasTarget)) {
      throw new WebUseActionError('invalid_canvas_target', '指定元素不是可观察的画布，请选择主画布')
    }
    const source = (canvasTarget as HTMLCanvasElement | undefined) ?? primary ?? readableCanvas(choices)
    if (!source) {
      throw new WebUseActionError('canvas_image_missing', '没有可读画布，请先确认应用已打开画板')
    }
    const sourceRect = rectOf(source)
    const { canvas, rect, width, height } = sampleCanvas(source, region)
    return { blob: await encode(canvas), scope: 'canvas', source, rect, sourceRect, width, height, region }
  }

  const source = view.root
  const sourceRect = rectOf(source)
  const clipWidth = Math.floor(Math.min(sourceRect.width, view.doc.documentElement.clientWidth))
  const clipHeight = Math.floor(Math.min(sourceRect.height, view.doc.documentElement.clientHeight))
  if (clipWidth <= 0 || clipHeight <= 0) throw Error('应用没有可导出的可见区域')
  const rect = cropRect({ left: sourceRect.left, top: sourceRect.top, width: clipWidth, height: clipHeight }, region)
  const [width, height] = boundedSize(clipWidth, clipHeight)
  const full = await toCanvas(source, {
    width: clipWidth, height: clipHeight, canvasWidth: width, canvasHeight: height,
    pixelRatio: 1,
    filter: node => !(node.nodeType === 1 && (node as Element).matches('iframe,' + PRIVATE)),
  })
  // Some browsers resolve the foreignObject render to a transparent canvas.
  // Probe the entire frame before clipping so a deliberately blank crop is valid.
  const probe = document.createElement('canvas')
  probe.width = probe.height = 8
  const probeContext = probe.getContext('2d', { willReadFrequently: true })!
  probeContext.drawImage(full, 0, 0, 8, 8)
  if (!probeContext.getImageData(0, 0, 8, 8).data.some((value, index) => index % 4 === 3 && value > 0)) {
    throw new WebUseActionError('image_capture_failed', '页面重绘没有返回可见像素，可以继续使用控件观察')
  }
  let canvas = full
  if (region) {
    const [x, y, w, h] = region
    canvas = document.createElement('canvas')
    canvas.width = Math.max(1, Math.round(full.width * w))
    canvas.height = Math.max(1, Math.round(full.height * h))
    canvas.getContext('2d')!.drawImage(full, full.width * x, full.height * y, full.width * w,
      full.height * h, 0, 0, canvas.width, canvas.height)
  }
  return { blob: await encode(canvas), scope: 'dom', source, rect, sourceRect, width: canvas.width, height: canvas.height, region }
}

export function pictureMetadata(picture: Omit<Picture, 'blob'>) {
  return { width: picture.width, height: picture.height, source: picture.scope,
    coordinateTap: true, region: picture.region }
}
