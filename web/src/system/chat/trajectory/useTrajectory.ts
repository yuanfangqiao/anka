/** 轨迹数据加载：切换会话重新拉取；run 进行中轮询，逐步出现新的步骤。 */

import { onBeforeUnmount, ref, watch, type Ref } from 'vue'
import { api } from '../../../services/api'
import type { TrajectoryPayload } from './types'

const POLL_MS = 1500

export function useTrajectory(sessionId: Ref<string>, live: Ref<boolean>) {
  const data = ref<TrajectoryPayload | null>(null)
  const loading = ref(false)
  const error = ref('')

  let inFlight = false
  async function load(silent = false) {
    const id = sessionId.value
    if (!id) {
      data.value = null
      return
    }
    if (inFlight) return
    inFlight = true
    if (!silent) loading.value = true
    try {
      const next = await api.sessionTrajectory(id)
      if (sessionId.value === id) {
        data.value = next
        error.value = ''
      }
    } catch (e) {
      if (!silent && sessionId.value === id) {
        const status = (e as { status?: number }).status
        error.value = status === 404 ? '这个会话还没有轨迹记录' : `轨迹加载失败：${(e as Error).message}`
      }
    } finally {
      inFlight = false
      if (!silent) loading.value = false
    }
  }

  let timer: number | undefined
  function syncPolling() {
    window.clearInterval(timer)
    timer = undefined
    if (live.value && sessionId.value) {
      timer = window.setInterval(() => { void load(true) }, POLL_MS)
    }
  }

  watch(sessionId, () => {
    data.value = null
    error.value = ''
    void load()
    syncPolling()
  }, { immediate: true })
  watch(live, (value, previous) => {
    syncPolling()
    if (previous && !value) void load(true)
  })

  onBeforeUnmount(() => { window.clearInterval(timer) })

  return { data, loading, error, reload: () => load(), loadSilent: () => load(true) }
}
