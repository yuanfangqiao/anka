import assert from 'node:assert/strict'

export async function checkWebUsePrecision(context, page, base, viewport) {
  let reordering
  const frame = page.frameLocator('iframe[data-web-use-frame="web-use-precision"]')
  page.on('websocket', ws => {
    if (!ws.url().includes('/api/web-use/ws')) return
    ws.on('framesent', ({ payload }) => {
      const result = JSON.parse(payload.toString()).data
      if (reordering || result?.appId !== 'web-use-precision' || !result.elements) return
      reordering = page.locator('iframe[data-web-use-frame="web-use-precision"]').evaluate(iframe => {
        const body = iframe.contentDocument.querySelector('tbody')
        const originalWidth = iframe.getBoundingClientRect().width
        iframe.style.width = 'calc(100% - 12px)'
        const rows = [...body.children].reverse().map(row => row.cloneNode(true))
        body.replaceChildren(...rows)
        return originalWidth - iframe.getBoundingClientRect().width
      })
    })
  })
  await page.goto(base + '/chat')
  const toggle = page.getByRole('button', { name: '网页操作', exact: true })
  if (await toggle.getAttribute('aria-pressed') !== 'true') await toggle.click()
  await toggle.getByText('网页操作已开', { exact: true }).waitFor()
  await page.getByPlaceholder(/给 Agent 发条消息/).fill('宿主通用定位与动作核对验收')
  const started = page.waitForResponse(res => res.url().endsWith('/api/chat') && res.request().method() === 'POST')
  await page.getByRole('button', { name: '发送', exact: true }).click()
  const res = await started
  assert.equal(res.status(), 200, await res.text())
  const { run_id: id } = await res.json()
  const stream = await context.request.get(base + '/api/runs/' + id + '/stream', { timeout: 20_000 })
  const events = (await stream.text()).split('\n').filter(line => line.startsWith('data: '))
    .map(line => JSON.parse(line.slice(6)))
  assert.ok(reordering, '观察后应用重排并替换了项目行')
  assert.ok(await reordering > 6, '同一个观察凭证覆盖了 iframe 布局变化')
  assert.equal(await frame.locator('tbody th').first().innerText(), '项目 B')
  assert.equal(await frame.locator('#save').getAttribute('data-attempts'), '1')
  assert.ok(events.some(ev => ev.type === 'text_delta' && ev.content === '通用定位与动作核对验收完成'),
    JSON.stringify(events.filter(ev => ev.type === 'error' || ev.type === 'tool_result')))
  assert.equal(events.at(-1)?.type, 'done')
  console.log('PASS ' + viewport.width + '：重排后定位同名按钮、弹窗拦截、输入读回、保存失败与画布前后回看')
}
