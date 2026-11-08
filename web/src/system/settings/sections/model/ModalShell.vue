<script setup lang="ts">
/** 设置页弹层外壳：遮罩 + 卡片 + 标题/页脚插槽；Esc 关闭。 */
import { onMounted, onUnmounted } from 'vue'
import { X } from 'lucide-vue-next'

withDefaults(defineProps<{ title: string; subtitle?: string; wide?: boolean }>(), {
  subtitle: '',
  wide: false,
})

const emit = defineEmits<{ close: [] }>()

function onKey(event: KeyboardEvent) {
  if (event.key === 'Escape') emit('close')
}
onMounted(() => window.addEventListener('keydown', onKey))
onUnmounted(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <Teleport to="body">
    <div class="fixed inset-0 z-[100] flex items-end justify-center p-0 sm:items-center sm:p-6">
      <div class="absolute inset-0 bg-black/40 backdrop-blur-[2px]" @click="emit('close')"></div>
      <div
        class="relative flex max-h-[92vh] w-full flex-col overflow-hidden rounded-t-2xl border border-line bg-bg-1 shadow-2xl sm:rounded-2xl"
        :class="wide ? 'sm:max-w-2xl' : 'sm:max-w-lg'"
      >
        <header class="flex items-start justify-between gap-3 px-5 pt-4">
          <div class="min-w-0">
            <h2 class="text-[15px] font-semibold">{{ title }}</h2>
            <p v-if="subtitle" class="mt-0.5 text-[11px] text-ink-2">{{ subtitle }}</p>
          </div>
          <button
            type="button"
            class="flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center rounded-xl bg-bg-2 text-ink-2 transition-colors duration-micro hover:text-ink-0"
            aria-label="关闭"
            @click="emit('close')"
          >
            <X :size="15" />
          </button>
        </header>
        <div class="min-h-0 flex-1 overflow-y-auto px-5 py-4">
          <slot />
        </div>
        <footer
          v-if="$slots.footer"
          class="flex items-center justify-end gap-2 border-t border-line bg-bg-0/40 px-5 py-3"
        >
          <slot name="footer" />
        </footer>
      </div>
    </div>
  </Teleport>
</template>
