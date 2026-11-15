import { rectOf, type Surface } from './dom'

const near = (a: number, b: number) => Math.abs(a - b) < 2
export const sameRect = (a: ReturnType<typeof rectOf>, b: ReturnType<typeof rectOf>) =>
  near(a.left, b.left) && near(a.top, b.top) && near(a.width, b.width) && near(a.height, b.height)

export function sameSurface(a: Surface, b: Surface) {
  return a.key === b.key && a.doc === b.doc && a.route === b.route &&
    a.appId === b.appId && a.root === b.root
}

export function track(view: Surface) {
  let invalidated = false
  const invalidate = () => { invalidated = true }
  const placement = view.frame ?? view.host
  const bounds = rectOf(placement)
  const affectsView = (target: EventTarget | null) => {
    if (!target || !('nodeType' in target)) return false
    const node = target as Node
    return node === view.doc || view.root.contains(node) || node.contains(placement)
  }
  const scroll = (event: Event) => { if (affectsView(event.target)) invalidate() }
  const userInput = (event: Event) => {
    if (event.isTrusted && affectsView(event.target)) invalidate()
  }
  // Resolve DOM identities again at execution time. Application revisions,
  // viewport changes and user input invalidate the entire observation.
  const mutations = new MutationObserver(invalidate)
  mutations.observe(view.root, { subtree: true, attributes: true,
    attributeFilter: ['data-web-use-revision'] })
  const windows = new Set([window, view.doc.defaultView!])
  for (const win of windows) {
    win.addEventListener('scroll', scroll, true)
    win.addEventListener('resize', invalidate)
    win.addEventListener('pointerdown', userInput, true)
    win.addEventListener('keydown', userInput, true)
    win.addEventListener('input', userInput, true)
  }
  view.frame?.addEventListener('load', invalidate)
  return {
    invalid: () => invalidated || mutations.takeRecords().length !== 0 || !sameRect(bounds, rectOf(placement)),
    dispose() {
      mutations.disconnect()
      for (const win of windows) {
        win.removeEventListener('scroll', scroll, true)
        win.removeEventListener('resize', invalidate)
        win.removeEventListener('pointerdown', userInput, true)
        win.removeEventListener('keydown', userInput, true)
        win.removeEventListener('input', userInput, true)
      }
      view.frame?.removeEventListener('load', invalidate)
    },
  }
}
