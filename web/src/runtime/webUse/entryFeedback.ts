import { appRuntime } from '../appRuntime'
import { executeWebUseAction } from '../channels'
import { watchCommandClicks } from './clickFeedback'
import { aimCursor, markEntry } from './cursor'
import { open, pointOnElement, reachablePoint, requireForeground, topPoint, visible, type Surface } from './dom'
import { guideArrival, navigationBefore } from './navigationFeedback'
import { modalAllows } from './semantics'

export const APP_ENTRY = '[data-web-use-dock] [data-web-use-app]'
const COMMAND_ENTRY = '[data-web-use-command]'

export async function openWithGuide(appId: string, signal: AbortSignal) {
  if (appRuntime.state.activeId === appId && appRuntime.runs.get(appId)?.focused) return { ...await open(appId, signal), pointerSource: 'none' }
  const point = await aimCursor(() => {
    const points = [...document.querySelectorAll<HTMLElement>(APP_ENTRY)]
      .filter(el => el.dataset.webUseApp === appId)
      .map(el => pointOnElement(el, (x, y) => document.elementFromPoint(x, y)))
      .filter(point => point !== null)
    return points.length === 1 ? points[0] : undefined
  }, signal)
  requireForeground(signal)
  if (point) markEntry(point)
  return { ...await open(appId, signal), pointerSource: point ? 'app_entry' : 'none' }
}

// Match explicit scalar arguments such as a row ID. Ambiguous entries stay unmarked.
function matchesArgs(el: HTMLElement, input: Record<string, unknown>) {
  try {
    const args: unknown = JSON.parse(el.dataset.webUseCommandArgs ?? '')
    if (!args || typeof args !== 'object' || Array.isArray(args)) return false
    const pairs = Object.entries(args)
    return pairs.length > 0 && pairs.every(([key, value]) =>
      (value === null || ['string', 'boolean', 'number'].includes(typeof value)) &&
      Object.prototype.hasOwnProperty.call(input, key) && Object.is(value, input[key]))
  } catch {
    return false
  }
}

export async function runAppAction(view: Surface, name: string, input: Record<string, unknown>,
                                  signal: AbortSignal, beforeRun: () => void) {
  const point = await aimCursor(() => {
    const candidates = [...view.root.querySelectorAll<HTMLElement>(COMMAND_ENTRY)]
      .filter(el => el.dataset.webUseCommand === name && visible(view, el) && modalAllows(view, el))
      .flatMap(el => {
        const point = reachablePoint(view, el)
        return point ? [{ el, point }] : []
      })
    const specific = candidates.filter(({ el }) => matchesArgs(el, input))
    const matches = specific.length ? specific : candidates.filter(({ el }) => el.dataset.webUseCommandArgs === undefined)
    const target = matches.length === 1 ? matches[0].point : undefined
    return target && topPoint(view, target.x, target.y)
  }, signal)
  requireForeground(signal)
  beforeRun()
  if (point) markEntry(point)
  const before = navigationBefore(view)
  let clicked = false
  const stopClickFeedback = watchCommandClicks(view, signal, () => { clicked = true })
  try {
    const result: unknown = await executeWebUseAction(view.appId, name, input, signal)
    requireForeground(signal)
    if (result === undefined) throw Error('应用未确认动作结果，请重新观察')
    const arrived = !clicked && await guideArrival(view, before, signal, () => clicked)
    const pointerSource = clicked ? 'click' : arrived ? 'navigation' : point ? 'command_entry' : 'none'
    if (JSON.stringify(result).length > 8192) throw Error('应用结果过大，请重新观察并核对')
    return { performed: 'app_action', result, observeAgain: true, pointerSource }
  } finally {
    stopClickFeedback()
  }
}
