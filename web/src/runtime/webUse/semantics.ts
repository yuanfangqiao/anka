import { PRIVATE, allowed, visible, type Surface } from './dom'
import { WebUseActionError } from './errors'

const CONTEXT = 'dialog,[role=dialog],[role=alertdialog],tr,[role=row],li,[role=listitem],fieldset,[role=group],form,article,section'
const HEADINGS = 'h1,h2,h3,h4,h5,h6,[role=heading]'
const STATES = ['selected', 'checked', 'pressed', 'expanded', 'current', 'disabled', 'invalid'] as const
export const clean = (text: string, limit = 120) => text.replace(/\s+/g, ' ').trim().slice(0, limit)

export function publicText(view: Surface, root: Element) {
  if (!allowed(view, root)) return ''
  const walk = view.doc.createTreeWalker(root, NodeFilter.SHOW_TEXT)
  let text = ''
  for (let i = 0, node = walk.nextNode(); node && i < 120 && text.length < 200; i++, node = walk.nextNode()) {
    const parent = node.parentElement
    if (parent && !parent.closest('script,style') && visible(view, parent)) text += ' ' + node.textContent
  }
  return clean(text)
}

function explicitName(view: Surface, el: Element) {
  const labels = el.getAttribute('aria-labelledby')?.trim().split(/\s+/).slice(0, 4) ?? []
  const referenced = labels.map(id => {
    const label = view.doc.getElementById(id)
    return label ? publicText(view, label) : ''
  }).filter(Boolean).join(' ')
  return clean(referenced || el.getAttribute('aria-label') || '')
}

export function controlName(view: Surface, el: Element) {
  const label = (el as HTMLInputElement).labels?.[0]
  const named = explicitName(view, el) || (label ? publicText(view, label) : '') ||
    el.getAttribute('alt') || el.getAttribute('title') || el.getAttribute('placeholder')
  if (named) return clean(named)
  if (el.matches('input,textarea,select,[contenteditable]:not([contenteditable=false])')) return ''
  return el.tagName === 'CANVAS' ? clean(el.id || el.getAttribute('class') || 'canvas') : publicText(view, el)
}

export function controlValue(el: Element) {
  if (el.matches('input[type=checkbox],input[type=radio]')) return (el as HTMLInputElement).checked ? 'checked' : 'unchecked'
  if (el.matches('input,textarea,select')) return (el as HTMLInputElement).value
  if (el.matches('[contenteditable]:not([contenteditable="false"])') && !el.querySelector(PRIVATE)) {
    return (el as HTMLElement).innerText
  }
  return undefined
}

export function controlState(el: Element) {
  const state: Record<string, string | boolean> = {}
  for (const key of STATES) {
    const value = el.getAttribute('aria-' + key)
    if (value !== null) state[key] = clean(value, 24)
  }
  if (el.matches(':disabled')) state.disabled = true
  if (el.matches('input[type=checkbox],input[type=radio]')) state.checked = (el as HTMLInputElement).checked
  if (el.matches('summary') && el.parentElement?.matches('details')) state.expanded = el.parentElement.hasAttribute('open')
  return state
}

export type Scope = { role: string; name: string }
export function controlContext(view: Surface, el: Element): Scope[] {
  const scopes: Scope[] = []
  for (let ancestor = el.parentElement; ancestor && ancestor !== view.root && scopes.length < 3;
       ancestor = ancestor.parentElement) {
    const child = [...ancestor.children].find(item => item.matches(HEADINGS + ',legend') && visible(view, item))
    if (!ancestor.matches(CONTEXT) && !child) continue
    const role = ancestor.getAttribute('role') || ({ TR: 'row', LI: 'listitem', DIALOG: 'dialog' }[ancestor.tagName]) ||
      ancestor.tagName.toLowerCase()
    const rowLabel = role === 'row'
      ? ancestor.querySelector(':scope > [role=rowheader],:scope > th,:scope > td:first-child,:scope > [role=cell]:first-child')
      : null
    const label = rowLabel ?? child
    const name = explicitName(view, ancestor) || (label ? publicText(view, label) : '') ||
      (role === 'listitem' ? publicText(view, ancestor) : '')
    if (name || role === 'dialog' || role === 'alertdialog') scopes.unshift({ role, name })
  }
  return scopes
}

export type Identity = { key: string; contextual: boolean }
export function identify(view: Surface, el: Element, name = controlName(view, el), context = controlContext(view, el)): Identity {
  return {
    key: JSON.stringify([el.id, el.tagName, el.getAttribute('role'), el.getAttribute('type'), name, context]),
    contextual: Boolean(el.id || (name && context.some(scope => scope.name))),
  }
}

export function resolveTarget(view: Surface, original: Element | undefined, identity: Identity | undefined,
                              findCandidates: () => Iterable<Element>) {
  if (original && identity && visible(view, original) && identify(view, original).key === identity.key) return original
  if (identity?.contextual) {
    const matches = [...findCandidates()].filter(el => identify(view, el).key === identity.key)
    if (matches.length === 1) return matches[0]
  }
  throw new WebUseActionError('stale_observation', '目标或所属区域已变化，请重新观察')
}

export function modalAllows(view: Surface, el: Element) {
  const modals = [...view.root.querySelectorAll('dialog:modal,[aria-modal=true]')].filter(item => visible(view, item))
  return !modals.length || modals[modals.length - 1].contains(el)
}
