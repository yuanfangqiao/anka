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
    const seen = window.feedbackTrace = { clicks: [], cursor: [], glides: 0, gaps: 0 }
    let pulse, position, cursorClass
    new MutationObserver(() => {
      const click = document.querySelector('.agent-web-click')
      const cursor = document.querySelector('.agent-web-cursor')
      const edge = document.querySelector('.agent-web-edge')
      if (click && click !== pulse) {
        pulse = click
        const box = click.getBoundingClientRect()
        seen.clicks.push({ x: box.x, y: box.y, animation: getComputedStyle(click, '::after').animationName })
      }
      if (cursor && cursor.style.transform !== position) {
        position = cursor.style.transform
        const box = cursor.getBoundingClientRect()
        seen.cursor.push({ x: box.x, y: box.y, pointerEvents: getComputedStyle(cursor).pointerEvents })
      }
      if (cursor?.classList.contains('gliding') && cursorClass !== cursor.className) seen.glides++
      cursorClass = cursor?.className
      if (edge && seen.clicks.length && !cursor && !click) seen.gaps++
    }).observe(document, { childList: true, subtree: true, attributes: true, attributeFilter: ['style', 'class', 'data-phase'] })
  }
  // addInitScript also installs the observer on the full /chat reload.
  await page.addInitScript(trace)

  const clickReview = async route => {
    // Hold only the DOM screenshot from the successful toolbar click so its pulse can be inspected.
    const ring = page.locator('.agent-web-click')
    await ring.waitFor({ state: 'attached' })
    const breath = page.locator('.agent-web-breath')
    const phases = await breath.evaluate(el => {
      const animation = el.getAnimations()[0]
      if (!animation) return [getComputedStyle(el).boxShadow]
      animation.pause()
      const result = [0, 800, 1634, 2700, 3799].map(time => {
        animation.currentTime = time
        return getComputedStyle(el).boxShadow
      })
      animation.play()
      return result
    })
    if (reduceMotion) {
      assert.equal(phases.length, 1)
      assert.match(phases[0], /0px 0px 0px 4px inset/)
    } else {
      assert.match(phases[0], /rgb\(36, 86, 200\) 0px 0px 0px 3px inset/)
      assert.match(phases[2], /rgb\(122, 206, 255\) 0px 0px 0px 6px inset/)
      assert.match(phases[4], /rgb\(36, 86, 200\) 0px 0px 0px 3px inset/)
      assert.ok(parseFloat(phases[1].match(/0px 0px 0px ([\d.]+)px inset/)[1]) > 3)
      assert.ok(parseFloat(phases[3].match(/0px 0px 0px ([\d.]+)px inset/)[1]) < 6)
    }
    if (process.env.ANKA_DOCK_SCREENSHOTS) {
      const dir = new URL('../../../.screenshots/dock-agent/', import.meta.url)
      await mkdir(dir, { recursive: true })
      await page.screenshot({ path: new URL('web-use-cursor-' + viewport.width + '.png', dir).pathname })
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
    assert.equal(seen.clicks.length, 3, '三次点击各产生一圈，聚焦时被拦截的按钮不产生光圈')
    assert.ok(Math.hypot(seen.clicks[0].x - click[0], seen.clicks[0].y - click[1]) < 1)
    assert.match(seen.clicks[0].animation, reduceMotion ? /^none$/ : /^agent-click/)
    assert.ok(seen.cursor.length > 6 && seen.cursor.every(point => point.pointerEvents === 'none'))
    assert.equal(seen.gaps, 0, '同一任务内等待、观察和执行时光标持续可见')
    assert.equal(seen.glides, reduceMotion ? 0 : 2)
    await page.locator('.agent-web-cursor').waitFor({ state: 'detached' })
    await page.locator('.agent-web-edge').waitFor({ state: 'detached' })
    console.log('PASS ' + viewport.width + '：逐步回看、持续光标、点击滑入、落点及蓝边呼吸')
  } finally {
    await page.unroute('**/api/web-use/image/**', clickReview)
    if (reduceMotion) await page.emulateMedia({ reducedMotion: 'no-preference' })
  }
}
