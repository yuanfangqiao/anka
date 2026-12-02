<script setup lang="ts">
import { computed } from 'vue'
import { appRuntime } from '../../runtime/appRuntime'

const props = defineProps<{ appId: string; active: boolean }>()
const state = computed(() => props.active ? 'active' : appRuntime.runs.has(props.appId) ? 'background' : 'closed')
</script>

<template>
  <!-- 选中项使用外环。原长线样式暂保留：
       state === 'active' ? 'w-3 bg-[var(--dock-selection)]' : -->
  <span class="pointer-events-none block size-[3px] shrink-0 rounded-full transition-all duration-micro"
    :class="state === 'background' ? 'bg-ink-2' : 'bg-transparent'"
    :data-dock-indicator="appId" :data-state="state" aria-hidden="true"></span>
</template>
