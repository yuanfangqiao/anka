/** Real Chrome + production Anka + FastAPI/WS + deterministic model; isolated data. */
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { access, cp, mkdir, mkdtemp, readFile, readdir, rm } from 'node:fs/promises'
import { once } from 'node:events'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { checkQuickdrawFreehand } from './fixtures/check-quickdraw-freehand.mjs'
import { checkWebUsePrecision } from './fixtures/check-web-use-precision.mjs'
import { checkWebUseClosedLoop } from './fixtures/check-web-use-closed-loop.mjs'
import { checkWebUseGestures } from './fixtures/check-web-use-gestures.mjs'
import { checkCicdArrival, checkAmbiguousArrival } from './fixtures/check-web-use-arrival.mjs'
import { checkOpeningPointer } from './fixtures/check-web-use-opening.mjs'
const { chromium } = await import(process.env.ANKA_PLAYWRIGHT_MODULE || 'playwright')
const web = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const root = path.dirname(web)
const checkQuickdraw = process.env.ANKA_TEST_QUICKDRAW === '1'
await access(path.join(web, 'dist/index.html'))
const temp = await mkdtemp(path.join(tmpdir(), 'anka-web-use-'))
let server, browser
let logs = ''
try {
  const plugin = path.join(temp, 'plugins/web-use-demo')
  await mkdir(plugin, { recursive: true })
  await cp(path.join(web, 'scripts/fixtures/web-use-page.html'), path.join(plugin, 'index.html'))
  const precision = path.join(temp, 'plugins/web-use-precision')
  await mkdir(precision, { recursive: true })
  await cp(path.join(web, 'scripts/fixtures/web-use-precision.html'), path.join(precision, 'index.html'))
  const gestures = path.join(temp, 'plugins/web-use-gestures')
  await mkdir(gestures, { recursive: true })
  await cp(path.join(web, 'scripts/fixtures/web-use-gestures.html'), path.join(gestures, 'index.html'))
  if (checkQuickdraw) {
    const dist = path.join(root, 'plugins/anka-quickdraw/dist')
    await access(path.join(dist, 'index.html'))
    await cp(dist, path.join(temp, 'plugins/anka-quickdraw/dist'), { recursive: true })
  }
  server = spawn(process.env.ANKA_PYTHON || path.join(root, '.venv/bin/python'),
    [path.join(web, 'scripts/fixtures/web-use-backend.py')], {
      cwd: path.join(root, 'server'),
      env: { ...process.env, PYTHONPATH: path.join(root, 'server'), AGENTOS_DEV: '0', DEBUG_DISABLE_AUTH: '0',
        ANKA_DATA_DIR: path.join(temp, 'data'), ANKA_PLUGINS_DIR: path.join(temp, 'plugins'),
        ANKA_USERS_FILE: path.join(temp, 'auth/users.json') },
      stdio: ['ignore', 'pipe', 'pipe'],
    })
  server.stderr.on('data', value => { logs = (logs + value).slice(-12000) })
  const port = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(Error('后端启动超时')), 10000)
    server.once('error', error => { clearTimeout(timer); reject(error) })
    server.once('exit', code => { clearTimeout(timer); reject(Error('后端退出：' + code)) })
    server.stdout.on('data', value => {
      const match = String(value).match(/WEB_USE_PORT=(\d+)/)
      if (match) { clearTimeout(timer); resolve(Number(match[1])) }
    })
  })
  const base = 'http://127.0.0.1:' + port
  for (let i = 0; ; i++) {
    try { if ((await fetch(base + '/api/health')).ok) break } catch {}
    if (i === 80) throw Error('后端未就绪')
    await new Promise(resolve => setTimeout(resolve, 100))
  }
  browser = await chromium.launch({ channel: process.env.ANKA_BROWSER_CHANNEL || 'chrome', headless: true,
    args: ['--use-fake-device-for-media-stream'] })
  const guest = await browser.newContext()
  assert.equal((await guest.request.post(base + '/api/chat', { data: { message: '未登录' } })).status(), 401)
  const other = await browser.newContext()
  const login = async (context, username) => {
    const res = await context.request.post(base + '/api/auth/login', {
      data: { username, password: 'web-use-fixture' },
    })
    assert.equal(res.status(), 200, await res.text())
  }
  await login(other, 'other-qa')
  const setup = await browser.newContext()
  await login(setup, 'web-use-qa')
  const installed = await setup.request.post(base + '/api/plugins/web-use-demo/install')
  const precisionInstalled = await setup.request.post(base + '/api/plugins/web-use-precision/install')
  assert.ok(precisionInstalled.ok(), await precisionInstalled.text())
  const gesturesInstalled = await setup.request.post(base + '/api/plugins/web-use-gestures/install')
  assert.ok(gesturesInstalled.ok(), await gesturesInstalled.text())
  assert.equal(installed.status(), 200, await installed.text())
  assert.ok((await (await setup.request.get(base + '/api/apps')).json()).some(app => app.id === 'web-use-demo'))
  if (checkQuickdraw) {
    const quickdraw = await setup.request.post(base + '/api/plugins/anka-quickdraw/install')
    assert.equal(quickdraw.status(), 200, await quickdraw.text())
  }
  await setup.close()
  const installable = await browser.newContext()
  await login(installable, 'web-use-qa')
  const pwa = await installable.newPage()
  await pwa.goto(base + '/chat')
  const manifest = await installable.request.get(base + '/manifest.webmanifest')
  assert.ok(manifest.ok())
  assert.ok((await manifest.json()).icons.length)
  await pwa.waitForFunction(async () => Boolean((await navigator.serviceWorker.getRegistration())?.active))
  await installable.close()
  for (const viewport of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
    const context = await browser.newContext({ viewport, hasTouch: viewport.width < 500,
      permissions: ['microphone'], serviceWorkers: 'block' })
    await login(context, 'web-use-qa')
    await context.addInitScript(() => sessionStorage.setItem('pwa-standalone-hint', '1'))
    const page = await context.newPage()
    const assertOpeningPointer = await checkOpeningPointer(page)
    const errors = []
    let client
    page.on('pageerror', error => errors.push(error.message))
    page.on('websocket', ws => {
      if (ws.url().includes('/api/web-use/ws')) ws.on('framereceived', ({ payload }) => {
        const msg = JSON.parse(payload.toString())
        if (msg.type === 'ready') client = msg.clientId
      })
    })
    await page.goto(base + '/chat')
    const toggle = page.getByRole('button', { name: '网页操作', exact: true })
    await toggle.click()
    await toggle.getByText('网页操作已开', { exact: true }).waitFor()
    assert.ok(client)
    assert.equal((await other.request.post(base + '/api/chat', { headers: { Origin: base },
      data: { message: '不能控制别人的窗口', web_client_id: client } })).status(), 409)
    assert.equal((await context.request.post(base + '/api/chat', { headers: { Origin: 'https://other.invalid' },
      data: { message: '不允许跨站请求', web_client_id: client } })).status(), 403)

    await page.getByPlaceholder(/给 Agent 发条消息/).fill('打开找茬并操作')
    const started = page.waitForResponse(res => res.url().endsWith('/api/chat') && res.request().method() === 'POST')
    await page.getByRole('button', { name: '发送', exact: true }).click()
    const response = await started
    assert.equal(response.status(), 200, await response.text())
    const run = await response.json()
    const stream = await context.request.get(base + '/api/runs/' + run.run_id + '/stream', { timeout: 20_000 })
    const events = (await stream.text()).split('\n').filter(line => line.startsWith('data: '))
      .map(line => JSON.parse(line.slice(6)))
    assert.ok(events.some(event => event.type === 'text_delta' && event.content === '网页操作验收完成'),
      JSON.stringify(events.filter(event => event.type === 'error' || event.type === 'tool_result')))
    await assertOpeningPointer()
    const frame = page.frameLocator('iframe[data-web-use-frame="web-use-demo"]')
    await frame.locator('#score').filter({ hasText: '1/1' }).waitFor()
    assert.equal(await frame.locator('#search').inputValue(), '海边')
    assert.ok(await frame.locator('#levels').evaluate(el => el.scrollTop) > 130)
    assert.ok((await frame.locator('#editor').innerText()).includes('床前明月光'))
    assert.equal(await frame.locator('#surface').getAttribute('data-clicks'), '1')
    assert.equal(await frame.locator('#board').getAttribute('data-stroke'), 'ok')
    assert.equal((await other.request.post(base + '/api/runs/' + run.run_id + '/stop')).status(), 404)
    const sessions = await readdir(path.join(temp, 'data/ai/sessions'))
    assert.ok(sessions.includes(run.session_id + '.jsonl'))
    const history = await readFile(path.join(temp, 'data/ai/sessions', run.session_id + '.jsonl'), 'utf8')
    assert.doesNotMatch(history, /data:image\/[^;]+;base64,/)
    assert.doesNotMatch(history.split('\n').filter(line => line.includes('"synthetic": true')).join('\n'), /关卡列表|observation-/)
    await checkAgentDock(page, frame, viewport)
    await checkWebUsePrecision(context, page, base, viewport)
    await checkWebUseGestures(context, page, base, viewport)
    await checkAmbiguousArrival(context, page, base, viewport)
    if (process.env.ANKA_TEST_CICD === '1') await checkCicdArrival(context, page, base, viewport)
    await checkWebUseClosedLoop(context, page, base, viewport, checkQuickdraw)
    if (checkQuickdraw) {
      await checkSequenceDiagram(context, page, base, viewport)
      await checkQuickdrawFreehand(context, page, base, viewport, snapshot)
    }
    assert.deepEqual(errors, [])
    console.log('PASS ' + viewport.width + '×' + viewport.height + '：真实 WSS → iframe 导航、中文输入、滚动、Canvas 画面回传、坐标点击、拒绝旧观察、可点击卡片、contenteditable 填写、DOM 截图坐标点击与 web_stroke 多笔绘制')
    await context.close()
  }
} catch (error) {
  console.error(logs)
  throw error
} finally {
  await browser?.close()
  if (server && server.exitCode === null && server.pid) {
    const closed = once(server, 'exit')
    server.kill()
    await closed
  }
  await rm(temp, { recursive: true, force: true })
}

