<script setup lang="ts">
/** 轨迹工具栏：时长 / 轮次 / 调用 / 子调用折叠 + 搜索（移植自 DSH TrajectoryToolbar）。 */
import { Search } from 'lucide-vue-next'
import { TEXT } from './labels'

defineProps<{
  actualDuration: boolean
  allTurnsCollapsed: boolean
  allAssistantsCollapsed: boolean
  allSubCallsCollapsed: boolean
  hasSubCalls: boolean
  searchQuery: string
}>()

const emit = defineEmits<{
  'update:actualDuration': [value: boolean]
  toggleAllTurns: []
  toggleAllAssistants: []
  toggleAllSubCalls: []
  'update:searchQuery': [value: string]
}>()
</script>

<template>
  <div class="traj-toolbar" role="toolbar" :aria-label="TEXT.toolbarAria">
    <div class="traj-toolbar-inner">
      <div class="traj-toolbar-actions">
        <button
          type="button"
          class="traj-toolbar-toggle"
          :aria-pressed="actualDuration"
          :aria-label="TEXT.useActualDuration"
          :title="actualDuration ? TEXT.useEqualWidth : TEXT.useActualDuration"
          @click="emit('update:actualDuration', !actualDuration)"
        >
          <svg class="traj-toolbar-icon" viewBox="0 0 16 16" fill="none" aria-hidden="true">
            <circle cx="8" cy="8" r="5.25" />
            <path d="M8 4.75V8l2.25 1.5" />
          </svg>
          {{ TEXT.duration }}
        </button>
        <button
          type="button"
          class="traj-toolbar-action"
          :aria-pressed="allTurnsCollapsed"
          :aria-label="allTurnsCollapsed ? TEXT.expandTurns : TEXT.collapseTurns"
          :title="allTurnsCollapsed ? TEXT.expandTurns : TEXT.collapseTurns"
          @click="emit('toggleAllTurns')"
        >
          <span class="traj-toolbar-glyph" aria-hidden="true">{{ allTurnsCollapsed ? '⊞' : '⊟' }}</span>
          {{ TEXT.turns }}
        </button>
        <button
          type="button"
          class="traj-toolbar-action"
          :aria-pressed="allAssistantsCollapsed"
          :aria-label="allAssistantsCollapsed ? TEXT.expandCalls : TEXT.collapseCalls"
          :title="allAssistantsCollapsed ? TEXT.expandCalls : TEXT.collapseCalls"
          @click="emit('toggleAllAssistants')"
        >
          <span class="traj-toolbar-glyph" aria-hidden="true">{{ allAssistantsCollapsed ? '⊞' : '⊟' }}</span>
          {{ TEXT.calls }}
        </button>
        <button
          type="button"
          class="traj-toolbar-action"
          :disabled="!hasSubCalls"
          :aria-pressed="allSubCallsCollapsed"
          :aria-label="allSubCallsCollapsed ? TEXT.expandSubCalls : TEXT.collapseSubCalls"
          :title="hasSubCalls ? (allSubCallsCollapsed ? TEXT.expandSubCalls : TEXT.collapseSubCalls) : '本次运行没有子调用'"
          @click="hasSubCalls && emit('toggleAllSubCalls')"
        >
          <span class="traj-toolbar-glyph" aria-hidden="true">{{ allSubCallsCollapsed ? '⊞' : '⊟' }}</span>
          {{ TEXT.subCalls }}
        </button>
      </div>
      <label class="traj-toolbar-search">
        <Search :size="11" class="traj-toolbar-search-icon" />
        <input
          type="search"
          class="traj-toolbar-search-input"
          :aria-label="TEXT.search"
          :placeholder="TEXT.searchPlaceholder"
          :value="searchQuery"
          @input="emit('update:searchQuery', ($event.target as HTMLInputElement).value)"
        />
      </label>
    </div>
  </div>
</template>

<style src="./trajectory-toolbar.css"></style>
