import { nextTick, ref, watch } from 'vue'
import { authUser } from '../../composables/useAuth'
import { agentAim, clearCursorClick, resetCursor } from './cursor'
import { APP_ENTRY } from './entryFeedback'
import { settle } from './dom'
import { makeExecutor } from './execute'
import { WebUseActionError } from './errors'

export const webUseEnabled = ref(false)
export const webUseStatus = ref<'off' | 'connecting' | 'ready'>('off')
export const webUseRunId = ref('')
export const webUseActivity = ref<'idle' | 'waiting' | 'observing' | 'acting' | 'paused'>('idle')
export const webUseCommand = ref('')
export const webUseCommandName = ref('')

let socket: WebSocket | undefined
let clientId: string | undefined
let connecting: Promise<string> | undefined
let abortCommand: AbortController | undefined
let heartbeat: number | undefined
let activeLease: string | undefined
let inputFrame: Document | undefined
const inputEvents = ['pointerdown', 'keydown', 'wheel'] as const
const executor = makeExecutor(view => watchFrame(view.frame ? view.doc : undefined))

function handleManualInput(event: Event) {
  if (!event.isTrusted || !webUseRunId.value) return
  if (event.currentTarget === document && !(event.target as Element)?.closest?.(`[data-app-instance],${APP_ENTRY}`) &&
      !(event.type === 'keydown' && agentAim.value)) return
  pauseWebUse()
}

function watchFrame(frame?: Document) {
  if (inputFrame === frame) return
  for (const event of inputEvents) {
    inputFrame?.removeEventListener(event, handleManualInput, true)
    frame?.addEventListener(event, handleManualInput, { capture: true, passive: true })
  }
  inputFrame = frame
}

for (const event of inputEvents) {
  document.addEventListener(event, handleManualInput, { capture: true, passive: true })
}

function resetRun() {
  resetCursor()
  executor.clear()
  watchFrame()
  activeLease = undefined
  webUseRunId.value = ''
  webUseCommand.value = ''
  webUseCommandName.value = ''
  webUseActivity.value = 'idle'
}

function disconnect() {
  abortCommand?.abort()
  abortCommand = undefined
  resetRun()
  const ws = socket
  socket = undefined
  clientId = undefined
  connecting = undefined
  window.clearInterval(heartbeat)
  heartbeat = undefined
  ws?.close()
  webUseStatus.value = 'off'
}

export function stopWebUse() {
  webUseEnabled.value = false
  disconnect()
}

export function stopWebUseRun(id: string) {
  if (webUseRunId.value === id) stopWebUse()
}

export function bindWebUseRun(id: string, client: string) {
  if (client !== clientId) return
  webUseRunId.value = id
  if (webUseActivity.value === 'idle') webUseActivity.value = 'waiting'
}

async function waitForRunFeedback(signal: AbortSignal) {
  signal.throwIfAborted()
  // The first socket command can arrive before POST /api/chat returns the run ID.
  if (!webUseRunId.value) await new Promise<void>((resolve, reject) => {
    const stop = watch(webUseRunId, id => {
      if (!id) return
      cleanup()
      resolve()
    })
    function cleanup() {
      stop()
      signal.removeEventListener('abort', abort)
    }
    function abort() {
      cleanup()
      reject(signal.reason)
    }
    signal.addEventListener('abort', abort, { once: true })
  })
  await nextTick()
  // Leave a paint between mounting the feedback and running the first command.
  await settle(signal)
  await settle(signal)
}

export function finishWebUseRun(id: string) {
  if (webUseRunId.value !== id) return
  abortCommand?.abort()
  resetRun()
}

function sendControl(type: 'pause' | 'resume') {
  if (!webUseRunId.value || socket?.readyState !== WebSocket.OPEN) return false
  socket.send(JSON.stringify({ type, lease: activeLease }))
  return true
}

export function pauseWebUse() {
  if (webUseActivity.value === 'paused' || !sendControl('pause')) return
  webUseActivity.value = 'paused'
  abortCommand?.abort()
  resetCursor()
  executor.clear()
}

export function resumeWebUse() {
  if (webUseActivity.value !== 'paused' || !sendControl('resume')) return
  executor.clear()
  webUseActivity.value = 'waiting'
}

