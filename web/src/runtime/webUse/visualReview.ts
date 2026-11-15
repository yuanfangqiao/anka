import { capture, encode, pictureMetadata, sampleCanvas, type Picture, type UploadImage } from './capture'
import { allowed, requireForeground, surface, type Surface } from './dom'
import { sameSurface } from './observationState'

export function pixelChanges(before: ReturnType<typeof sampleCanvas>, after: ReturnType<typeof sampleCanvas>) {
  const { width, height, pixels } = after
  if (width !== before.width || height !== before.height) return undefined
  let left = width, top = height, right = -1, bottom = -1, count = 0
  for (let i = 0; i < pixels.length; i += 4) {
    if (pixels[i] === before.pixels[i] && pixels[i + 1] === before.pixels[i + 1] &&
        pixels[i + 2] === before.pixels[i + 2]) continue
    const x = (i / 4) % width
    const y = Math.floor(i / 4 / width)
    left = Math.min(left, x); right = Math.max(right, x)
    top = Math.min(top, y); bottom = Math.max(bottom, y)
    count++
  }
  return { count, bounds: count ? [left / width, top / height, (right - left + 1) / width, (bottom - top + 1) / height] : undefined }
}

export async function uploadReview(before: ReturnType<typeof sampleCanvas>, after: ReturnType<typeof sampleCanvas>,
                                   picture: Omit<Picture, 'blob'>, upload: UploadImage) {
  const [first, second] = await Promise.all([encode(before.canvas), encode(after.canvas)])
  await Promise.all([upload(first, 'before'), upload(second)])
  return pictureMetadata(picture)
}

type ActionPicture = { image?: ReturnType<typeof pictureMetadata>; imageErrorCode?: string;
  picture?: Omit<Picture, 'blob'> }

export async function actionPicture(view: Surface, previous: Omit<Picture, 'blob'> | undefined,
                                    signal: AbortSignal, upload: UploadImage): Promise<ActionPicture> {
  try {
    const next = surface()
    if (next.appId !== view.appId) return { imageErrorCode: 'stale_observation' }
    const same = sameSurface(view, next)
    const canvas = same && previous?.scope === 'canvas' && allowed(next, previous.source)
      ? previous.source : undefined
    const region = same && previous?.scope === (canvas ? 'canvas' : 'dom') ? previous.region : undefined
    const { blob, ...picture } = await capture(next, canvas ? 'canvas' : 'app', canvas, region)
    requireForeground(signal)
    if (!sameSurface(next, surface())) return { imageErrorCode: 'stale_observation' }
    await upload(blob)
    requireForeground(signal)
    if (!sameSurface(next, surface())) return { imageErrorCode: 'stale_observation' }
    return { image: pictureMetadata(picture), picture }
  } catch {
    signal.throwIfAborted()
    return { imageErrorCode: 'image_capture_failed' }
  }
}

