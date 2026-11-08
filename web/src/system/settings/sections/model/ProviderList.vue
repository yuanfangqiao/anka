<script setup lang="ts">
/** 提供方列表：按模态筛选，点击进入详情。 */
import { computed, ref } from 'vue'
import { ChevronRight, Plus } from 'lucide-vue-next'
import type { Provider } from '../../../../services/api'
import {
  MODALITY_LABEL, MODALITY_ORDER, fmtTime, healthDetail, healthMeta,
  modelCounts, modalityLabel, providerColor, providerInitial,
} from './modelMeta'

const props = defineProps<{ providers: Provider[]; loading?: boolean }>()
const emit = defineEmits<{ open: [id: string]; add: [] }>()

const filter = ref<'all' | string>('all')

const filters = computed(() => [
  { key: 'all', label: '全部', count: props.providers.length },
  ...MODALITY_ORDER.map((modality) => ({
    key: modality,
    label: MODALITY_LABEL[modality],
    count: props.providers.filter((provider) =>
      provider.models.some((m) => m.enabled && m.modalities.includes(modality))).length,
  })),
])

const visible = computed(() =>
  filter.value === 'all'
    ? props.providers
    : props.providers.filter((provider) =>
        provider.models.some((m) => m.enabled && m.modalities.includes(filter.value))),
)
</script>

<template>
  <div>
    <div class="mb-2.5 flex flex-wrap items-center gap-2 px-1">
      <h3 class="flex items-center gap-1.5 text-sm font-medium">
        提供方
        <span class="rounded-full bg-bg-2 px-1.5 text-[10.5px] font-medium text-ink-2">{{ providers.length }}</span>
      </h3>

      <div class="flex gap-0.5 rounded-[10px] bg-bg-2/70 p-0.5">
        <button
          v-for="item in filters"
          :key="item.key"
          type="button"
          class="h-[25px] cursor-pointer rounded-lg px-2 text-[11px] transition-all duration-micro"
          :class="filter === item.key
            ? 'bg-bg-1 font-medium text-ink-0 shadow-sm'
            : 'text-ink-2 hover:text-ink-0'"
          @click="filter = item.key"
        >
          {{ item.label }}<span v-if="item.count" class="ml-1 text-[10px] opacity-70">{{ item.count }}</span>
        </button>
      </div>

      <button
        type="button"
        class="ml-auto inline-flex h-8 cursor-pointer items-center gap-1 rounded-xl border border-line bg-glass px-3 text-[12.5px] text-ink-1 transition-all duration-micro hover:border-brand/40 hover:text-ink-0"
        @click="emit('add')"
      >
        <Plus :size="14" /> 添加提供方
      </button>
    </div>

    <div v-if="loading" class="space-y-2">
      <div v-for="i in 2" :key="i" class="h-[76px] animate-pulse rounded-2xl border border-line bg-glass"></div>
    </div>

    <div v-else-if="!providers.length" class="rounded-2xl border border-dashed border-line bg-glass/60 p-6 text-center">
      <p class="text-sm font-medium">还没有接入提供方</p>
      <p class="mt-1 text-[11px] text-ink-2">DeepSeek / 混元 / MiniMax / 自建兼容端点，选一个填 Key 即可</p>
      <button
        type="button"
        class="mt-3 inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-xl bg-gradient-to-r from-brand to-brand-cyan px-4 text-[13px] font-medium text-white shadow-glow"
        @click="emit('add')"
      >
        <Plus :size="15" /> 添加提供方
      </button>
    </div>

    <div v-else-if="!visible.length" class="rounded-2xl border border-dashed border-line px-4 py-6 text-center text-[12px] text-ink-2">
      没有提供 {{ modalityLabel(filter) }} 模型的提供方
    </div>

    <div v-else class="space-y-2">
      <button
        v-for="provider in visible"
        :key="provider.id"
        type="button"
        class="flex w-full cursor-pointer items-center gap-3 rounded-2xl border border-line bg-glass px-3.5 py-3 text-left transition-all duration-micro hover:-translate-y-px hover:border-brand/35 hover:shadow-card"
        @click="emit('open', provider.id)"
      >
        <span
          class="flex h-10 w-10 shrink-0 items-center justify-center rounded-[13px] text-[15px] font-bold text-white"
          :style="{ background: `linear-gradient(135deg, ${providerColor(provider)}, ${providerColor(provider)}bb)` }"
        >
          {{ providerInitial(provider.name) }}
        </span>

        <span class="min-w-0 flex-1">
          <span class="flex flex-wrap items-center gap-1.5">
            <span class="truncate text-[13.5px] font-semibold">{{ provider.name }}</span>
            <span class="inline-flex items-center gap-1 rounded-full px-1.5 py-0.5 text-[10px] font-medium" :class="healthMeta(provider).cls">
              <span class="h-1.5 w-1.5 rounded-full" :class="healthMeta(provider).dot"></span>
              {{ healthMeta(provider).label }}
            </span>
          </span>
          <span class="mt-0.5 block truncate font-mono text-[10.5px] text-ink-2">{{ provider.base_url }}</span>
          <span class="mt-1.5 flex flex-wrap items-center gap-1">
            <span
              v-for="item in modelCounts(provider)"
              :key="item.modality"
              class="rounded-md bg-bg-2 px-1.5 py-0.5 text-[10px] text-ink-1"
            >
              {{ MODALITY_LABEL[item.modality] }} · {{ item.count }}
            </span>
            <span v-if="!provider.models.length" class="rounded-md border border-line px-1.5 py-0.5 text-[10px] text-ink-2">
              暂无模型
            </span>
          </span>
        </span>

        <span class="flex shrink-0 items-center gap-1 text-[10.5px] text-ink-2">
          <span class="hidden sm:inline">{{ healthDetail(provider.health) }}<template v-if="provider.health.checked_at"> · {{ fmtTime(provider.health.checked_at) }}</template></span>
          <ChevronRight :size="15" />
        </span>
      </button>
    </div>
  </div>
</template>
