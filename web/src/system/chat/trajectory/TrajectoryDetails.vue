<script setup lang="ts">
/** 轨迹检查器：概述 / 预览 / 原始内容 / 来源（对齐 DSH 事件详情面板）。 */
import { computed, ref, toRef, watch } from 'vue'
import { X } from 'lucide-vue-next'
import AttachmentCard from './AttachmentCard.vue'
import { KIND_LABEL, TEXT } from './labels'
import { useTrajectoryRaw } from './useTrajectoryRaw'
import { formatDurationMillis } from './timeline'
import type { TrajectoryCell, TrajectoryGroup } from './types'

const props = defineProps<{
  cell: TrajectoryCell
  turn: number
  group: TrajectoryGroup
  sessionId: string
}>()

const emit = defineEmits<{ close: [] }>()

type TabId = 'overview' | 'preview' | 'prompt' | 'payload' | 'result' | 'timing' | 'raw'
  | 'source' | 'request' | 'response'

const pointerLabels = { click: '实际点击', command_entry: '命令入口', app_entry: '应用入口',
  navigation: '命令执行后的导航项', none: '保留上次位置或待命点' }
const activeTab = ref<TabId>('overview')
const unix = ref(false)
const copied = ref(false)

watch(() => props.cell.index, () => { activeTab.value = 'overview'; copied.value = false })

const tabs = computed<{ id: TabId; label: string }[]>(() => {
  let list: { id: TabId; label: string }[]
  if (props.cell.kind === 'system') {
    list = [
      { id: 'overview', label: TEXT.tabSummary },
      { id: 'prompt', label: TEXT.tabSystemPrompt },
      { id: 'raw', label: TEXT.tabRaw },
      { id: 'source', label: TEXT.tabSource },
    ]
  } else if (props.cell.kind === 'tool') {
    list = [
      { id: 'overview', label: TEXT.tabSummary },
      ...(props.cell.inputDetail ? [{ id: 'payload' as const, label: TEXT.tabPayload }] : []),
      { id: 'result', label: TEXT.tabResult },
      { id: 'timing', label: TEXT.tabTiming },
      { id: 'raw', label: TEXT.tabRaw },
      { id: 'source', label: TEXT.tabSource },
    ]
  } else {
    list = [
      { id: 'overview', label: TEXT.tabSummary },
      { id: 'preview', label: TEXT.tabPreview },
      { id: 'raw', label: TEXT.tabRaw },
      { id: 'source', label: TEXT.tabSource },
    ]
  }
  if (props.group.request_line) list.push({ id: 'request', label: '请求' })
  if (props.group.response_line) list.push({ id: 'response', label: '响应' })
  return list
})

const rawLine = computed(() => activeTab.value === 'request'
  ? props.group.request_line
  : activeTab.value === 'response' ? props.group.response_line : undefined)
const { rawLoading, rawError, rawData, rawImages, rawAttachments,
  hasInlineImages, hasAttachmentRefs, prettyRaw, showDataUrls } = useTrajectoryRaw(toRef(props, 'sessionId'), rawLine, computed(() => props.cell.index))

const status = computed(() => {
  if (props.cell.isError || props.cell.status === 'error') return TEXT.statusFailed
  if (props.cell.status === 'running'
    || (props.cell.kind === 'message' && props.cell.assistantMetrics?.completedTime === null)) return TEXT.statusRunning
  return TEXT.statusCompleted
})

const durationMs = computed(() => props.cell.timeSeconds === null ? null : props.cell.timeSeconds * 1000)
const ttftMs = computed(() => {
  const metrics = props.cell.assistantMetrics
  if (!metrics?.timingRecorded || metrics.firstTokenTime === null) return null
  return metrics.firstTokenTime - metrics.stepStartTime
})
const generationMs = computed(() => {
  const metrics = props.cell.assistantMetrics
  if (!metrics?.timingRecorded || metrics.firstTokenTime === null || metrics.completedTime === null) return null
  return metrics.completedTime - metrics.firstTokenTime
})

function fmtClock(ts: number): string {
  if (unix.value) return `${ts}`
  const date = new Date(ts)
  return date.toLocaleString('zh-CN', {
    hour12: false, year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit',
  }) + `.${String(date.getMilliseconds()).padStart(3, '0')}`
}

const chars = computed(() => {
  const c = props.cell
  return (c.inputDetail?.length ?? 0) + (c.outputDetail?.length ?? 0) + (c.thinkingDetail?.length ?? 0)
})

const rawText = computed(() => JSON.stringify(props.cell.raw ?? {}, null, 2))
const sourceText = computed(() => JSON.stringify({
  file: `data/ai/sessions/${props.sessionId}.jsonl`,
  line: props.cell.line ?? null,
  event: props.cell.raw ?? null,
}, null, 2))
const sourceJson = computed(() => props.cell.messageSource === undefined
  ? JSON.stringify({ recorded: false }, null, 2)
  : JSON.stringify(props.cell.messageSource, null, 2))