async function checkSequenceDiagram(context, page, base, viewport) {
  const frame = page.frameLocator('iframe[data-web-use-frame="anka-quickdraw"]')
  await page.goto(base + '/app/anka-quickdraw')
  await frame.locator('#sync-status[data-state="online"]').waitFor()
  await frame.locator('body').evaluate(() => {
    const { store, shapes } = window.__qd
    if (!shapes) store.put({ id: 'shape:old-board-line', typeName: 'shape', type: 'line',
      x: 140, y: 140, z: 1, rot: 0, props: { dx: 100, dy: 45, color: 'red', size: 'm', dash: 'solid' } })
  })
  await page.waitForFunction(() =>
    document.querySelector('iframe[data-web-use-frame="anka-quickdraw"]')?.contentWindow.__qd?.sync.lastSeq > 0)
  const baseline = await frame.locator('body').evaluate(() => {
    const index = JSON.parse(localStorage.getItem('quickdraw-files'))
    return { index, records: window.__qd.store.shapes() }
  })

  const saved = new Set()
  page.on('websocket', ws => {
    if (ws.url().includes('/api/sync/ws/main?app=quickdraw')) ws.on('framereceived', ({ payload }) => {
      const message = JSON.parse(payload.toString())
      if (message.type === 'snapshot-ok') saved.add(message.file)
    })
  })
  await page.goto(base + '/chat')
  const toggle = page.getByRole('button', { name: '网页操作', exact: true })
  await toggle.click()
  await toggle.getByText('网页操作已开', { exact: true }).waitFor()
  const request = '使用画板，画个 TCP 三次握手和四次挥手，新开一个画板'
  await page.getByPlaceholder(/给 Agent 发条消息/).fill(request)
  const started = page.waitForResponse(res => res.url().endsWith('/api/chat') && res.request().method() === 'POST')
  await page.getByRole('button', { name: '发送', exact: true }).click()
  const res = await started
  assert.equal(res.status(), 200, await res.text())
  const { run_id: id } = await res.json()
  const stream = await context.request.get(base + '/api/runs/' + id + '/stream', { timeout: 35_000 })
  const events = (await stream.text()).split('\n').filter(line => line.startsWith('data: '))
    .map(line => JSON.parse(line.slice(6)))
  assert.equal(events.at(-1)?.type, 'done')
  assert.ok(events.some(ev => ev.type === 'tool_result' && ev.result.includes('两个不同的参与者索引')))
  assert.ok(events.some(ev => ev.type === 'text_delta' && ev.content.includes('新建白板并画好了')))
  await frame.locator('#sync-status[data-state="online"]').waitFor()
  const diagram = await frame.locator('body').evaluate(() => {
    const index = JSON.parse(localStorage.getItem('quickdraw-files'))
    const { store, sync } = window.__qd
    return { index, file: sync.file, records: store.shapes(),
      oldRecords: Object.values(JSON.parse(localStorage.getItem('quickdraw-file:' + index.files[0].id)).document.store) }
  })
  assert.equal(diagram.index.files.length, baseline.index.files.length + 1)
  assert.equal(diagram.file, diagram.index.current)
  assert.deepEqual(diagram.oldRecords, baseline.records)
  for (let attempt = 0; attempt < 40 && !saved.has(diagram.file); attempt++) {
    await page.waitForTimeout(100)
  }
  assert.ok(saved.has(diagram.file), '服务端确认了独立白板的快照')
  const arrows = diagram.records.filter(record => record.type === 'arrow')
  assert.deepEqual(arrows.map(arrow => Math.sign(arrow.props.dx)), [1, -1, 1, 1, -1, -1, 1])
  const labels = diagram.records.filter(record => record.type === 'text').map(record => record.props.text)
  for (const label of ['三次握手', '四次挥手', '客户端', '服务端', 'SYN', 'SYN + ACK', 'ACK', 'FIN']) {
    assert.ok(labels.includes(label), label)
  }
  await snapshot(page, viewport.width, '白板时序图')
  await page.reload()
  await frame.locator('#sync-status[data-state="online"]').waitFor()
  assert.equal(await frame.locator('body').evaluate(() => window.__qd.shapes), diagram.records.length)
  console.log('PASS ' + viewport.width + '：Quickdraw 新白板、七条可编辑消息、保留旧画板与重载恢复')
}

