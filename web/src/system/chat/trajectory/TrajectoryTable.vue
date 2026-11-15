<script setup lang="ts">
/** 轨迹账本：轮次/步骤分组的事件表（对齐 DSH TrajectoryTable 的行结构）。 */
import { computed, nextTick, ref, watch } from 'vue'
import {
  Info, Settings, Sparkles, User, Wrench,
} from 'lucide-vue-next'
import { KIND_LABEL, TEXT } from './labels'
import { displayText, recordKey, resultText } from './useTrajectoryRecords'
import type { TableRecord, TrajectoryCellKind } from './types'

const props = defineProps<{
  records: readonly TableRecord[]
  selectedIndex: number | null
  timelineFocusIndexes: ReadonlySet<number> | null
  searchMatchIndexes: ReadonlySet<number> | null
  focusIndex?: number | null
}>()

const emit = defineEmits<{
  select: [index: number]
  'toggle-turn': [turn: number]
  'toggle-assistant': [key: string]
  'toggle-tool': [key: string]
}>()

const pane = ref<HTMLElement>()

const KIND_ICON = {
  system: Settings,
  user: User,
  context: Info,
  message: Sparkles,
  tool: Wrench,
} as const

const activeTurn = computed(() => {
  if (props.selectedIndex === null) return null
  return props.records.find((record) => record.cell.index === props.selectedIndex)?.turn ?? null
})

const tags = computed(() => props.records.map((record) => ({
  kindClass: `traj-tag-${record.cell.kind}`,
  icon: KIND_ICON[record.cell.kind],
  label: KIND_LABEL[record.cell.kind],
})))

function rowText(record: TableRecord): string {
  if (record.collapsedSummary !== undefined) return record.collapsedSummary
  return displayText(record.cell) || TEXT.noContent
}

function rowResult(record: TableRecord): string | undefined {
  if (record.collapsedSummary !== undefined) return undefined
  return resultText(record.cell)
}

function focusState(record: TableRecord): string | undefined {
  if (props.timelineFocusIndexes === null) return undefined
  return props.timelineFocusIndexes.has(record.cell.index) ? 'inside' : 'outside'
}

function onRowClick(record: TableRecord) {
  if (record.collapsedSummary !== undefined) {
    expand(record)
    return
  }
  emit('select', record.cell.index)
}

function expand(record: TableRecord) {
  if (record.collapsedSummaryKind === 'turn') emit('toggle-turn', record.turn)
  else if (record.collapsedSummaryKind === 'assistant') emit('toggle-assistant', recordKey(record.cell))
  else if (record.collapsedSummaryKind === 'tool') emit('toggle-tool', recordKey(record.cell))
}

function onRowDblclick(record: TableRecord) {
  if (record.collapsedSummary !== undefined) return
  if (record.cell.kind === 'message' && props.records.some((candidate) =>
    candidate.cell.kind === 'tool' && candidate.section === record.section
    && candidate.group === record.group && candidate.cell.index > record.cell.index)) {
    emit('toggle-assistant', recordKey(record.cell))
    return
  }
  if (record.turnStart) emit('toggle-turn', record.turn)
}

function onRowKey(event: KeyboardEvent, record: TableRecord) {
  if (event.key !== 'Enter' && event.key !== ' ') return
  event.preventDefault()
  onRowClick(record)
}

function scrollTo(index: number | null | undefined) {
  if (index === null || index === undefined) return
  void nextTick().then(() => {
    const row = pane.value?.querySelector<HTMLElement>(`[data-record-index="${index}"]`)
    row?.scrollIntoView({ block: 'nearest' })
  })
}

watch(() => props.selectedIndex, scrollTo)
watch(() => props.focusIndex, scrollTo)
</script>

<template>
  <div ref="pane" class="traj-table-pane" @click.self="emit('select', -1)">
    <table class="traj-table">
      <colgroup>
        <col class="traj-event-column" />
        <col class="traj-content-column" />
      </colgroup>
      <tbody>
        <tr
          v-for="(record, i) in records"
          :key="`${record.cell.index}-${i}`"
          :tabindex="record.collapsedSummary === undefined ? 0 : -1"
          :aria-selected="selectedIndex === record.cell.index"
          :data-kind="record.cell.kind"
          :data-record-index="record.collapsedSummary === undefined ? record.cell.index : undefined"
          :data-selected="selectedIndex === record.cell.index || undefined"
          :data-error="record.cell.isError || undefined"
          :data-turn-start="record.turnStart || undefined"
          :data-turn-end="record.turnEnd || undefined"
          :data-group-start="record.groupStart || undefined"
          :data-collapsed-summary="record.collapsedSummaryKind"
          :data-timeline-focus="focusState(record)"
          @click="onRowClick(record)"
          @dblclick="onRowDblclick(record)"
          @keydown="onRowKey($event, record)"
        >
          <td class="traj-event">
            <span v-if="activeTurn === record.turn && selectedIndex !== null" class="traj-turn-rail" aria-hidden="true" />
            <span v-if="selectedIndex === record.cell.index" class="traj-selection-rail" aria-hidden="true" />
            <span
              v-if="record.turnStart && record.collapsedSummary === undefined"
              class="traj-turn-label"
              :class="{ 'traj-turn-label-active': activeTurn === record.turn }"
            >
              <span class="traj-turn-label-full">{{ TEXT.turnLabel(record.turn) }}</span>
              <span class="traj-turn-label-compact">#{{ record.turn }}</span>
            </span>
            <span
              v-if="record.groupStart && record.collapsedSummary === undefined"
              class="traj-request-boundary"
              aria-hidden="true"
            />
            <div class="traj-event-inner">
              <span v-if="record.collapsedSummary === undefined" class="traj-kind-slot">
                <span class="traj-kind-tag" :class="tags[i]?.kindClass">
                  <component :is="tags[i]?.icon" :size="11" class="traj-kind-icon" />
                  <span class="traj-kind-label">{{ tags[i]?.label }}</span>
                </span>
              </span>
            </div>
          </td>
          <td class="traj-content">
            <div class="traj-row-line">
              <span v-if="record.cell.images?.length" class="traj-row-images">
                <img
                  v-for="(image, imageIndex) in record.cell.images.slice(0, 3)"
                  :key="imageIndex"
                  :src="image"
                  alt="轨迹图片"
                />
                <span v-if="record.cell.images.length > 3" class="traj-row-image-more">
                  +{{ record.cell.images.length - 3 }}
                </span>
              </span>
              <span
                v-if="record.collapsedSummary !== undefined"
                class="traj-collapsed"
                :title="record.collapsedSummary"
              >
                <span class="traj-collapsed-ellipsis">…</span>
                <span class="traj-collapsed-text">{{ record.collapsedSummary }}</span>
              </span>
              <span
                v-else
                class="traj-row-text"
                :class="{ 'traj-row-text-result': rowResult(record) !== undefined }"
                :title="rowResult(record) ? `${rowText(record)} → ${rowResult(record)}` : rowText(record)"
              >
                <span class="traj-row-request">{{ rowText(record) }}</span>
                <span v-if="rowResult(record)" class="traj-inline-result" :class="{ 'traj-inline-error': record.cell.isError }">
                  <span class="traj-arrow">→</span>
                  <span class="traj-inline-result-text">{{ rowResult(record) }}</span>
                </span>
              </span>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style src="./trajectory-table.css"></style>
