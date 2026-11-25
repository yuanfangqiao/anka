import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import { send } from './check-web-use-closed-loop.mjs'

export async function checkWebUseGestures(context, page, base, viewport) {
  const uploads = []
  const pattern = '**/api/web-use/image/**'
  const intercept = async route => {
    uploads.push(route.request().postDataBuffer())
    if (uploads.length === 8) await route.fulfill({ status: 503 })
    else await route.continue()
  }
  await page.route(pattern, intercept)
  try {
    const { events } = await send(context, page, base, '手势和截图像素验收')
    assert.ok(events.some(event => event.type === 'text_delta' && event.content === '手势和截图像素验收通过'),
      JSON.stringify(events.filter(ev => ev.type === 'error' || ev.type === 'tool_result')))
    const frame = page.frameLocator('iframe[data-web-use-frame="web-use-gestures"]')
    assert.equal(await frame.locator('textarea').inputValue(), '第一行\n第二行')
    assert.equal(await frame.locator('#horizontal').evaluate(el => el.scrollLeft), 160)
    assert.ok(await frame.locator('#vertical').evaluate(el => el.scrollTop) > 45)
    assert.equal(await frame.locator('#slide').innerText(), '第 1 页')
    assert.equal(await frame.locator('#slides').getAttribute('data-sequence'), 'start-move-end')
    assert.equal(await frame.locator('#slides').getAttribute('data-ended'), 'true')
    assert.equal(await frame.locator('#counter').getAttribute('data-count'), '1')
    assert.equal(uploads.length, 8, 'DOM 图、Canvas 裁剪、坐标动作回看与受控上传失败')

    const [dom, crop, review] = await page.evaluate(async data => {
      return Promise.all(data.map(async url => {
        const img = new Image()
        img.src = url
        await img.decode()
        const canvas = document.createElement('canvas')
        canvas.width = img.width
        canvas.height = img.height
        const ctx = canvas.getContext('2d')
        ctx.drawImage(img, 0, 0)
        const { data: pixels } = ctx.getImageData(0, 0, img.width, img.height)
        const privatePixels = pixels.filter((red, i) => i % 4 === 0 && red > 195 &&
          pixels[i + 1] < 75 && pixels[i + 2] >= 180).length
        return { width: img.width, height: img.height, privatePixels,
          center: [...ctx.getImageData(Math.floor(img.width / 2), Math.floor(img.height / 2), 1, 1).data] }
      }))
    }, uploads.slice(0, 3).map(bytes => 'data:image/jpeg;base64,' + bytes.toString('base64')))
    assert.ok(dom.width > 280 && dom.height > 300, dom)
    assert.equal(dom.privatePixels, 0, '截图应排除 aria-hidden 区域的特征色')
    for (const shot of [crop, review]) {
      assert.equal(shot.width, 140)
      assert.equal(shot.height, 60)
      assert.ok(shot.center[1] > 175 && shot.center[0] < 50 && shot.center[2] < 110, shot)
    }
    console.log('PASS ' + viewport.width + '：多行输入、滚动边界、手指滑动、DOM 与 Canvas 像素、截图失败后点击')
  } finally {
    await page.unroute(pattern, intercept)
  }
  await checkCurves(context, page, base, viewport)
}

