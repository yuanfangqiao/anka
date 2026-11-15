import { onBeforeUnmount, ref, type Ref } from 'vue'
import { api } from '../../services/api'
import { useToast } from '../../composables/useToast'

const audioTypes = ['audio/webm;codecs=opus', 'audio/mp4', 'audio/ogg;codecs=opus']

export function useDockVoice(input: Ref<HTMLInputElement | undefined>, draft: Ref<string>) {
  const status = ref<'idle' | 'permission' | 'recording' | 'transcribing'>('idle')
  const toast = useToast()
  let recorder: MediaRecorder | undefined
  let controller: AbortController | undefined
  let limit = 0
  let holdTimer = 0
  let space: 'tap' | 'hold' | undefined

  function cancel() {
    window.clearTimeout(holdTimer)
    window.clearTimeout(limit)
    space = undefined
    controller?.abort()
    controller = undefined
    if (recorder?.state === 'recording') recorder.stop()
    recorder?.stream.getTracks().forEach(track => track.stop())
    recorder = undefined
    status.value = 'idle'
  }

  async function start() {
    if (status.value !== 'idle') return
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      toast.warn('当前环境无法录音，请使用 HTTPS 或系统键盘听写')
      return
    }
    const request = new AbortController()
    controller = request
    status.value = 'permission'
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      if (request.signal.aborted) {
        stream.getTracks().forEach(track => track.stop())
        return
      }
      try {
        const mimeType = audioTypes.find(type => MediaRecorder.isTypeSupported(type))
        recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined)
      } catch (error) {
        stream.getTracks().forEach(track => track.stop())
        throw error
      }
      const capture = recorder
      const chunks: Blob[] = []
      capture.ondataavailable = event => { if (event.data.size) chunks.push(event.data) }
      capture.onerror = () => { if (!request.signal.aborted) { cancel(); toast.warn('录音失败，请重试') } }
      capture.onstop = async () => {
        stream.getTracks().forEach(track => track.stop())
        if (request.signal.aborted) return
        const blob = new Blob(chunks, { type: capture.mimeType || chunks[0]?.type })
        try {
          if (!blob.size) throw new Error('没有录到声音，请重试')
          const result = await api.transcribe(blob, request.signal)
          if (request.signal.aborted) return
          if (!result.text.trim()) throw new Error('没有识别到文字，请重试')
          insert(result.text)
        } catch (error) {
          if (!request.signal.aborted) toast.warn(error instanceof Error ? error.message : '语音转写失败')
        } finally {
          if (controller === request) cancel()
        }
      }
      capture.start()
      status.value = 'recording'
      limit = window.setTimeout(release, 30_000)
    } catch {
      if (request.signal.aborted) return
      cancel()
      toast.warn('无法使用麦克风，请检查录音权限')
    }
  }

  function release() {
    window.clearTimeout(limit)
    if (status.value === 'permission') { cancel(); return }
    if (recorder?.state !== 'recording') return
    status.value = 'transcribing'
    recorder.stop()
  }

  function insert(text: string) {
    const el = input.value
    if (!el) return
    el.setRangeText(text, el.selectionStart ?? el.value.length, el.selectionEnd ?? el.value.length, 'end')
    draft.value = el.value
  }

  function keydown(event: KeyboardEvent) {
    if (event.code !== 'Space' || event.isComposing || event.ctrlKey || event.altKey || event.metaKey ||
        event.shiftKey || (!space && status.value !== 'idle')) return
    event.preventDefault()
    if (event.repeat || space) return
    space = 'tap'
    holdTimer = window.setTimeout(() => { space = 'hold'; void start() }, 420)
  }

  function keyup(event: KeyboardEvent) {
    if (event.code !== 'Space' || !space) return
    event.preventDefault()
    window.clearTimeout(holdTimer)
    if (space === 'tap') insert(' ')
    else release()
    space = undefined
  }

  function blur() {
    if (space) cancel()
  }

  onBeforeUnmount(cancel)
  return { status, start, release, cancel, keydown, keyup, blur }
}