async function checkAgentDock(page, frame, viewport) {
  const orb = page.locator('.agent-orb')
  const dock = page.getByRole('navigation', { name: '应用 Dock' })
  const box = await orb.boundingBox()
  assert.ok(box)
  assert.ok(Math.abs(box.height - (await dock.boundingBox()).height) < 1, '圆和程序坞等高')
  const point = async (x, y) => page.mouse.click(box.x + box.width * x, box.y + box.height * y)
  await point(.5, .85)
  assert.ok(await dock.isVisible())
  await point(.15, .5)
  const form = page.getByRole('form', { name: 'Anka 快捷输入' })
  const input = form.getByRole('textbox')
  await input.waitFor()
  await input.fill('共享草稿')
  await input.press('Space')
  assert.equal(await input.inputValue(), '共享草稿 ')
  await page.keyboard.down('Space')
  await form.getByRole('button', { name: '长按录音', pressed: true }).waitFor()
  await page.waitForTimeout(220)
  await page.keyboard.up('Space')
  await page.waitForFunction(() => document.querySelector('.agent-quick-form input')?.value.includes('语音转写验收'))
  await point(.5, .15)
  const chat = page.getByRole('region', { name: 'Anka 对话窗口' })
  await chat.waitFor()
  assert.equal(await chat.getByPlaceholder(/给 Agent 发条消息/).inputValue(), '共享草稿 语音转写验收')
  await form.waitFor({ state: 'hidden' })
  assert.ok(await dock.isVisible())
  assert.equal(await page.locator('.app-dock').evaluate(el => el.inert), false)
  await snapshot(page, viewport.width, '对话')
  await chat.getByRole('button', { name: '向下收起对话' }).click()
  await chat.waitFor({ state: 'hidden' })
  assert.ok(await orb.isVisible())

  // Reload the test app so the next run can observe the unmodified initial form.
  await frame.locator('body').evaluate(el => el.ownerDocument.defaultView.location.reload())
  await frame.locator('#search').waitFor()
  await point(.15, .5)
  await input.fill('程序坞验收')
  await form.getByRole('button', { name: '发送消息' }).click()
  await page.locator('.agent-web-status').getByText('Anka 正在点击', { exact: true }).waitFor()
  await page.locator('.agent-web-cursor[data-aiming]').waitFor({ state: 'attached' })
  await page.keyboard.press('Escape')
  const resume = page.getByRole('button', { name: '继续', exact: true })
  await resume.waitFor()
  await page.locator('.agent-web-edge').waitFor({ state: 'hidden' })
  await page.waitForTimeout(1300)
  assert.equal(await frame.locator('#search').inputValue(), '')
  assert.equal(await frame.locator('#editor').isVisible(), false, '用户在滑移期间接管，控件未收到点击')
  await resume.click()
  await page.locator('.agent-result').getByText('已重新观察并核对输入结果').waitFor()
  assert.equal(await frame.locator('#search').inputValue(), '海边')
  console.log('PASS ' + viewport.width + '：程序坞四向、共享草稿、录音上传和同一任务接管继续')
}
async function snapshot(page, width, label) {
  if (!process.env.ANKA_DOCK_SCREENSHOTS) return
  const dir = path.join(root, '.screenshots', 'dock-agent')
  await mkdir(dir, { recursive: true })
  await page.screenshot({ path: path.join(dir, 'agent-dock-' + width + '-' + label + '.png') })
}
