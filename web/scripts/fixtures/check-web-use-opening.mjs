import assert from 'node:assert/strict'

export async function checkOpeningPointer(page) {
  let firstCommandArrived
  const firstCommand = new Promise(resolve => { firstCommandArrived = resolve })
  const replies = new Set()
  page.on('websocket', ws => {
    if (!ws.url().includes('/api/web-use/ws')) return
    ws.on('framereceived', ({ payload }) => {
      const msg = JSON.parse(payload.toString())
      if (msg.type === 'command') firstCommandArrived(msg.id)
    })
    ws.on('framesent', ({ payload }) => {
      const msg = JSON.parse(payload.toString())
      if (msg.type === 'result') replies.add(msg.id)
    })
  })

  // Delay only the initial chat reply. The WS dispatch can reach the browser first.
  let repliedBeforeRun
  await page.route('**/api/chat', async route => {
    const response = await route.fetch()
    const id = await firstCommand
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    repliedBeforeRun = replies.has(id)
    await route.fulfill({ response })
  }, { times: 1 })
  await page.addInitScript(() => {
    if (window !== window.top) return
    const opening = window.openingPointer = {}
    const point = element => {
      const { x, y } = element.getBoundingClientRect()
      return { x, y }
    }
    const observer = new MutationObserver(() => {
      const cursor = document.querySelector('.agent-web-cursor')
      if (cursor?.hasAttribute('data-waiting')) opening.waiting ??= point(cursor)
      if (cursor?.hasAttribute('data-aiming')) opening.aiming ??= point(cursor)
      const click = document.querySelector('.agent-web-click')
      if (cursor && click) {
        opening.clicked = { cursor: point(cursor), click: point(click) }
        observer.disconnect()
      }
    })
    observer.observe(document, { childList: true, subtree: true, attributes: true, attributeFilter: ['data-aiming'] })
  })

  return async () => {
    assert.equal(repliedBeforeRun, false, '初始 HTTP 还未绑定任务时，提前收到的 WebSocket 命令必须等待')
    const { waiting, aiming, clicked } = await page.evaluate(() => window.openingPointer)
    assert.ok(waiting && aiming, '第一次有落点前应显示待命指针，再开始移动')
    assert.ok(Math.hypot(waiting.x - aiming.x, waiting.y - aiming.y) < 1, '光标从状态栏的真实位置起步')
    assert.ok(clicked, '首个真实点击有光圈')
    assert.deepEqual(clicked.cursor, clicked.click, '首个点击的光标与光圈对齐')
  }
}
