<script setup lang="ts">
/** 「轨迹」标签页：工具栏 + 时间概览 + 事件账本 + 检查器（DSH 结构移植）。 */
import { computed, ref, toRef, watch } from 'vue'
import { Loader2, RefreshCw } from 'lucide-vue-next'
import { isMobile } from '../../../composables/useBreakpoint'
import { useChat } from '../useChat'
import { TEXT } from './labels'
import TrajectoryDetails from './TrajectoryDetails.vue'
import TrajectoryTable from './TrajectoryTable.vue'
import TrajectoryTimeline from './TrajectoryTimeline.vue'
import TrajectoryToolbar from './TrajectoryToolbar.vue'
import { trajectoryTimelineFocusIndexes, type TrajectoryTimeRange } from './timeline'
import { useTrajectory } from './useTrajectory'
import {
  collapseCallRecords, collapseTurnRecords, filterRecords, flattenRecords,
  recordKey, searchMatches,
} from './useTrajectoryRecords'
import type { TableRecord } from './types'

const props = defineProps<{ sessionId: string }>()

const { sending } = useChat()
const { data, loading, error, reload } = useTrajectory(toRef(props, 'sessionId'), sending)

const actualDuration = ref(localStorage.getItem('anka.trajectory.actualDuration') !== '0')
const collapsedTurns = ref<Set<number>>(new Set())
const collapsedAssistants = ref<Set<string>>(new Set())
const collapsedTools = ref<Set<string>>(new Set())
const searchQuery = ref('')
const timelineRange = ref<TrajectoryTimeRange | null>(null)
const selectedIndex = ref<number | null>(null)
const focusIndex = ref<number | null>(null)
const detailsWidth = ref<number | null>(null)
const splitEl = ref<HTMLElement>()

const turns = computed(() => data.value?.turns ?? [])
const mode = computed(() => actualDuration.value ? 'duration' as const : 'sequence' as const)
const allRecords = computed(() => flattenRecords(turns.value))
const matches = computed(() => searchMatches(turns.value, searchQuery.value))
const timelineFocusIndexes = computed(() => timelineRange.value === null ? null
  : trajectoryTimelineFocusIndexes(turns.value, timelineRange.value, mode.value))

const collapsibleTurnIds = computed(() => turns.value
  .filter((turn) => turn.groups.reduce((count, group) =>
    count + group.cells.filter((cell) => cell.kind !== 'system').length, 0) > 1)
  .map((turn) => turn.turn))

const collapsibleAssistantIds = computed(() => allRecords.value.flatMap((record, index) => {
  if (record.cell.kind !== 'message') return []
  const next = allRecords.value[index + 1]
  return next?.cell.kind === 'tool' && next.section === record.section && next.group === record.group
    ? [recordKey(record.cell)] : []
}))

const collapsibleToolIds = computed(() => [] as string[])   // Anka 暂无子调用

const allTurnsCollapsed = computed(() => collapsibleTurnIds.value.length > 0
  && collapsibleTurnIds.value.every((turn) => collapsedTurns.value.has(turn)))
const allAssistantsCollapsed = computed(() => collapsibleAssistantIds.value.length > 0
  && collapsibleAssistantIds.value.every((key) => collapsedAssistants.value.has(key)))
const allSubCallsCollapsed = computed(() => false)

const records = computed<TableRecord[]>(() => {
  if (matches.value !== null) return filterRecords(allRecords.value, matches.value)
  let result = allRecords.value
  if (collapsedTurns.value.size) result = collapseTurnRecords(result, collapsedTurns.value)
  if (collapsedAssistants.value.size) result = collapseCallRecords(result, collapsedAssistants.value, 'assistant')
  if (collapsedTools.value.size) result = collapseCallRecords(result, collapsedTools.value, 'tool')
  return result
})

const selected = computed(() => {
  if (selectedIndex.value === null) return null
  for (const turn of turns.value) {
    for (const group of turn.groups) {
      const cell = group.cells.find((candidate) => candidate.index === selectedIndex.value)
      if (cell) return { cell, turn: turn.turn, group }
    }
  }
  return null
})

watch(() => props.sessionId, () => {
  selectedIndex.value = null
  focusIndex.value = null
  timelineRange.value = null
  searchQuery.value = ''
  collapsedTurns.value = new Set()
  collapsedAssistants.value = new Set()
  collapsedTools.value = new Set()
})

function toggleActualDuration(value: boolean) {
  actualDuration.value = value
  localStorage.setItem('anka.trajectory.actualDuration', value ? '1' : '0')
  timelineRange.value = null
}

function toggleAllTurns() {
  collapsedTurns.value = allTurnsCollapsed.value
    ? new Set()
    : new Set(collapsibleTurnIds.value)
}

function toggleAllAssistants() {
  collapsedAssistants.value = allAssistantsCollapsed.value
    ? new Set()
    : new Set(collapsibleAssistantIds.value)
}

