// Navigation caused by a command has a destination but no physical click.
import { aimCursor, arrivalLabel, markEntry } from './cursor'
import { allowed, PRIVATE, reachablePoint, requireForeground, settle, surface, topPoint, visible, type Surface } from './dom'
import { controlName, modalAllows } from './semantics'

const NAV = 'nav,[role="navigation"]'
const TAB = '[role="tab"]'
const CONTROL = 'button,a[href],[role="link"],[role="button"],[role="tab"]'
const SELECTED = '[aria-current]:not([aria-current="false"]):not([aria-current=""]),[role="tab"][aria-selected="true"],.active'

function label(el: Element) {
  // Hidden navigation can corroborate a visible tab, but private content cannot.
  if (el.closest(PRIVATE) || el.querySelector(PRIVATE)) return ''
  return (el.getAttribute('aria-label') || el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 120)
}

function selectionKey(el: Element) {
  return JSON.stringify([!!el.closest(NAV), el.getAttribute('href'), label(el)])
}

function selectedControls(view: Surface) {
  return [...view.root.querySelectorAll(SELECTED)].filter(el => el.matches(CONTROL) && allowed(view, el))
}

export function navigationBefore(view: Surface) {
  return { frameUrl: view.frame ? view.doc.URL : '', selected: new Set(selectedControls(view).map(selectionKey)) }
}

// Plain button strips sometimes mirror the sidebar without ARIA roles. Require
// the same ordered group and selected item, not just one matching label.
function groupKey(el: Element) {
  const peers = Array.from(el.parentElement?.children ?? []).filter(item => item.matches(CONTROL))
  const names = peers.map(label)
  return peers.length >= 2 && names.every(Boolean) && new Set(names).size === names.length
    ? JSON.stringify([peers.indexOf(el), names]) : undefined
}

function destination(view: Surface, previous: Set<string>, urls: URL[]) {
  const selected = selectedControls(view).filter(el => !previous.has(selectionKey(el)))
  const navigation = selected.filter(el => el.closest(NAV))
  const tab = selected.filter(el => el.matches(TAB))
  const exact = [...view.root.querySelectorAll('a[href]')].filter(el => {
    const href = el.getAttribute('href')?.trim()
    if (!href || href === '#') return false
    try {
      const base = view.frame ? view.doc.baseURI : new URL(view.route, location.origin).href
      return urls.some(url => new URL(href, base).href === url.href)
    } catch { return false }
  })
  const groups = new Set(navigation.map(groupKey).filter(Boolean))
  const mirror = selected.filter(el => {
    if (!groups.size || el.closest(NAV)) return false
    const key = groupKey(el)
    return key !== undefined && groups.has(key)
  })
  for (const tier of [exact.filter(el => el.closest(NAV)), exact, navigation, tab, mirror]) {
    const targets = tier.filter(el => visible(view, el) && modalAllows(view, el) && reachablePoint(view, el))
    if (targets.length) return targets.length === 1 ? targets[0] : undefined
  }
}

export async function guideArrival(original: Surface, before: ReturnType<typeof navigationBefore>,
                                   signal: AbortSignal, clicked: () => boolean) {
  function current() {
    if (clicked()) return
    try {
      const view = surface()
      if (view.appId === original.appId && view.key === original.key) return view
    } catch { /* A closed, loading or inaccessible app has no usable destination. */ }
  }
  const started = performance.now()
  let routedAt: number | undefined
  let previousTarget: Element | undefined
  do {
    await settle(signal)
    requireForeground(signal)
    const view = current()
    if (!view) return false
    const urls: URL[] = []
    if (view.route !== original.route) urls.push(new URL(view.route, location.origin))
    if (view.frame && view.doc.URL !== before.frameUrl) urls.push(new URL(view.doc.URL))
    if (urls.length) {
      arrivalLabel.value = ''
      routedAt ??= performance.now()
      const el = destination(view, before.selected, urls)
      // Give the new route and the DOM two matching frames to settle together.
      if (el && el === previousTarget) {
        const frameUrl = view.frame && view.doc.URL
        const point = await aimCursor(() => {
          const latest = current()
          if (!latest || latest.route !== view.route || latest.doc !== view.doc ||
              (frameUrl && latest.doc.URL !== frameUrl) ||
              !visible(latest, el) || !modalAllows(latest, el)) return
          const local = reachablePoint(latest, el)
          return local ? topPoint(latest, local.x, local.y) : undefined
        }, signal)
        requireForeground(signal)
        if (point && !clicked() && destination(view, before.selected, urls) === el) {
          markEntry(point, controlName(view, el))
          return true
        }
        return false
      }
      previousTarget = el
    }
  } while (performance.now() < (routedAt === undefined ? started + 100 : routedAt + 450))
  return false
}
