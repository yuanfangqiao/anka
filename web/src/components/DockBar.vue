<script setup lang="ts">
import { computed, provide } from 'vue'
import { useDock } from './dock/useDock'
import { DOCK_CONTEXT } from './dock/dockContext'
import DesktopDock from './dock/DesktopDock.vue'
import MobileDock from './dock/MobileDock.vue'
import DockMenu from './dock/DockMenu.vue'

const props = defineProps<{ desktop?: boolean; reservedWidth?: number }>()
const minimized = defineModel<boolean>('minimized', { default: false })
const dock = useDock(props, minimized)
provide(DOCK_CONTEXT, dock)
const { dockApps, expanded, dockScale, pillWidth } = dock
const desktopBaseHeight = 74
const height = computed(() => minimized.value
  ? '0px'
  : props.desktop ? desktopBaseHeight * dockScale.value + 'px' : 'var(--agent-size)')

defineExpose({
  gestureStart: dock.gestureStart,
  gestureMove: dock.gestureMove,
  closeExpanded: () => { expanded.value = false },
})
const width = computed(() => props.desktop && props.reservedWidth
  ? Math.max(100, Number.parseFloat(pillWidth.value) * dockScale.value) + 'px'
  : '100%')
</script>

<template>
  <div
    v-if="desktop || dockApps.length"
    data-web-use-dock
    class="relative z-40 w-full transition-[height] duration-300 ease-out"
    :style="{ height, width }"
  >
    <!-- 遮罩留在缩放层外，始终覆盖整个视口。 -->
    <Transition name="dock-shade" :css="!desktop">
      <div
        v-if="expanded"
        class="fixed inset-0 -z-10 bg-black/30 backdrop-blur-[2px]"
        @click="expanded = false"
      ></div>
    </Transition>
    <div
      v-if="desktop"
      class="absolute inset-x-0 bottom-0 flex items-end origin-bottom"
      :style="{ height: desktopBaseHeight + 'px', transform: `scale(${dockScale})` }"
    >
      <DesktopDock />
    </div>
    <MobileDock v-else />
    <DockMenu />
  </div>
</template>

<style scoped>
.dock-shade-enter-active, .dock-shade-leave-active { transition: opacity .25s ease; }
.dock-shade-enter-from, .dock-shade-leave-to { opacity: 0; }
.dock-shade-leave-active { pointer-events: none; }
@media (prefers-reduced-motion: reduce) {
  .dock-shade-enter-active, .dock-shade-leave-active { transition: none; }
}
</style>
