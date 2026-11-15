import { nextTick } from 'vue'
import { allowed, requireForeground, surface, visible, type Surface } from './dom'
import { scan, visibleText } from './observe'
import { clean, controlName, controlState, controlValue, identify, publicText } from './semantics'

const DIALOG = 'dialog[open],[role=dialog],[role=alertdialog]'
const SIGNALS = DIALOG + ',[role=alert],[role=status],[aria-live]:not([aria-live=off])'
const ERROR_TEXT = /(?:保存|提交|操作|请求|验证).{0,12}(?:失败|错误)|必填|无效|权限不足|无法(?:保存|提交)|(?:\b(?:failed|failure|error|invalid)\b)/i

function sample(view: Surface, target?: Element) {
  const notices = [...view.root.querySelectorAll(SIGNALS)].slice(0, 48)
    .filter(el => visible(view, el))
    .map(el => el.matches(DIALOG) ? controlName(view, el) : publicText(view, el) || controlName(view, el))
    .filter(Boolean)
  const control = target && allowed(view, target) && visible(view, target) ? target : undefined
  const value = control && controlValue(control)
  const area = target?.closest(DIALOG + ',form') ?? view.root
  const fields = [...area.querySelectorAll('input,textarea,select,[contenteditable=true]')].slice(0, 40)
    .filter(el => visible(view, el))
    .map(el => [controlName(view, el), controlValue(el)?.slice(0, 400)])
  return { route: view.route, text: visibleText(view).split('\n').filter(Boolean),
    notices, fields, value, state: control ? controlState(control) : {} }
}

export function wait(ms: number, signal: AbortSignal) {
  signal.throwIfAborted()
  return new Promise<void>((resolve, reject) => {
    const timer = window.setTimeout(() => { signal.removeEventListener('abort', abort); resolve() }, ms)
    function abort() { window.clearTimeout(timer); reject(signal.reason) }
    signal.addEventListener('abort', abort, { once: true })
  })
}

export function startActionReview(view: Surface, target: Element) {
  const before = sample(view, target)
  const controls = (view: Surface) => JSON.stringify(scan(view).descriptions.map(({ id: _id, ...item }) => item))
  const beforeControls = controls(view)
  const identity = identify(view, target)
  const invalid: string[] = []
  const form = target.closest('form') ?? (target as HTMLButtonElement).form
  const onInvalid = (event: Event) => {
    const el = event.target as HTMLInputElement | null
    if (!el || !allowed(view, el) || (el !== target && (!form || el.form !== form))) return
    if (el.validationMessage) invalid.push(clean(el.validationMessage))
  }
  view.root.addEventListener('invalid', onInvalid, true)

  async function finish(signal: AbortSignal, expect?: string, filled?: string) {
    const deadline = performance.now() + (expect ? 2200 : 420)
    const wasPresent = expect ? [...before.text, ...before.notices].some(line => line.includes(expect)) : false
    let latest = before
    let available = false
    let observedExpectation = false
    let errors: string[] = []
    let reviewedSurface: Surface | undefined
    await nextTick()
    do {
      requireForeground(signal)
      let current: Surface | undefined
      try { current = surface() } catch { /* Navigation may still be loading. */ }
      available = current?.appId === view.appId
      if (available && current) {
        reviewedSurface = current
        const sameTarget = current.doc === view.doc &&
          (filled === undefined || (allowed(current, target) && identify(current, target).key === identity.key))
        latest = sample(current, sameTarget ? target : undefined)
        const added = latest.text.filter(line => !before.text.includes(line))
        const notices = latest.notices.filter(line => !before.notices.includes(line))
        errors = [...new Set([...invalid, ...[...notices, ...added].filter(line => ERROR_TEXT.test(line))])].slice(0, 5)
        if (before.state.invalid !== 'true' && latest.state.invalid === 'true' && !errors.length) {
          errors.push('目标控件被标记为无效')
        }
        observedExpectation = Boolean(expect && !wasPresent &&
          [...latest.text, ...latest.notices].some(line => line.includes(expect)))
        if (errors.length || observedExpectation) break
      }
      await wait(Math.min(65, Math.max(0, deadline - performance.now())), signal)
    } while (performance.now() < deadline)

    const addedText = available ? latest.text.filter(line => !before.text.includes(line)).slice(0, 8) : []
    const removedText = available ? before.text.filter(line => !latest.text.includes(line)).slice(0, 5) : []
    const notices = available ? latest.notices.filter(line => !before.notices.includes(line)).slice(0, 6) : []
    const stateChanged = available && JSON.stringify(before.state) !== JSON.stringify(latest.state)
    const valueChanged = available && before.value !== latest.value && latest.value !== undefined
    const valueMatches = filled === undefined || latest.value?.replace(/\r\n/g, '\n') === filled.replace(/\r\n/g, '\n')
    const confirmed = available && valueMatches && (expect ? observedExpectation : filled !== undefined)
    const latestControls = available && reviewedSurface ? controls(reviewedSurface) : undefined
    const controlsChanged = latestControls !== undefined && latestControls !== beforeControls
    const changed = available && (latest.route !== before.route || addedText.length > 0 || removedText.length > 0 ||
      notices.length > 0 || valueChanged || stateChanged || controlsChanged)
    const feedback = {
      status: errors.length ? 'rejected' : confirmed ? 'confirmed'
        : expect || filled !== undefined ? 'unconfirmed' : changed ? 'changed' : 'unconfirmed',
      expectation: expect ? { text: expect, observed: observedExpectation } : undefined,
      valueMatches: filled !== undefined && available ? valueMatches : undefined,
      value: valueChanged || (filled !== undefined && available) ? latest.value?.slice(0, 200) : undefined,
      state: stateChanged ? latest.state : undefined,
      route: available && latest.route !== before.route ? latest.route : undefined,
      addedText, removedText, notices, errors,
    }
    return { feedback, evidence: available ? JSON.stringify([latest, latestControls]) : undefined }
  }
  return { finish, identity, before: JSON.stringify([before, beforeControls]),
    dispose: () => view.root.removeEventListener('invalid', onInvalid, true) }
}
