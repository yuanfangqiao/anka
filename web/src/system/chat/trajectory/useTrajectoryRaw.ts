/** 按事件序号懒加载轨迹原文（请求 / 响应），并折叠图片 data URL。 */

import { computed, ref, watch, type Ref } from 'vue'
import { api } from '../../../services/api'
import type { TrajectoryAttachment } from './types'

export function useTrajectoryRaw(
  sessionId: Ref<string>,
  line: Ref<number | undefined>,
  cellIndex: Ref<number>,
) {
  const rawCache = new Map<number, Record<string, unknown>>()
  const rawLoading = ref(false)
  const rawError = ref('')
  const rawData = ref<Record<string, unknown> | null>(null)
  const showDataUrls = ref(false)

  watch([line, cellIndex], async ([nextLine]) => {
    rawData.value = null
    rawError.value = ''
    showDataUrls.value = false
    if (nextLine === undefined) return
    const cached = rawCache.get(nextLine)
    if (cached) { rawData.value = cached; return }
    rawLoading.value = true
    try {
      const response = await api.sessionTrajectoryRaw(sessionId.value, nextLine)
      rawCache.set(nextLine, response.event)
      rawData.value = response.event
    } catch (e) {
      rawError.value = `原文加载失败：${(e as Error).message}`
    } finally {
      rawLoading.value = false
    }
  }, { immediate: true })

  const rawAttachments = computed(() => {
    const event = rawData.value
    if (!event) return [] as TrajectoryAttachment[]
    const out: TrajectoryAttachment[] = []
    const seen = new Set<string>()
    const messages = Array.isArray(event.messages) ? event.messages : []
    for (const message of messages) {
      const content = (message as { content?: unknown } | null)?.content
      if (!Array.isArray(content)) continue
      for (const part of content) {
        const meta = (part as { attachment?: TrajectoryAttachment } | null)?.attachment
        if (meta?.id && !seen.has(meta.id)) { seen.add(meta.id); out.push(meta) }
      }
    }
    return out
  })

  const rawImages = computed(() => {
    const event = rawData.value
    if (!event) return [] as string[]
    const out: string[] = []
    const messages = Array.isArray(event.messages) ? event.messages : []
    for (const message of messages) {
      const content = (message as { content?: unknown } | null)?.content
      if (!Array.isArray(content)) continue
      for (const part of content) {
        const image = (part as {
          image_url?: { url?: string }
          attachment?: { url?: string }
        } | null)
        const attachmentUrl = image?.attachment?.url
        if (typeof attachmentUrl === 'string') { out.push(attachmentUrl); continue }
        const url = image?.image_url?.url
        if (typeof url === 'string' && url.startsWith('anka-attachment://')) {
          out.push(`/api/attachments/${url.slice('anka-attachment://'.length)}`)
        } else if (typeof url === 'string') {
          out.push(url)
        }
      }
    }
    return out
  })

  const hasInlineImages = computed(() => rawImages.value.some((url) => url.startsWith('data:image/')))
  const hasAttachmentRefs = computed(() => JSON.stringify(rawData.value ?? {}).includes('anka-attachment://'))
  const prettyRaw = computed(() => JSON.stringify(rawData.value, (_key, value) => (
    !showDataUrls.value && typeof value === 'string'
      && value.startsWith('data:image/') && value.length > 200
      ? `[图片 data URL，${value.length} 字符，已在上方展示]`
      : value
  ), 2))

  return {
    rawLoading, rawError, rawData, rawImages, rawAttachments,
    hasInlineImages, hasAttachmentRefs, prettyRaw, showDataUrls,
  }
}
