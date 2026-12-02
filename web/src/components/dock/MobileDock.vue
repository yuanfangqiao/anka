<script setup lang="ts">
import { nextTick, ref } from 'vue'
import { ChevronDown, ChevronUp } from 'lucide-vue-next'
import { useDockContext } from './dockContext'
import DockIndicator from './DockIndicator.vue'

const {
  mobileShortcuts, mobileDrawerApps, expanded, minimized, isActive, resolveIcon,
  appTileStyle, open, openFromGrid, minimize, gestureStart, gestureMove, headerGestureMove, menu,
} = useDockContext()

const expandButton = ref<HTMLButtonElement>()
const drawerHandle = ref<HTMLButtonElement>()

async function setExpanded(value: boolean, event: MouseEvent) {
  expanded.value = value
  if (event.detail !== 0) return
  await nextTick()
  const target = value ? drawerHandle.value : expandButton.value
  target?.focus({ preventScroll: true })
}
</script>

<template>
  <Transition name="dock-min">
    <nav
      v-show="!minimized"
      class="mobile-bar absolute inset-x-0 bottom-0"
      aria-label="应用 Dock"
      :inert="minimized"
      @touchstart.passive="gestureStart"
      @touchmove.passive="gestureMove"
    >
      <div class="mobile-pill" aria-hidden="true"></div>
      <div class="mobile-shortcuts">
        <button
          v-for="app in mobileShortcuts"
          :key="app.id"
          type="button"
          class="mobile-shortcut relative flex items-center justify-center"
          :aria-current="isActive(app.route) ? 'page' : undefined"
          :aria-label="app.title"
          :data-web-use-app="app.id"
          @click="open(app)"
          @contextmenu.prevent.stop="menu.show(app.id, $event)"
          @pointerdown="menu.startPress(app.id, $event)"
          @pointerup="menu.endPress"
          @pointercancel="menu.endPress"
          @pointermove="menu.movePress"
          @keydown.shift.f10.prevent="menu.show(app.id, $event)"
        >
          <span
            class="dock-tile flex size-[34px] shrink-0 items-center justify-center rounded-[10px] text-white transition-transform duration-micro active:scale-90"
            :style="appTileStyle(app)"
          >
            <component :is="resolveIcon(app.icon)" :size="19" :stroke-width="1.8" />
          </span>
          <DockIndicator :app-id="app.id" :active="isActive(app.route)" class="absolute left-1/2 top-[calc(50%+20px)] -translate-x-1/2" />
        </button>
      </div>
      <button
        v-show="!expanded"
        ref="expandButton"
        type="button"
        class="mobile-dock-control expand-dock"
        title="全部应用"
        aria-label="展开全部应用"
        aria-controls="mobile-app-drawer"
        :aria-expanded="expanded"
        @click="setExpanded(true, $event)"
      >
        <ChevronUp :size="15" :stroke-width="1.8" aria-hidden="true" />
      </button>
      <button
        type="button"
        class="mobile-dock-control minimize-dock"
        title="收起 Dock"
        aria-label="收起 Dock"
        @click="minimize"
      >
        <ChevronDown :size="15" :stroke-width="1.8" aria-hidden="true" />
      </button>
    </nav>
  </Transition>

  <Transition name="dock-drawer">
    <section
      v-if="expanded"
      id="mobile-app-drawer"
      class="mobile-drawer glass-panel absolute inset-x-0 rounded-[26px] shadow-card"
      aria-labelledby="mobile-app-drawer-title"
    >
      <header
        class="mobile-drawer-header"
        @touchstart.passive="gestureStart"
        @touchmove.passive="headerGestureMove"
      >
        <button
          ref="drawerHandle"
          type="button"
          class="mobile-drawer-handle"
          aria-label="折叠应用"
          @click="setExpanded(false, $event)"
        >
          <span aria-hidden="true"></span>
        </button>
        <h2 id="mobile-app-drawer-title" class="text-lg font-semibold text-ink-0">全部应用</h2>
      </header>
      <div v-if="mobileDrawerApps.length" class="mobile-drawer-scroll">
        <div class="mobile-drawer-grid">
          <button
            v-for="app in mobileDrawerApps"
            :key="app.id"
            type="button"
            class="group flex min-w-0 flex-col items-center gap-1.5"
            :aria-current="isActive(app.route) ? 'page' : undefined"
            :aria-label="app.title"
            :data-web-use-app="app.id"
            @click="openFromGrid(app)"
            @contextmenu.prevent.stop="menu.show(app.id, $event)"
            @pointerdown="menu.startPress(app.id, $event)"
            @pointerup="menu.endPress"
            @pointercancel="menu.endPress"
            @pointermove="menu.movePress"
            @keydown.shift.f10.prevent="menu.show(app.id, $event)"
          >
            <span
              class="dock-tile mobile-drawer-tile relative flex aspect-square items-center justify-center rounded-[26%] text-white transition-transform duration-micro group-active:scale-90"
              :style="appTileStyle(app)"
            >
              <component :is="resolveIcon(app.icon)" :size="22" :stroke-width="1.8" />
              <DockIndicator :app-id="app.id" :active="isActive(app.route)" class="absolute -bottom-[5px] left-1/2 -translate-x-1/2" />
            </span>
            <span class="w-full truncate text-center text-[11px] text-ink-1" :title="app.title">{{ app.title }}</span>
          </button>
        </div>
      </div>
      <p v-else class="px-4 pb-1 text-sm text-ink-2">暂无其他应用</p>
    </section>
  </Transition>
