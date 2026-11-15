import assert from 'node:assert/strict'

export async function checkQuickdrawFreehand(context, page, base, viewport, snapshot) {
  const selector = 'iframe[data-web-use-frame="anka-quickdraw"]'
  const frame = page.frameLocator(selector)
  const dialog = page.getByRole('region', { name: 'Anka 对话窗口' })
  const pause = page.getByRole('button', { name: '接管', exact: true })
  const resume = page.getByRole('button', { name: '继续', exact: true })
  const readDrawing = () => frame.locator('body').evaluate(() => {
    const index = JSON.parse(localStorage.getItem('quickdraw-files'))
    const snapshot = JSON.parse(localStorage.getItem('quickdraw-file:' + index.current) || '{}')
    return { id: index.current, files: index.files.length, name: index.files.find(file => file.id === index.current).name,
      next: snapshot.freehand?.next, pending: snapshot.freehand?.pending,
      records: window.__qd.store.shapes().filter(shape => shape.type === 'draw').map(shape => shape.id) }
  })

  async function send(message) {
    const orb = page.locator('.agent-orb')
    await orb.waitFor()
    const box = await orb.boundingBox()
    await page.mouse.click(box.x + box.width * .5, box.y + box.height * .15)
    await dialog.waitFor()
    const toggle = dialog.getByRole('button', { name: '网页操作', exact: true })
    if (await toggle.getAttribute('aria-pressed') !== 'true') await toggle.click()
    await dialog.getByText('网页操作已开', { exact: true }).waitFor()
    await dialog.getByPlaceholder(/给 Agent 发条消息/).fill(message)
    const response = page.waitForResponse(res => res.url().endsWith('/api/chat') && res.request().method() === 'POST')
    await dialog.getByRole('button', { name: '发送', exact: true }).click()
    const started = await response
    assert.equal(started.status(), 200, await started.text())
    return started.json()
  }

  async function readEvents(run) {
    const stream = await context.request.get(base + '/api/runs/' + run.run_id + '/stream', { timeout: 20_000 })
    return (await stream.text()).split('\n').filter(line => line.startsWith('data: '))
      .map(line => JSON.parse(line.slice(6)))
  }

  function assertReply(events, text) {
    assert.ok(events.some(event => event.type === 'text_delta' && event.content.includes(text)),
      JSON.stringify(events.filter(event => event.type === 'error' || event.type === 'tool_result')))
    assert.equal(events.at(-1)?.type, 'done')
  }

  // Keep the complete dock dialog mounted throughout, as in the reported failure.
  await page.goto(base + '/app/anka-quickdraw')
  await frame.locator('#sync-status[data-state="online"]').waitFor()
  await page.evaluate(() => {
    window.dockScrolls = 0
    window.addEventListener('scroll', event => {
      if (event.target.closest?.('.agent-dialog')) window.dockScrolls++
    }, true)
  })
  let canvasImages = 0
  let targetScroll
  page.on('websocket', ws => {
    if (!ws.url().includes('/api/web-use/ws')) return
    ws.on('framesent', ({ payload }) => {
      const message = JSON.parse(payload.toString())
      if (message.data?.image?.source !== 'canvas' || ++canvasImages !== 2) return
      targetScroll = frame.locator('body').evaluate(async body => {
        const scroller = document.createElement('div')
        const content = document.createElement('div')
        Object.assign(scroller.style, { position: 'absolute', left: '0', top: '0',
          width: '20px', height: '10px', opacity: '0', pointerEvents: 'none', overflowY: 'scroll' })
        content.style.height = '100px'
        scroller.append(content)
        body.append(scroller)
        let didScroll = false
        scroller.addEventListener('scroll', () => { didScroll = true }, { once: true })
        scroller.scrollTop = 20
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))
        scroller.remove()
        return didScroll
      })
    })
  })
  const before = await readDrawing()
  const observation = await readEvents(await send('画布观察回归'))
  assert.ok(await targetScroll, '画板 iframe 内部发生了滚动')
  assertReply(observation, '画布观察回归通过')
  assert.ok(await page.evaluate(() => window.dockScrolls > 0))
  assert.equal((await readDrawing()).records.length, before.records.length + 1)
  const repeats = await readEvents(await send('重复绘制错误回归'))
  assertReply(repeats, '多次尝试遇到同一问题')
  assert.equal(repeats.filter(event => event.type === 'tool_call' && event.tool === 'web_stroke').length, 3)

  const waitForStrokes = count => page.waitForFunction(({ selector, count }) => {
    const records = document.querySelector(selector)?.contentWindow?.__qd?.store.shapes()
    return records?.filter(record => record.id.includes('-freehand-')).length >= count
  }, { selector, count })
  const run = await send('用 Quickdraw 新开画板，批量绘制一只猫抓老鼠，逐笔播放')
  await waitForStrokes(2)
  await pause.click()
  await resume.waitFor()
  await page.waitForTimeout(180)
  const interrupted = await readDrawing()
  assert.ok(interrupted.next >= 2 && interrupted.next < 24)
  await page.waitForTimeout(350)
  assert.deepEqual((await readDrawing()).records, interrupted.records)
  await resume.click()
  await waitForStrokes(interrupted.next + 2)
  await pause.click()
  await resume.waitFor()
  await page.waitForTimeout(180)
  const resumed = await readDrawing()
  assert.equal(resumed.id, interrupted.id)
  assert.ok(resumed.next > interrupted.next && resumed.next < 24)
  assert.deepEqual(resumed.records.slice(0, interrupted.next), interrupted.records)
  await page.getByRole('button', { name: '结束', exact: true }).click()
  const events = await readEvents(run)
  assert.equal(events.at(-1)?.type, 'done')
  assert.ok(events.some(event => event.type === 'stopped'))
  assert.ok(events.some(event => event.type === 'tool_result' && event.trace?.code === 'resume_required'))
  await page.reload()
  await frame.locator('#sync-status[data-state="online"]').waitFor()
  assert.deepEqual((await readDrawing()).records, resumed.records)
  assertReply(await readEvents(await send('继续')), '猫抓老鼠已画完')
  const finished = await readDrawing()
  assert.equal(finished.id, interrupted.id)
  assert.equal(finished.files, before.files + 1)
  assert.equal(finished.name, '猫抓老鼠')
  assert.equal(finished.next, 24)
  assert.deepEqual(finished.records, Array.from({ length: 24 }, (_, i) => 'shape:' + finished.id + '-freehand-' + i))
  await page.waitForFunction(selector => {
    const win = document.querySelector(selector)?.contentWindow
    const index = JSON.parse(win?.localStorage.getItem('quickdraw-files') || '{}')
    const saved = JSON.parse(win?.localStorage.getItem('quickdraw-file:' + index.current) || '{}')
    return saved.freehand?.pending.length === 0
  }, selector)
  await snapshot(page, viewport.width, '逐笔绘制')
  await page.reload()
  await frame.locator('#sync-status[data-state="online"]').waitFor()
  assert.deepEqual((await readDrawing()).records, finished.records)
  assertReply(await readEvents(await send('继续')), '猫抓老鼠已画完')
  assert.equal((await readDrawing()).id, finished.id)
  assert.equal((await readDrawing()).files, finished.files)
  console.log('PASS ' + viewport.width + '：对话滚动、应用滚动、错误收尾、猫抓老鼠逐笔暂停继续与刷新核对')
}
