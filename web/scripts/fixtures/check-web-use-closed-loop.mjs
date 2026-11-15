import assert from 'node:assert/strict'

export async function send(context, page, base, message, maxTurns) {
  await page.goto(base + '/chat')
  const toggle = page.getByRole('button', { name: '网页操作', exact: true })
  if (await toggle.getAttribute('aria-pressed') !== 'true') await toggle.click()
  await toggle.getByText('网页操作已开', { exact: true }).waitFor()
  await page.getByPlaceholder(/给 Agent 发条消息/).fill(message)
  if (maxTurns !== undefined) {
    await page.route('**/api/chat', route => route.continue({
      postData: JSON.stringify({ ...route.request().postDataJSON(), max_turns: maxTurns }),
    }), { times: 1 })
  }
  const started = page.waitForResponse(res => res.url().endsWith('/api/chat') && res.request().method() === 'POST')
  await page.getByRole('button', { name: '发送', exact: true }).click()
  const res = await started
  assert.equal(res.status(), 200, await res.text())
  const run = await res.json()
  const stream = await context.request.get(base + '/api/runs/' + run.run_id + '/stream', { timeout: 25_000 })
  const events = (await stream.text()).split('\n').filter(line => line.startsWith('data: '))
    .map(line => JSON.parse(line.slice(6)))
  assert.equal(events.at(-1)?.type, 'done')
  return { ...run, events }
}

function assertReply(events, text) {
  assert.ok(events.some(event => event.type === 'text_delta' && event.content === text),
    JSON.stringify(events.filter(event => event.type === 'error' || event.type === 'tool_result')))
}

export async function checkWebUseClosedLoop(context, page, base, viewport, quickdraw) {
  const budget = await send(context, page, base, '验证网页操作轮数')
  assert.equal(budget.events.filter(event => event.type === 'tool_result').length, 128)
  assert.ok(budget.events.some(event => event.type === 'text_delta' && event.content.includes('达到本轮上限')))
  if (viewport.width === 1440) {
    for (const [requested, expected] of [[7, 7], [192, 128]]) {
      const limited = await send(context, page, base, '验证网页操作轮数', requested)
      assert.equal(limited.events.filter(event => event.type === 'tool_result').length, expected)
      assert.ok(limited.events.some(event => event.type === 'text_delta' && event.content.includes('达到本轮上限')))
    }
  }
  console.log('PASS ' + viewport.width + '：默认网页操作在第 128 轮正常结束')

  const { events, session_id } = await send(context, page, base, '通用交互闭环验收')
  assertReply(events, '通用交互闭环验收通过')
  const responses = events.filter(event => event.type === 'tool_result')
  assert.ok(responses.some(event => event.trace?.code === 'observe_then_decide'))
  const session = await context.request.get(base + '/api/sessions/' + session_id)
  assert.equal(session.status(), 200, await session.text())
  const result = await session.json()
  const steps = result.messages.at(-1).tools
  assert.equal(steps.length, responses.length)
  assert.ok(steps.some(step => step.name === 'web_drag' && step.trace?.status === 'confirmed'))
  assert.ok(steps.every(step => Object.keys(step.args).length === 0))
  assert.ok(!JSON.stringify(steps).includes('模板 追加'))
  console.log('PASS ' + viewport.width + '：双击、悬停、按键、拖放、追加、动作隔离和会话回看')
  if (!quickdraw) return

  await page.goto(base + '/app/anka-quickdraw')
  const frame = page.frameLocator('iframe[data-web-use-frame="anka-quickdraw"]')
  await frame.locator('#sync-status[data-state="online"]').waitFor()
  const before = await board(frame)
  const repair = await send(context, page, base, '修正当前画板的局部线条')
  assertReply(repair.events, '已在当前画板局部修正并核对')
  const stepsRun = repair.events.filter(event => event.type === 'tool_result')
  assert.equal(stepsRun.filter(event => event.tool === 'web_app_action').length, 0)
  assert.equal(stepsRun.filter(event => event.tool === 'web_stroke').length, 3)
  const after = await board(frame)
  assert.equal(after.id, before.id)
  assert.equal(after.files, before.files)
  assert.deepEqual(after.records.slice(0, before.records.length), before.records)
  const [left, right] = after.records.slice(before.records.length)
  assert.equal(after.records.length, before.records.length + 2)
  assert.equal(left.type, 'draw')
  assert.equal(right.type, 'draw')
  assert.equal(right.props.done, true)
  assert.ok(left.props.pts.length > 30 && right.props.pts.length > 30)
  assert.equal(left.y, right.y)
  const curveOffset = Math.min(...right.props.pts.filter((_, i) => i % 3 === 1))
  assert.ok(curveOffset < -20 && Math.abs(right.props.pts.at(-2)) < 3)
  console.log('PASS ' + viewport.width + '：原版 Quickdraw 长笔端点、原板撤销并以一笔曲线重画')
}

function board(frame) {
  return frame.locator('body').evaluate(() => {
    const index = JSON.parse(localStorage.getItem('quickdraw-files'))
    return { id: index.current, files: index.files.length, records: window.__qd.store.shapes() }
  })
}
