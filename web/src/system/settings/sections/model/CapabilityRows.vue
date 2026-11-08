<script setup lang="ts">
/**
 * 应用能力台：按模态分组，把能力绑定到「提供方 · 模型」。
 * 点击 chip 打开选择器；已绑定的 chip 显示提供方色点与模型 ID。
 */
import { computed } from 'vue'
import { AudioLines, Box, ChevronDown, ImageIcon, MessageSquare, Plus } from 'lucide-vue-next'
import type { Binding, CapabilityMeta, Provider } from '../../../../services/api'
import { MODALITY_CLASS, MODALITY_LABEL, MODALITY_ORDER, providerColor } from './modelMeta'

const props = defineProps<{
  capabilities: CapabilityMeta[]
  bindings: Record<string, Binding>
  providers: Provider[]
}>()

const emit = defineEmits<{ pick: [capability: string] }>()

const ICONS = {
  text: MessageSquare,
  speech: AudioLines,
  image: ImageIcon,
  '3d': Box,
}

const groups = computed(() =>
  MODALITY_ORDER.map((modality) => ({
    modality,
    label: MODALITY_LABEL[modality],
    icon: ICONS[modality],
    items: props.capabilities.filter((cap) => cap.modality === modality),
  })).filter((group) => group.items.length > 0),
)

function providerOf(binding: Binding): Provider | undefined {
  return props.providers.find((provider) => provider.id === binding.provider_id)
}
</script>

<template>
  <section class="glass-panel rounded-card p-4 shadow-card">
    <div class="flex items-start justify-between gap-3 pb-2">
      <div>
        <h3 class="text-sm font-medium">应用能力</h3>
        <p class="mt-0.5 text-[11px] text-ink-2">应用按能力取用模型；绑定一次，全局生效</p>
      </div>
      <span class="shrink-0 text-[10px] text-ink-2">
        {{ groups.length }} 个模态 · {{ capabilities.length }} 项能力
      </span>
    </div>

    <div class="divide-y divide-line border-t border-line">
      <div
        v-for="group in groups"
        :key="group.modality"
        class="grid grid-cols-[64px_minmax(0,1fr)] items-center gap-2 py-2.5 sm:grid-cols-[72px_minmax(0,1fr)]"
      >
        <div class="flex items-center gap-2 text-[12.5px] font-medium">
          <span
            class="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg"
            :class="MODALITY_CLASS[group.modality].tile"
          >
            <component :is="group.icon" :size="13" />
          </span>
          {{ group.label }}
        </div>

        <div class="flex flex-wrap gap-1.5">
          <button
            v-for="cap in group.items"
            :key="cap.key"
            type="button"
            class="group inline-flex h-[30px] cursor-pointer items-center gap-1.5 rounded-[9px] border px-2 text-[12px] transition-all duration-micro disabled:cursor-not-allowed disabled:opacity-50"
            :class="bindings[cap.key]
              ? 'border-line bg-glass text-ink-1 hover:border-brand/40'
              : 'border-dashed border-line bg-transparent text-ink-1 hover:border-brand/40 hover:text-brand'"
            :title="bindings[cap.key]
              ? `${bindings[cap.key].provider_name} · ${bindings[cap.key].model_id}`
              : cap.hint"
            @click="emit('pick', cap.key)"
          >
            <span class="text-[10.5px]">{{ cap.title }}</span>
            <template v-if="bindings[cap.key]">
              <span
                class="h-1.5 w-1.5 shrink-0 rounded-full"
                :style="{ background: providerColor(providerOf(bindings[cap.key]) ?? { id: bindings[cap.key].provider_id }) }"
              ></span>
              <span class="max-w-[96px] truncate font-medium text-ink-0">
                {{ bindings[cap.key].provider_name }}
              </span>
              <code class="max-w-[150px] truncate rounded bg-bg-2 px-1 py-0.5 font-mono text-[10.5px] text-ink-1">
                {{ bindings[cap.key].model_id }}
              </code>
              <ChevronDown :size="12" class="shrink-0 text-ink-2" />
            </template>
            <template v-else>
              <span class="inline-flex items-center gap-0.5">
                <Plus :size="11" /> 选择模型
              </span>
            </template>
          </button>
        </div>
      </div>
    </div>
  </section>
</template>
