import { nextTick } from 'vue'
import { apps, open, surface, allowed, rectOf, hit, requireForeground, settle, topPoint, type Surface } from './dom'
import { click, fill, stroke } from './act'
import { approachCursor, moveCursor } from './cursor'
import { sampleStroke, strokeStart, type StrokePath } from './strokePath'
import { drag, hover, press } from './gestures'
import { scan, visibleText } from './observe'
import { canvasPictureRect, capture, pictureMetadata, sampleCanvas, type Picture, type Region, type UploadImage } from './capture'
import { executeWebUseAction, webUseActions } from '../channels'
import { WebUseActionError } from './errors'
import { clean, controlContext, controlName, controlValue, modalAllows, resolveTarget, type Identity } from './semantics'
import { sameRect, sameSurface, track } from './observationState'
import { startActionReview } from './actionReview'
import { actionPicture, pixelChanges, uploadReview } from './visualReview'
import { checkPicture, picturePoint, resolvePoint, waitStable } from './targets'
import { scroll } from './scroll'
import { swipe, swipeEndpoints } from './swipe'

type Args = Record<string, unknown>
type Observation = {
  id: string; view: Surface; elements: Map<string, Element>; expires: number; identities: Map<string, Identity>
  actions: Set<string>; picture?: Omit<Picture, 'blob'>; invalid: () => boolean; dispose: () => void
}