function toggleTurn(turn: number) {
  const next = new Set(collapsedTurns.value)
  next.has(turn) ? next.delete(turn) : next.add(turn)
  collapsedTurns.value = next
}

function toggleAssistant(key: string) {
  const next = new Set(collapsedAssistants.value)
  next.has(key) ? next.delete(key) : next.add(key)
  collapsedAssistants.value = next
}

function toggleTool(key: string) {
  const next = new Set(collapsedTools.value)
  next.has(key) ? next.delete(key) : next.add(key)
  collapsedTools.value = next
}

function selectRecord(index: number) {
  if (index < 0) { selectedIndex.value = null; return }
  selectedIndex.value = index
}

// ─── 检查器宽度拖拽（DSH details resize handle）───
function clampWidth(width: number): number {
  const splitWidth = splitEl.value?.getBoundingClientRect().width ?? 900
  return Math.min(Math.max(320, width), Math.min(560, Math.max(320, splitWidth - 280)))
}

function startResize(event: PointerEvent) {
  const wrap = (event.currentTarget as HTMLElement).parentElement
  if (!wrap) return
  const startX = event.clientX
  const startWidth = wrap.getBoundingClientRect().width
  const move = (ev: PointerEvent) => { detailsWidth.value = clampWidth(startWidth + startX - ev.clientX) }
  const up = () => {
    window.removeEventListener('pointermove', move)
    window.removeEventListener('pointerup', up)
  }
  window.addEventListener('pointermove', move)
  window.addEventListener('pointerup', up)
  event.preventDefault()
}

// 数据从 404 → 可用（新会话第一次 run）时自动出现
watch(() => data.value, (value) => {
  if (value && selectedIndex.value !== null
    && !value.turns.some((turn) => turn.groups.some((group) =>
      group.cells.some((cell) => cell.index === selectedIndex.value)))) {
    selectedIndex.value = null
  }
})
</script>

<template>
  <div class="traj-root">
    <TrajectoryToolbar
      :actual-duration="actualDuration"
      :all-turns-collapsed="allTurnsCollapsed"
      :all-assistants-collapsed="allAssistantsCollapsed"
      :all-sub-calls-collapsed="allSubCallsCollapsed"
      :has-sub-calls="collapsibleToolIds.length > 0"
      :search-query="searchQuery"
      @update:actual-duration="toggleActualDuration"
      @toggle-all-turns="toggleAllTurns"
      @toggle-all-assistants="toggleAllAssistants"
      @toggle-all-sub-calls="collapsedTools = new Set()"
      @update:search-query="searchQuery = $event"
    />

    <div v-if="!sessionId" class="traj-empty">
      <p>发送一条消息后，这里会记录每一步的输入、模型、工具与耗时。</p>
    </div>
    <div v-else-if="loading && !data" class="traj-empty">
      <Loader2 :size="16" class="animate-spin" />
      <p>{{ TEXT.loading }}</p>
    </div>
    <div v-else-if="error && !data" class="traj-empty">
      <p>{{ error }}</p>
      <button type="button" class="traj-retry" @click="reload">
        <RefreshCw :size="12" /> 重试
      </button>
    </div>
    <div v-else-if="data && !turns.length" class="traj-empty">
      <p>{{ sending ? TEXT.emptyRunning : TEXT.empty }}</p>
    </div>
    <template v-else-if="data">
      <TrajectoryTimeline
        :turns="turns"
        :mode="mode"
        :range="timelineRange"
        :selected-index="selectedIndex"
        :search-match-indexes="matches"
        @update:range="timelineRange = $event"
        @select="selectRecord"
        @focus="focusIndex = $event"
      />
      <div ref="splitEl" class="traj-split">
        <TrajectoryTable
          :records="records"
          :selected-index="selectedIndex"
          :timeline-focus-indexes="timelineFocusIndexes"
          :search-match-indexes="matches"
          :focus-index="focusIndex"
          @select="selectRecord"
          @toggle-turn="toggleTurn"
          @toggle-assistant="toggleAssistant"
          @toggle-tool="toggleTool"
        />
        <div
          v-if="selected"
          class="traj-details-wrap"
          :class="{ 'traj-details-mobile': isMobile }"
          :style="detailsWidth === null ? undefined : { width: `${detailsWidth}px` }"
        >
          <div
            v-if="!isMobile"
            class="traj-resize"
            role="separator"
            aria-orientation="vertical"
            :aria-label="TEXT.resize"
            :title="TEXT.resizeTitle"
            @pointerdown="startResize"
            @dblclick="detailsWidth = null"
          />
          <TrajectoryDetails
            :cell="selected.cell"
            :turn="selected.turn"
            :group="selected.group"
            :session-id="sessionId"
            @close="selectedIndex = null"
          />
        </div>
      </div>
    </template>
    <div v-else class="traj-empty">
      <p>{{ TEXT.empty }}</p>
    </div>
  </div>
</template>

<style src="./trajectory.css"></style>