async function checkCurves(context, page, base, viewport) {
  const reduceMotion = viewport.width < 500
  if (reduceMotion) await page.emulateMedia({ reducedMotion: 'reduce' })
  // Trace feedback from the host DOM across the full run, including short-lived events.
  const trace = () => {
    const seen = window.feedbackTrace = { clicks: [], entries: [], cursor: [], aims: 0, gaps: 0 }
    let pulse, marker, position
    document.addEventListener('DOMContentLoaded', () => {
      const style = document.createElement('style')
      style.textContent = 'iframe[data-web-use-frame="web-use-gestures"] { width: calc(100% - .625px); ' +
        'height: calc(100% - .625px); border: 2px solid transparent; transform-origin: top left; ' +
        'transform: translate(.375px, .625px) scale(.97) }'
      document.head.append(style)
    })
    new MutationObserver(() => {
      const click = document.querySelector('.agent-web-click')
      const entry = document.querySelector('.agent-web-entry')
      const cursor = document.querySelector('.agent-web-cursor')
      const edge = document.querySelector('.agent-web-edge')
      if (click && click !== pulse) {
        pulse = click
        const box = click.getBoundingClientRect()
        const tip = cursor?.querySelector('.agent-web-cursor-tip')?.getBoundingClientRect()
        seen.clicks.push({ x: box.x, y: box.y, tipX: tip?.x, tipY: tip?.y,
          animation: getComputedStyle(click, '::after').animationName })
      }
      if (cursor && cursor.style.transform !== position) {
        position = cursor.style.transform
        const box = cursor.getBoundingClientRect()
        seen.cursor.push({ x: box.x, y: box.y, pointerEvents: getComputedStyle(cursor).pointerEvents })
        if (cursor.hasAttribute('data-aiming')) seen.aims++
      }
      if (entry && entry !== marker) {
        marker = entry
        const { x, y } = entry.getBoundingClientRect()
        const app = document.elementFromPoint(x, y)?.closest('[data-web-use-app]')?.dataset.webUseApp
        seen.entries.push({ x, y, app })
      }
      if (edge && seen.clicks.length && !cursor && !click) seen.gaps++
    }).observe(document, { childList: true, subtree: true, attributes: true, attributeFilter: ['style', 'class', 'data-phase', 'data-aiming'] })
  }
  // addInitScript also installs the observer on the full /chat reload.
  await page.addInitScript(trace)

  const clickReview = async route => {
    // Hold only the DOM screenshot from the successful toolbar click so its pulse can be inspected.
    const ring = page.locator('.agent-web-click')
    await ring.waitFor({ state: 'attached' })
    const edge = page.locator('.agent-web-edge')
    assert.equal(await edge.evaluate(el => getComputedStyle(el, '::after').opacity), '0.5')
    if (reduceMotion) {
      assert.equal(await edge.evaluate(el => getComputedStyle(el).animationName), 'none')
      await page.emulateMedia({ reducedMotion: 'no-preference' })
    }
    try {
      const gradients = []
      for (const time of [0, 3000]) {
        gradients.push(await edge.evaluate((el, time) => {
          const flow = el.getAnimations().find(animation => animation.animationName?.startsWith('agent-edge-flow'))
          flow.pause()
          flow.currentTime = time
          return ['::before', '::after'].map(layer => getComputedStyle(el, layer).backgroundImage)
        }, time))
        if (process.env.ANKA_DOCK_SCREENSHOTS) {
          const dir = new URL('../../../.screenshots/dock-agent/', import.meta.url)
          await mkdir(dir, { recursive: true })
          await page.screenshot({ path: new URL('web-use-edge-' + viewport.width + '-' + time + '.png', dir).pathname })
        }
      }
      for (const [border, glow] of gradients) {
        assert.match(border, /^conic-gradient/)
        assert.equal(border, glow)
      }
      assert.notEqual(gradients[0][0], gradients[1][0], '蓝青紫渐变在边框上流动')
    } finally {
      if (reduceMotion) await page.emulateMedia({ reducedMotion: 'reduce' })
      else await edge.evaluate(el => el.getAnimations().forEach(animation => animation.play()))
    }
    await route.continue()
  }
  await page.route('**/api/web-use/image/**', clickReview, { times: 1 })
  try {
    const { events } = await send(context, page, base, '连续笔画验收')
    assert.ok(events.some(event => event.type === 'text_delta' && event.content === '连续笔画验收通过'),
      JSON.stringify(events.filter(event => event.type === 'error' || event.type === 'tool_result')))
    const frame = page.frameLocator('iframe[data-web-use-frame="web-use-gestures"]')
    const { paths, click } = await frame.locator('canvas').evaluate(el => {
      const win = el.ownerDocument.defaultView
      return { paths: win.inkPaths, click: win.inkClick }
    })
    assert.equal(paths.length, 3)
    for (const path of paths) {
      assert.equal(path.ups.length, 1)
      assert.deepEqual(path.ups[0], path.points.at(-1))
      assert.equal(path.canceled, undefined)
    }
    const [circle, curve, corner] = paths.map(path => path.points)
    assert.deepEqual(circle[0], circle.at(-1))
    for (const [x, y] of circle) {
      assert.ok(Math.abs(Math.hypot((x - .16 * 280) / 30.8, (y - 60) / 33) - 1) < .06, [x, y])
    }
    assert.ok(circle.length >= 45)
    assert.ok(curve.length > 20)
    const cubic = (a, b, c, d, t) => a * (1 - t) ** 3 + 3 * b * t * (1 - t) ** 2 + 3 * c * t ** 2 * (1 - t) + d * t ** 3
    for (const t of [.25, .5, .75]) {
      const x = cubic(.34, .63, .33, .62, t) * 280, y = cubic(.25, .08, .92, .75, t) * 120
      assert.ok(curve.some(([px, py]) => Math.hypot(px - x, py - y) < 2.6), [x, y])
    }
    assert.ok(corner.some(([x, y]) => Math.hypot(x - .82 * 280, y - 24) < 1.5), corner)

    const seen = await page.evaluate(() => window.feedbackTrace)
    assert.equal(seen.clicks.length, 4, '三个直接点击和一次可见控件的程序化点击各产生光圈')
    for (const entry of seen.clicks) {
      assert.ok(Math.hypot(entry.x - entry.tipX, entry.y - entry.tipY) < .05, '箭头尖端和点击光圈同帧对齐')
    }
    await page.mouse.move(seen.clicks[0].x, seen.clicks[0].y)
    const native = await frame.locator('body').evaluate(el => el.ownerDocument.defaultView.nativePointer)
    assert.ok(native && Math.hypot(native[0] - click[0], native[1] - click[1]) < .75,
      JSON.stringify({ native, click, host: seen.clicks[0] }))
    const commandClick = seen.clicks.at(-1)
    await page.mouse.move(commandClick.x, commandClick.y)
    const commandTarget = await frame.locator('body').evaluate(el => {
      const doc = el.ownerDocument
      return doc.elementFromPoint(...doc.defaultView.nativePointer)?.id
    })
    assert.equal(commandTarget, 'report-trigger', '应用命令激活可见按钮时指针移到该按钮')
    assert.ok(seen.entries.some(entry => entry.app === 'web-use-demo'), '跨应用导航自动标出可见 Dock 入口')
    const commandEntries = seen.entries.filter(entry => !entry.app)
    assert.equal(commandEntries.length, 1, '仅唯一匹配命令参数的入口有标记，有歧义的命令仍执行')
    assert.ok(Math.hypot(commandEntries[0].x - commandClick.x, commandEntries[0].y - commandClick.y) < .05)
    if (reduceMotion) assert.equal(seen.aims, 0, '减少动态效果时直接显示落点')
    else assert.ok(seen.aims > 4, '桌面光标在点击与导航前逐帧移动')
    assert.match(seen.clicks[0].animation, reduceMotion ? /^none$/ : /^agent-click/)
    assert.ok(seen.cursor.length > 6 && seen.cursor.every(point => point.pointerEvents === 'none'))
    assert.equal(seen.gaps, 0, '等待、观察和切换应用时保留真实落点')
    await page.locator('.agent-web-cursor').waitFor({ state: 'detached' })
    await page.locator('.agent-web-edge').waitFor({ state: 'detached' })
    await page.locator('.agent-result').getByRole('button', { name: '打开对话' }).click()
    const chat = page.getByRole('region', { name: 'Anka 对话窗口' })
    const report = chat.locator('.chat-markdown').filter({ hasText: '集成测试报告' })
    const heading = report.getByRole('heading', { name: '集成测试报告' })
    await heading.waitFor()
    assert.equal(await report.locator('table strong').textContent(), '版本号')
    assert.equal(await report.locator('table code').textContent(), '1.6.0-rc.1054')
    assert.equal(await report.locator('pre code').textContent(), '286 / 286 通过\n')
    assert.equal(await report.getByRole('link', { name: '查看报告' }).getAttribute('href'), 'https://example.com/report')
    assert.equal(await report.locator('#markdown-raw').count(), 0)
    assert.match(await report.textContent(), /<b id="markdown-raw">原样文本<\/b>/)
    if (process.env.ANKA_DOCK_SCREENSHOTS) {
      const dir = new URL('../../../.screenshots/dock-agent/', import.meta.url)
      await heading.scrollIntoViewIfNeeded()
      await page.screenshot({
        path: new URL('web-use-markdown-' + viewport.width + '.png', dir).pathname,
        animations: 'disabled',
      })
    }
    console.log('PASS ' + viewport.width + '：Markdown 报告、跨应用持续光标、点击落点及流动渐变边框')
  } finally {
    await page.unroute('**/api/web-use/image/**', clickReview)
    if (reduceMotion) await page.emulateMedia({ reducedMotion: 'no-preference' })
  }
}