async function copy(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    copied.value = true
    window.setTimeout(() => { copied.value = false }, 1200)
  } catch { /* 剪贴板不可用时静默 */ }
}

const overviewText = computed(() => {
  if (props.cell.kind === 'user' || props.cell.kind === 'context') return props.cell.inputDetail ?? ''
  if (props.cell.kind === 'message') return props.cell.outputDetail ?? props.cell.thinkingDetail ?? ''
  return ''
})

const previewThinking = computed(() => props.cell.kind === 'message'
  ? props.cell.thinkingDetail ?? '' : '')
const previewOutput = computed(() => {
  if (props.cell.kind === 'message') return props.cell.outputDetail ?? ''
  if (props.cell.kind === 'user' || props.cell.kind === 'context') return props.cell.inputDetail ?? ''
  return ''
})
</script>

<template>
  <aside class="traj-details" :aria-label="TEXT.eventDetail">
    <div class="traj-details-header">
      <div class="traj-details-title">
        <span class="traj-kind-tag" :class="`traj-tag-${cell.kind}`">{{ KIND_LABEL[cell.kind] }}</span>
        <span class="traj-details-location">{{ TEXT.turnLabel(turn) }} · {{ group.title }}</span>
      </div>
      <button type="button" class="traj-details-close" :aria-label="TEXT.close" @click="emit('close')">
        <X :size="15" />
      </button>
    </div>
    <div class="traj-detail-tabs" role="tablist" :aria-label="TEXT.eventDetail">
      <button
        v-for="tab in tabs"
        :key="tab.id"
        type="button"
        role="tab"
        class="traj-detail-tab"
        :class="{ 'traj-detail-tab-active': activeTab === tab.id }"
        :aria-selected="activeTab === tab.id"
        @click="activeTab = tab.id"
      >
        {{ tab.label }}
      </button>
    </div>

    <div class="traj-detail-body">
      <template v-if="activeTab === 'overview'">
      <p v-if="overviewText" class="traj-overview-text">{{ overviewText }}</p>
      <div v-if="cell.attachments?.length" class="traj-overview-attachments">
        <ul class="traj-attachments">
          <AttachmentCard v-for="item in cell.attachments" :key="item.id" :attachment="item" />
        </ul>
      </div>
      <dl class="traj-overview">
        <div><dt>{{ TEXT.status }}</dt><dd :class="{ 'traj-error-text': status === TEXT.statusFailed }">{{ status }}</dd></div>
        <div><dt>{{ TEXT.turnAndStep }}</dt><dd>{{ TEXT.turnLabel(turn) }} · {{ group.title }}</dd></div>
        <div v-if="cell.pointerSource"><dt>光标位置来源</dt><dd>{{ pointerLabels[cell.pointerSource] }}</dd></div>
        <div v-if="cell.toolName"><dt>{{ TEXT.tool }}</dt><dd>{{ cell.toolName }}</dd></div>
        <div><dt>{{ TEXT.startedAt }}</dt>
          <dd>
            <button type="button" class="traj-timestamp-toggle" :title="unix ? '显示本地时间' : '显示 Unix 时间戳'"
                    @click="unix = !unix">{{ fmtClock(cell.startedAt) }}</button>
          </dd>
        </div>
        <div><dt>{{ TEXT.totalDuration }}</dt><dd>{{ formatDurationMillis(durationMs) }}</dd></div>
        <div v-if="ttftMs !== null"><dt>{{ TEXT.ttft }}</dt><dd>{{ formatDurationMillis(ttftMs) }}</dd></div>
        <div v-if="generationMs !== null"><dt>{{ TEXT.generation }}</dt><dd>{{ formatDurationMillis(generationMs) }}</dd></div>
        <div><dt>{{ TEXT.throughput }}</dt><dd class="traj-muted">{{ TEXT.notAvailable }}</dd></div>
        <div><dt>{{ TEXT.usage }}</dt><dd class="traj-muted">{{ TEXT.noUsage }}</dd></div>
        <div><dt>{{ TEXT.characters }}</dt><dd>{{ chars }}</dd></div>
        <div v-if="cell.images?.length"><dt>图片</dt><dd>{{ cell.images.length }} 张</dd></div>
        <div v-if="group.request_images"><dt>请求图片</dt><dd>{{ group.request_images }} 张</dd></div>
        <div v-if="group.request_line"><dt>请求记录</dt><dd>#{{ group.request_line }}</dd></div>
        <div v-if="group.response_line"><dt>响应记录</dt><dd>#{{ group.response_line }}</dd></div>
        <div><dt>{{ TEXT.sourceLine }}</dt><dd>{{ cell.line ?? '—' }}</dd></div>
      </dl>
      </template>

      <div v-else-if="activeTab === 'preview'" class="traj-preview">
        <section v-if="previewThinking" class="traj-preview-section">
          <h3>{{ TEXT.thinking }}</h3>
          <pre class="traj-pre">{{ previewThinking }}</pre>
        </section>
        <section v-if="previewOutput" class="traj-preview-section">
          <h3>{{ cell.kind === 'message' ? TEXT.output : TEXT.input }}</h3>
          <pre class="traj-pre">{{ previewOutput }}</pre>
        </section>
        <ul v-if="cell.attachments?.length" class="traj-attachments">
          <AttachmentCard v-for="item in cell.attachments" :key="item.id" :attachment="item" />
        </ul>
        <div v-else-if="cell.images?.length" class="traj-preview-images">
          <img v-for="(img, i) in cell.images" :key="i" :src="img" alt="附件图片" />
        </div>
        <p v-if="!previewThinking && !previewOutput && !cell.images?.length && !cell.attachments?.length" class="traj-muted">{{ TEXT.noContent }}</p>
      </div>

      <div v-else-if="activeTab === 'prompt'" class="traj-preview">
        <pre class="traj-pre">{{ cell.inputDetail || TEXT.noContent }}</pre>
      </div>

      <div v-else-if="activeTab === 'payload'" class="traj-preview">
        <pre class="traj-pre">{{ cell.inputDetail || TEXT.noPayload }}</pre>
      </div>

      <div v-else-if="activeTab === 'result'" class="traj-preview">
        <pre v-if="cell.outputDetail" class="traj-pre" :class="{ 'traj-error-text': cell.isError }">{{ cell.outputDetail }}</pre>
        <p v-else class="traj-muted">{{ TEXT.noResult }}</p>
      </div>

      <div v-else-if="activeTab === 'timing'" class="traj-overview">
        <div><dt>{{ TEXT.startedAt }}</dt><dd>{{ fmtClock(cell.startedAt) }}</dd></div>
        <div><dt>{{ TEXT.totalDuration }}</dt><dd>{{ formatDurationMillis(durationMs) }}</dd></div>
        <div><dt>{{ TEXT.ttft }}</dt><dd>{{ ttftMs === null ? TEXT.notAvailable : formatDurationMillis(ttftMs) }}</dd></div>
        <div><dt>{{ TEXT.generation }}</dt><dd>{{ generationMs === null ? TEXT.notAvailable : formatDurationMillis(generationMs) }}</dd></div>
        <div><dt>{{ TEXT.throughput }}</dt><dd class="traj-muted">{{ TEXT.notAvailable }}</dd></div>
      </div>

      <div v-else-if="activeTab === 'raw'" class="traj-preview">
        <div class="traj-detail-actions">
          <button type="button" class="traj-detail-action" @click="copy(rawText)">
            {{ copied ? TEXT.copied : TEXT.copy }}
          </button>
        </div>
        <pre class="traj-pre traj-json">{{ rawText }}</pre>
      </div>

      <div v-else-if="activeTab === 'source'" class="traj-preview">
        <h3>{{ TEXT.tabSource }}</h3>
        <pre class="traj-pre traj-json">{{ sourceText }}</pre>
        <h3>messageSource</h3>
        <pre class="traj-pre traj-json">{{ sourceJson }}</pre>
      </div>

      <div v-else-if="activeTab === 'request' || activeTab === 'response'" class="traj-preview">
        <div class="traj-detail-actions">
          <span class="traj-raw-note">
            {{ TEXT.turnLabel(turn) }} · {{ group.title }} ·
            {{ activeTab === 'request' ? '请求原文' : '响应原文' }}
          </span>
          <button
            v-if="rawData && hasInlineImages"
            type="button"
            class="traj-detail-action"
            @click="showDataUrls = !showDataUrls"
          >
            {{ showDataUrls ? '折叠 data URL' : '显示 data URL' }}
          </button>
          <button
            v-if="rawData"
            type="button"
            class="traj-detail-action"
            @click="copy(JSON.stringify(rawData, null, 2))"
          >
            {{ copied ? TEXT.copied : TEXT.copy }}
          </button>
        </div>
        <p v-if="rawLoading" class="traj-muted">正在加载原文…</p>
        <p v-else-if="rawError" class="traj-error-text">{{ rawError }}</p>
        <template v-else-if="rawData">
          <ul v-if="rawAttachments.length" class="traj-attachments">
            <AttachmentCard v-for="item in rawAttachments" :key="item.id" :attachment="item" />
          </ul>
          <div v-else-if="rawImages.length" class="traj-preview-images traj-raw-images">
            <img v-for="(image, i) in rawImages" :key="i" :src="image" alt="请求图片" />
          </div>
          <p v-if="hasAttachmentRefs" class="traj-muted traj-raw-note">
            图片以附件引用保存（anka-attachment://…）；上方为预览，JSON 保留引用与元数据。
          </p>
          <p v-else-if="hasInlineImages && !showDataUrls" class="traj-muted traj-raw-note">
            图片已在上方展示；JSON 中的 data URL 以占位显示，点击「显示 data URL」或复制可取得完整原文。
          </p>
          <pre class="traj-pre traj-json">{{ prettyRaw }}</pre>
        </template>
      </div>
    </div>
  </aside>
</template>

<style src="./trajectory-details.css"></style>