</template>

<style scoped src="./dock.css"></style>
<style scoped>
.mobile-bar {
  --control-height: 24px;
  --control-inset: calc((var(--agent-size) - 34px) / 2 - 4px);
  height: var(--agent-size);
  transform-origin: center bottom;
  touch-action: none;
}
.mobile-pill {
  position: absolute;
  inset: 0 calc(20% + 4px) 0 0;
  border: 1px solid var(--mobile-dock-edge, var(--line));
  border-radius: 25px;
  background: var(--mobile-dock-surface, var(--glass));
  box-shadow: 0 8px 23px #253d3020, 0 2px 4px #253d300a;
  pointer-events: none;
}
.mobile-shortcuts {
  position: relative;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  width: 80%;
  height: 100%;
}
.mobile-dock-control {
  position: absolute;
  z-index: 1;
  left: 50%;
  translate: -50% 0;
  display: flex;
  justify-content: center;
  width: min(62px, 20%);
  height: var(--control-height);
  border-radius: 8px;
  color: var(--mobile-dock-control);
}
.mobile-dock-control > svg { width: 15px; height: 10px; pointer-events: none; }
.mobile-dock-control:hover, .mobile-dock-control:focus-visible { color: var(--text-0); }
.expand-dock {
  top: calc(var(--control-inset) - var(--control-height));
  align-items: flex-end;
}
.minimize-dock {
  bottom: calc(var(--control-inset) - var(--control-height));
  align-items: flex-start;
}
.mobile-drawer {
  bottom: calc(var(--agent-size) + 10px);
  padding: 0 0 14px;
  border: 0;
  outline: 1px solid var(--line);
  outline-offset: -1px;
  background: var(--bg-1);
  transform-origin: center bottom;
}
.mobile-drawer-header { padding: 0 16px 12px; touch-action: none; }
.mobile-drawer-handle {
  display: grid;
  place-items: center;
  width: 78px;
  height: 24px;
  margin: 0 auto 4px;
}
.mobile-drawer-handle > span {
  width: 32px;
  height: 4px;
  border-radius: 4px;
  background: var(--text-2);
  opacity: .55;
}
.mobile-drawer-scroll {
  max-height: max(74px, calc(var(--agent-viewport) - var(--agent-size) - env(safe-area-inset-top, 0px) - env(safe-area-inset-bottom, 0px) - 130px));
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: none;
}
.mobile-drawer-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  row-gap: 9px;
  padding: 4px 0 2px;
}
.mobile-drawer-tile { width: min(80%, clamp(34px, 10vw, 42px)); }
.dock-drawer-enter-active, .dock-drawer-leave-active {
  transition: opacity .22s ease, transform .4s cubic-bezier(.22, 1, .36, 1);
}
.dock-drawer-enter-from, .dock-drawer-leave-to {
  opacity: 0;
  transform: translateY(20px) scale(.96, .87);
}
.dock-drawer-leave-active { pointer-events: none; }
@media (prefers-reduced-motion: reduce) {
  .dock-drawer-enter-active, .dock-drawer-leave-active,
  .dock-min-enter-active, .dock-min-leave-active { transition: none; }
}
</style>