export function makeExecutor(onSurface?: (view: Surface) => void) {
  let observation: Observation | undefined
  let sequence = 0
  const pendingTaps = new Map<string, { view: Surface; target: Element; evidence: string }>()
  function clear() {
    observation?.dispose()
    observation = undefined
  }
  function current(view: Surface, id?: unknown) {
    const o = observation
    if (!o || (id !== undefined && id !== o.id) || o.invalid() || o.expires < performance.now() ||
        !sameSurface(o.view, view)) {
      clear()
      throw new WebUseActionError('stale_observation', '观察已过期，请重新观察当前应用')
    }
    return o
  }
  function remember(view: Surface) {
    clear()
    const { elements, descriptions, identities } = scan(view)
    const actions = []
    const encoder = new TextEncoder()
    let actionBytes = 0
    for (const action of webUseActions(view.appId)) {
      actionBytes += encoder.encode(JSON.stringify(action)).length + 1
      if (actionBytes > 15000) break
      actions.push(action)
    }
    const o: Observation = { id: 'observation-' + ++sequence, view, elements, identities,
      actions: new Set(actions.map(action => action.name)),
      expires: performance.now() + 90_000, ...track(view) }
    observation = o
    return { o, descriptions, actions }
  }

  function getTarget(view: Surface, o: Observation, id: string) {
    try {
      return resolveTarget(view, o.elements.get(id), o.identities.get(id), () => scan(view).elements.values())
    } catch (error) {
      clear()
      throw error
    }
  }

  async function execute(command: string, args: Args, signal: AbortSignal, upload: UploadImage) {
    requireForeground(signal)
    if (command === 'list_apps') return { apps: apps() }
    if (command === 'open_app') {
      clear()
      const opened = await open(String(args.appId), signal)
      requireForeground(signal)
      onSurface?.(surface())
      return opened
    }
    const view = surface()
    onSurface?.(view)
    if (command === 'observe') {
      let canvasTarget: Element | undefined
      if (args.image === true && args.scope === 'canvas' && typeof args.target === 'string') {
        canvasTarget = getTarget(view, current(view), args.target)
      }
      const { o, descriptions, actions } = remember(view)
      const result = { appId: view.appId, route: view.route, observationId: o.id,
        text: visibleText(view), elements: descriptions, actions: actions.length ? actions : undefined,
        image: undefined as unknown,
        imageError: undefined as string | undefined, imageErrorCode: undefined as string | undefined }
      if (args.image === true) {
        try {
          const { blob, ...picture } = await capture(view, args.scope, canvasTarget, args.region as Region | undefined)
          requireForeground(signal)
          current(surface(), o.id)
          await upload(blob)
          current(surface(), o.id)
          o.picture = picture
          result.image = pictureMetadata(picture)
        } catch (error) {
          signal.throwIfAborted()
          result.imageError = error instanceof Error ? error.message.slice(0, 220) : '截图失败'
          result.imageErrorCode = error instanceof WebUseActionError ? error.code : 'image_capture_failed'
        }
      }
      return result
    }
    const o = current(view, args.observationId)
    if (command === 'app_action') {
      if (typeof args.name !== 'string' || !o.actions.has(args.name) ||
          typeof args.json !== 'string' || args.json.length > 12000) {
        throw Error('请使用本次观察返回的应用操作和 JSON 参数')
      }
      const input: unknown = JSON.parse(args.json)
      if (!input || typeof input !== 'object' || Array.isArray(input)) throw Error('应用操作参数必须是 JSON 对象')
      clear()
      requireForeground(signal)
      const output: unknown = await executeWebUseAction(view.appId, args.name, input, signal)
      requireForeground(signal)
      if (output === undefined) throw Error('应用未确认动作结果，请重新观察')
      if (JSON.stringify(output).length > 8192) throw Error('应用结果过大，请重新观察并核对')
      return { performed: command, result: output, observeAgain: true }
    }
    if (command === 'stroke') {
      const picture = o.picture
      if (!picture) {
        throw new WebUseActionError('canvas_image_missing', '尚无画布截图，请先使用 web_observe(image=true, scope=canvas)')
      }
      if (picture.scope !== 'canvas') {
        throw new WebUseActionError('wrong_image_source', '当前截图来自整页，请使用 scope=canvas 获取画布截图')
      }
      const strokes = args.strokes as StrokePath[]
      const canvas = picture.source as HTMLCanvasElement
      const checkPosition = () => {
        if (o.invalid() || !allowed(view, canvas) ||
            !sameRect(rectOf(canvas), picture.sourceRect) ||
            !sameRect(canvasPictureRect(canvas, picture.region), picture.rect)) {
          throw new WebUseActionError('stale_observation', '画布位置已变化，请重新观察并检查已完成的笔画')
        }
      }
      checkPosition()
      const before = sampleCanvas(canvas, picture.region)
      observation = undefined
      let completed = 0
      let interrupted = false
      try {
        for (const raw of strokes) {
          requireForeground(signal)
          checkPosition()
          const points = sampleStroke(raw, (x, y) => picturePoint(picture, x, y))
          const checkHit = (point: { x: number; y: number }) => {
            const receiver = hit(view, point.x, point.y)
            if (!modalAllows(view, canvas) || receiver !== canvas) {
              const x = ((point.x - picture.rect.left) / picture.rect.width).toFixed(3)
              const y = ((point.y - picture.rect.top) / picture.rect.height).toFixed(3)
              const label = receiver && receiver !== canvas ? clean(controlName(view, receiver), 32) : ''
              throw new WebUseActionError('canvas_obstructed',
                `当前截图的 (${x}, ${y}) 未命中画布${label ? '，命中「' + label + '」' : ''}。请避开遮挡或裁剪到可操作区域。`)
            }
          }
          points.forEach(checkHit)
          await stroke(view, canvas, points, signal, (point, frame) => {
            if (frame) checkPosition()
            checkHit(point)
          }, () => { interrupted = true })
          checkPosition()
          interrupted = false
          completed++
        }
      } catch (error) {
        signal.throwIfAborted()
        if (!completed && !interrupted) throw error
        return { performed: command, strokes: completed, observeAgain: true, code: 'partial_action',
          feedback: { status: 'unconfirmed', message: '笔画组中断，请观察已完成部分和可能留下的末笔后再继续' } }
      } finally {
        o.dispose()
      }
      await nextTick()
      await settle(signal)
      await settle(signal)
      const sent = { performed: 'stroke', strokes: completed }
      try {
        const afterView = surface()
        if (!sameSurface(view, afterView) || !allowed(afterView, canvas) ||
            !sameRect(canvasPictureRect(canvas, picture.region), picture.rect)) {
          throw Error('画布位置已变化，无法对比同一区域')
        }
        const { o: fresh } = remember(afterView)
        const after = sampleCanvas(canvas, picture.region)
        const pixels = pixelChanges(before, after)
        const next = { ...picture, sourceRect: rectOf(canvas), rect: after.rect, width: after.width, height: after.height }
        const image = await uploadReview(before, after, next, upload)
        current(surface(), fresh.id).picture = next
        return { ...sent, image, observationId: fresh.id, observeAgain: false,
          feedback: { status: pixels?.count ? 'changed' : 'unconfirmed', pixels,
            landingPoints: strokes.map(strokeStart), beforeImage: true } }
      } catch {
        signal.throwIfAborted()
        clear()
        return { ...sent, observeAgain: true, feedback: { status: 'unconfirmed',
          message: '已发送笔画，画布回看未能完成，请重新观察再决定下一步' } }
      }
    }
    const id = typeof args.target === 'string' ? args.target : ''
    const target = id ? getTarget(view, o, id) : undefined
    if (command === 'scroll') {
      clear()
      return scroll(view, target, o.elements.values(), Number(args.dx ?? 0), Number(args.dy ?? 0), signal)
    }
    const coordinate = (value: unknown) => {
      const [x, y] = Array.isArray(value) ? value : []
      if (o.picture) checkPicture(view, o.picture)
      return picturePoint(o.picture, x, y)
    }
    const focused = command === 'press' ? target ?? view.doc.activeElement : null
    const candidate = target ?? focused ?? undefined
    if (candidate) {
      await waitStable(view, candidate, signal)
      current(surface(), o.id)
      if (id && getTarget(view, o, id) !== candidate) {
        throw new WebUseActionError('stale_observation', '等待过程中目标已变化')
      }
    }
    const { element: el, point } = resolvePoint(view, candidate, candidate ? undefined :
      coordinate(command === 'drag' || command === 'swipe' ? args.from : [args.x, args.y]))
    const destination = command === 'drag' ? resolvePoint(view,
      id ? getTarget(view, o, String(args.destination)) : undefined, id ? undefined : coordinate(args.to)) : undefined
    requireForeground(signal)
    const review = startActionReview(view, el)
    try {
      const label = id ? [...controlContext(view, el).map(scope => scope.name), controlName(view, el)]
        .filter(Boolean).join(' / ').slice(0, 96) : undefined
      const expect = typeof args.expect === 'string' ? args.expect.trim() : undefined
      const key = (id ? review.identity.key : JSON.stringify([review.identity.key, args.x, args.y])) + command
      const clicking = command === 'tap' || command === 'double_tap'
      const previous = pendingTaps.get(key)
      if (clicking && previous && (previous.target === el || review.identity.contextual) &&
          sameSurface(view, previous.view) && previous.evidence === review.before) {
        throw new WebUseActionError('unchanged_retry', '上次点击结果未确认或页面报错，当前状态未变，请核对结果后再操作')
      }
      if (!clicking) clear()
      const value = command === 'fill' && typeof args.text === 'string' ? args.text : undefined
      const append = args.mode === 'append'
      const expectedValue = value !== undefined && append ? (controlValue(el) ?? '') + value : value
      const checkSurface = () => {
        requireForeground(signal)
        if (!sameSurface(view, surface())) throw new WebUseActionError('stale_observation', '手势执行时页面已变化')
      }
      let movement
      if (clicking) {
        await approachCursor(topPoint(view, point.x, point.y), signal, () => {
          requireForeground(signal)
          current(surface(), o.id)
          if (id && getTarget(view, o, id) !== el) throw new WebUseActionError('stale_observation', '点击前目标已变化')
          if (!id && o.picture) checkPicture(view, o.picture)
          clear()
          click(view, el, point.x, point.y, command === 'double_tap' ? 2 : 1)
        })
      } else if (command === 'hover') {
        hover(view, el, point)
      } else if (command === 'press' && typeof args.key === 'string') {
        press(view, el, args.key)
        moveCursor(view, point)
      }
      else if (destination) {
        await drag(view, el, destination.element, point, destination.point, signal, checkSurface)
      } else if (command === 'swipe') {
        const [from, to] = id ? swipeEndpoints(view, el, String(args.direction)) : [point, coordinate(args.to)]
        movement = await swipe(view, from, to, signal, checkSurface)
      } else if (value !== undefined) {
        fill(view, el, value, append)
        moveCursor(view, point)
      } else throw Error('不支持的网页动作')
      const { feedback: result, evidence } = await review.finish(signal, expect, expectedValue)
      if (!expect && movement && (movement.dx || movement.dy) && result.status !== 'rejected') result.status = 'confirmed'
      if (clicking) {
        if (evidence && (result.status === 'rejected' || (expect && result.status === 'unconfirmed'))) {
          pendingTaps.set(key, { view, target: el, evidence })
        } else pendingTaps.delete(key)
      }
      const requestedImage = args.reviewImage === true || (!id && !focused)
      const reviewVisually = o.picture && !expect && result.status === 'unconfirmed' && (clicking || command === 'press')
      const { picture, ...after } = requestedImage || reviewVisually
        ? await actionPicture(view, requestedImage ? o.picture : undefined, signal, upload) : { picture: undefined }
      let latest: Surface | undefined
      try { latest = surface() } catch { /* The action may have closed or switched the app. */ }
      const usable = result.status === 'confirmed' || (!expect && result.status !== 'rejected' &&
        (result.status === 'changed' || picture))
      const updated = usable && latest && sameSurface(view, latest) ? remember(latest) : undefined
      if (updated) updated.o.picture = picture
      return { performed: command, target: id || 'image', targetLabel: label,
        observeAgain: !updated, feedback: result, ...movement, ...after,
        observationId: updated?.o.id, elements: updated?.descriptions }
    } finally {
      if (observation === o) clear()
      review.dispose()
    }
  }
  return { execute, clear() { clear(); pendingTaps.clear() } }
}