watch(authUser, user => { if (!user) stopWebUse() })
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState !== 'visible') stopWebUse()
})

export function connectWebUse(): Promise<string> {
  if (!webUseEnabled.value) return Promise.reject(Error('网页操作未开启'))
  if (clientId && socket?.readyState === WebSocket.OPEN) return Promise.resolve(clientId)
  if (connecting) return connecting
  webUseStatus.value = 'connecting'
  const url = new URL('/api/web-use/ws', location.href)
  url.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
  const ws = new WebSocket(url)
  socket = ws
  let ready = false
  let commandId: string | undefined
  let timer = 0
  connecting = new Promise<string>((resolve, reject) => {
    const close = () => {
      window.clearTimeout(timer)
      if (socket === ws) {
        if (ready) webUseEnabled.value = false
        disconnect()
      }
      if (!ready) reject(Error('未能连接网页操作，请检查 Anka 服务后重试'))
    }
    timer = window.setTimeout(close, 4500)
    ws.onclose = close
    ws.onerror = close
    ws.onmessage = async event => {
      if (socket !== ws || typeof event.data !== 'string') return
      let msg
      try { msg = JSON.parse(event.data) } catch { return }
      if (!msg || typeof msg !== 'object') return
      if (!ready && msg.type === 'ready' && typeof msg.clientId === 'string') {
        ready = true
        window.clearTimeout(timer)
        clientId = msg.clientId
        webUseStatus.value = 'ready'
        heartbeat = window.setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) ws.send('{"type":"ping"}')
        }, 20_000)
        resolve(msg.clientId)
        return
      }
      if (!ready || !webUseEnabled.value) return
      if (msg.type === 'cancel' && msg.id === commandId) {
        abortCommand?.abort()
        clearCursorClick()
        executor.clear()
        return
      }
      if (msg.type !== 'command' || typeof msg.id !== 'string' || typeof msg.lease !== 'string') return
      if (webUseActivity.value === 'paused') {
        ws.send(JSON.stringify({ type: 'result', id: msg.id, ok: false, error: '用户已接管，请在继续后重新观察' }))
        return
      }
      if (commandId) {
        ws.send(JSON.stringify({ type: 'result', id: msg.id, ok: false, error: '浏览器正在处理上一个动作' }))
        return
      }
      const firstCommand = activeLease !== msg.lease
      if (firstCommand) { executor.clear(); resetCursor(); activeLease = msg.lease }
      commandId = msg.id
      const controller = new AbortController()
      abortCommand = controller
      const reply = (value: object) => {
        if (socket === ws && ws.readyState === WebSocket.OPEN && !controller.signal.aborted) {
          ws.send(JSON.stringify({ type: 'result', id: msg.id, ...value }))
        }
      }
      try {
        if (firstCommand || !webUseRunId.value) await waitForRunFeedback(controller.signal)
        webUseCommand.value = msg.command
        webUseCommandName.value = msg.command === 'app_action' && typeof msg.args?.name === 'string'
          ? msg.args.name.slice(0, 80) : ''
        webUseActivity.value = ['observe', 'list_apps'].includes(msg.command) ? 'observing' : 'acting'
        const data = await executor.execute(msg.command, msg.args || {}, controller.signal, async (blob, slot) => {
          const url = '/api/web-use/image/' + encodeURIComponent(msg.id) + (slot === 'before' ? '?part=before' : '')
          const res = await fetch(url, {
            method: 'POST', headers: { 'Content-Type': blob.type, 'X-Anka-Web-Client': clientId! },
            body: blob, signal: controller.signal,
          })
          if (!res.ok) throw Error('画面上传失败')
        })
        reply({ ok: true, data })
      } catch (error) {
        reply({ ok: false, error: error instanceof Error ? error.message : '网页动作失败',
          code: error instanceof WebUseActionError ? error.code : undefined })
      } finally {
        commandId = undefined
        if (abortCommand === controller) {
          abortCommand = undefined
          if ((webUseActivity.value as string) !== 'paused') {
            webUseActivity.value = webUseRunId.value ? 'waiting' : 'idle'
          }
        }
      }
    }
  })
  return connecting
}
