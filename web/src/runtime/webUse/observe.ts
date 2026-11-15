import { MAIN_CANVAS, PRIVATE, hit, scrollable, styleOf, visible, type Surface } from './dom'
import { clean, controlContext, controlName, controlState, controlValue, identify, type Identity, type Scope } from './semantics'

const NATIVE = 'button,summary,a[href],input:not([type=hidden]),textarea,select,canvas,[draggable=true],[data-web-use-target]'
const EDITABLE = '[contenteditable]:not([contenteditable="false"])'
const TEXT_INPUT = new Set(['text', 'search', 'email', 'url', 'tel', 'number'])
const INTERACTIVE_ROLES = new Set([
  'button', 'link', 'checkbox', 'radio', 'switch', 'tab', 'menuitem',
  'menuitemcheckbox', 'menuitemradio', 'option', 'slider', 'spinbutton',
  'textbox', 'searchbox', 'combobox', 'treeitem', 'gridcell',
])
const MAX_CONTROLS = 90
const MAX_SCROLL = 16

export type ElementDescription = {
  id: string
  role: string
  label: string
  tag?: string
  editable?: boolean
  scrollable?: boolean
  primaryCanvas?: boolean
  name?: string
  context?: Scope[]
  state?: Record<string, string | boolean>
}

export function writable(el: Element) {
  if (el.matches(':disabled,[readonly],[aria-disabled=true],[aria-readonly=true]')) return false
  if (el.matches(EDITABLE)) return !el.querySelector(PRIVATE)
  return el.tagName === 'TEXTAREA' ||
    (el.tagName === 'INPUT' && TEXT_INPUT.has((el as HTMLInputElement).type))
}

function isStrong(el: Element) {
  if (el.matches(NATIVE) || el.matches(EDITABLE)) return true
  const role = el.getAttribute('role')
  if (role && INTERACTIVE_ROLES.has(role)) return true
  if (el.hasAttribute('tabindex') && (el as HTMLElement).tabIndex >= 0) return true
  if (el.hasAttribute('onclick')) return true
  return typeof (el as HTMLElement).onclick === 'function'
}

function isWeak(view: Surface, el: Element, style: CSSStyleDeclaration) {
  if (el.matches('html,body') || style.cursor !== 'pointer' || style.pointerEvents === 'none') {
    return false
  }
  // A span inside a real button inherits cursor:pointer; don't report it twice.
  for (let parent = el.parentElement; parent && parent !== view.root; parent = parent.parentElement) {
    if (isStrong(parent)) return false
  }
  return true
}

function hasWeakAncestor(view: Surface, el: Element, weak: Set<Element>) {
  for (let parent = el.parentElement; parent && parent !== view.root; parent = parent.parentElement) {
    if (weak.has(parent)) return true
  }
  return false
}

function roleOf(el: Element, weak: boolean, editable: boolean) {
  const explicit = el.getAttribute('role')
  if (explicit) return explicit
  if (editable) return 'textbox'
  if (el.tagName === 'BUTTON') return 'button'
  if (el.tagName === 'A') return 'link'
  if (el.tagName === 'SELECT') return 'combobox'
  if (el.tagName === 'CANVAS') return 'canvas'
  return weak ? 'clickable' : el.tagName.toLowerCase()
}

export function scan(view: Surface) {
  const elements = new Map<string, Element>()
  const identities = new Map<string, Identity>()
  const descriptions: ElementDescription[] = []
  const weak = new Set<Element>()
  let controls = 0
  let scrolls = 0
  let bytes = 0
  const encoder = new TextEncoder()
  const walk = view.doc.createTreeWalker(view.root, NodeFilter.SHOW_ELEMENT)

  for (let node = walk.nextNode(), i = 0;
       node && i < 6000 && (controls < MAX_CONTROLS || scrolls < MAX_SCROLL);
       i++, node = walk.nextNode()) {
    const el = node as Element
    if (el === view.root) continue
    const style = styleOf(view, el)
    if (!visible(view, el, style)) continue
    const canScroll = scrollable(el, style)
    const strong = isStrong(el)
    const clickable = !strong && isWeak(view, el, style)
    if (strong || clickable || canScroll) {
      if (clickable && hasWeakAncestor(view, el, weak)) continue
      if ((strong || clickable) && controls >= MAX_CONTROLS) continue
      if (canScroll && scrolls >= MAX_SCROLL) continue
      const id = 'e' + (i + 1)
      const editable = writable(el)
      const name = controlName(view, el)
      const value = controlValue(el)
      const context = controlContext(view, el)
      const state = controlState(el)
      const description = {
        id,
        role: roleOf(el, clickable, editable),
        label: clean(name && value ? `${name} = ${value}` : name || value || '', 160),
        name: name || undefined,
        context: context.length ? context : undefined,
        state: Object.keys(state).length ? state : undefined,
        tag: el.tagName.toLowerCase(),
        editable: editable || undefined,
        scrollable: canScroll || undefined,
        primaryCanvas: el.matches(MAIN_CANVAS) || undefined,
      }
      bytes += encoder.encode(JSON.stringify(description)).length + 1
      if (bytes > 32000) break
      elements.set(id, el)
      identities.set(id, identify(view, el, name, context))
      descriptions.push(description)
      if (strong || clickable) controls++
      if (canScroll) scrolls++
      if (clickable) weak.add(el)
    }
  }
  return { elements, descriptions, identities }
}

export function visibleText(view: Surface) {
  const walker = view.doc.createTreeWalker(view.root, NodeFilter.SHOW_TEXT)
  const lines: string[] = []
  let length = 0
  for (let i = 0, node = walker.nextNode(); node && i < 1200 && length < 2200; node = walker.nextNode(), i++) {
    const value = node.textContent?.replace(/\s+/g, ' ').trim()
    const el = node.parentElement
    if (!value || !el || el.closest(`script,style,textarea,${EDITABLE}`) || !visible(view, el)) continue
    const range = view.doc.createRange()
    range.selectNodeContents(node)
    const rect = range.getBoundingClientRect()
    if (!rect.width || !rect.height || !hit(view, (rect.left + rect.right) / 2, (rect.top + rect.bottom) / 2)) continue
    const chunk = value.slice(0, 150)
    lines.push(chunk)
    length += chunk.length + 1
  }
  return lines.join('\n').slice(0, 2200)
}
