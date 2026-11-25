import assert from 'node:assert/strict'
import { send } from './check-web-use-closed-loop.mjs'

export async function checkCicdArrival(context, page, base, viewport) {
  await page.addInitScript(() => {
    if (self !== top) return
    const trace = window.cicdArrival = { clicks: 0, waiting: [] }
    document.addEventListener('click', event => {
      if (event.target.closest('button')?.textContent.trim() === '运行记录') trace.clicks++
    }, true)
    function sample() {
      const cursor = document.querySelector('.agent-web-cursor')
      if (document.querySelector('.agent-web-message')?.textContent === 'Anka 已进入「运行记录」' && cursor) {
        const { x, y } = cursor.getBoundingClientRect()
        const el = document.elementFromPoint(x, y)?.closest('button')
        trace.waiting.push({ x, y, name: el?.textContent.trim(), sidebar: !!el?.closest('nav'),
          active: el?.classList.contains('active'), pulse: !!document.querySelector('.agent-web-click') })
      }
      requestAnimationFrame(sample)
    }
    requestAnimationFrame(sample)
  })
  const pipelines = async () => (await (await context.request.get(base + '/api/apps/anka-cicd/state')).json()).pipelines
  const beforeIds = new Set((await pipelines()).map(run => run.id))
  const { events, session_id } = await send(context, page, base, '核对构建切页光标')
  assert.ok(events.some(e => e.content === '构建切页验收通过'),
    JSON.stringify(events.filter(e => e.type === 'tool_result' || e.type === 'error')))
  const calls = events.filter(e => e.type === 'tool_result' && e.trace?.action === 'start_build')
  assert.deepEqual(calls.map(e => e.trace.status), ['blocked', 'dispatched'])
  assert.equal(calls[1].trace.pointer_source, 'navigation')
  const { clicks, waiting } = await page.evaluate(() => window.cicdArrival)
  assert.equal(clicks, 0)
  assert.ok(waiting.length >= 2, '等待模型时仍应在目标上')
  assert.ok(waiting.every(p => p.name === '运行记录' && p.active && p.sidebar === (viewport.width > 820) &&
    !p.pulse && p.x === waiting[0].x && p.y === waiting[0].y), JSON.stringify(waiting.slice(0, 5)))
  const response = await context.request.get(base + '/api/sessions/' + session_id + '/trajectory')
  const cells = (await response.json()).turns.flatMap(t => t.groups.flatMap(g => g.cells))
  const report = calls.map(call => cells.find(c => c.callId === call.id))
  assert.equal(JSON.parse(report[0].outputDetail).code, 'observation_required')
  assert.equal(report[0].status, 'error')
  assert.equal(JSON.parse(report[1].outputDetail).result.recentPipelines[0].branch, 'release')
  assert.equal(report[1].status, 'done')
  assert.equal(report[1].pointerSource, 'navigation')
  assert.deepEqual((await pipelines()).filter(run => !beforeIds.has(run.id)).map(run => run.id),
    [JSON.parse(report[1].outputDetail).result.recentPipelines[0].id])
  assert.ok(events.filter(e => e.type === 'tool_result' && e.trace?.action === 'get_status')
    .every(e => e.trace.pointer_source === 'none'))
  console.log('PASS ' + viewport.width + '：原版 CI/CD 构建仅执行一次，光标到达可见运行记录并保持，轨迹按 ID 配对')
}


export async function checkAmbiguousArrival(context, page, base, viewport) {
  const ambiguous = await send(context, page, base, '导航歧义验收')
  assert.ok(ambiguous.events.some(event => event.content === '导航状态已核对'), JSON.stringify(ambiguous.events.slice(-4)))
  if (viewport.width < 820) return
  const running = send(context, page, base, '导航接管验收')
  // send starts with a navigation. Wait for the new run rather than observing the previous one.
  await page.waitForFunction(() => {
    const doc = document.querySelector('iframe[data-web-use-frame="web-use-gestures"]')?.contentDocument
    return doc?.getElementById('route-nav')?.dataset.phase === 'handoff' &&
      document.querySelector('.agent-web-cursor[data-aiming]')
  })
  await page.keyboard.press('Escape')
  const resume = page.getByRole('button', { name: '继续', exact: true })
  await resume.waitFor()
  await page.waitForTimeout(460)
  assert.equal(await page.locator('.agent-web-cursor,.agent-web-entry,.agent-web-click').count(), 0)
  await resume.click()
  const finished = await running
  assert.ok(finished.events.some(event => event.content === '导航状态已核对'), JSON.stringify(finished.events.slice(-4)))
  console.log('PASS：延后渲染、多个导航目标和切页滑移中接管')
}
