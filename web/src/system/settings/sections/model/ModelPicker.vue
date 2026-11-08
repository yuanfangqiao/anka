<script setup lang="ts">
/** 能力 → 模型选择器：按提供方分组，只列该模态且启用的模型。 */
import { computed } from 'vue'
import { Check, Plus, Radio } from 'lucide-vue-next'
import type { Binding, CapabilityMeta, Provider } from '../../../../services/api'
import ModalShell from './ModalShell.vue'
import { MODALITY_LABEL, capLabel, healthMeta, providerColor } from './modelMeta'

const props = defineProps<{
  capability: CapabilityMeta
  providers: Provider[]
  bindings: Record<string, Binding>
}>()

const emit = defineEmits<{
  pick: [providerId: string, modelId: string]
  unbind: []
  close: []
  'add-provider': []
}>()

const binding = computed(() => props.bindings[props.capability.key])

const groups = computed(() =>
  props.providers
    .filter((provider) => provider.enabled)
    .map((provider) => ({
      provider,
      models: provider.models.filter(
        (model) => model.enabled && model.modalities.includes(props.capability.modality)),
    }))
    .filter((group) => group.models.length > 0),
)

const anyAvailable = computed(() => groups.value.length > 0)

function isBound(providerId: string, modelId: string): boolean {
  return binding.value?.provider_id === providerId && binding.value?.model_id === modelId
}
</script>

<template>
  <ModalShell
    :title="`选择${capability.title}模型`"
    :subtitle="`只需要 ${MODALITY_LABEL[capability.modality]} 模态的模型；选中即生效`"
    @close="emit('close')"
  >
    <div v-if="!anyAvailable" class="rounded-xl border border-dashed border-line px-4 py-7 text-center">
      <p class="text-[12.5px] text-ink-1">还没有可用的{{ MODALITY_LABEL[capability.modality] }}模型</p>
      <p class="mt-1 text-[10.5px] text-ink-2">先接入一个提供方，或在提供方详情里手动添加模型 ID</p>
      <button
        type="button"
        class="mt-3 inline-flex h-8 cursor-pointer items-center gap-1 rounded-xl bg-gradient-to-r from-brand to-brand-cyan px-3 text-[12px] font-medium text-white"
        @click="emit('add-provider')"
      >
        <Plus :size="13" /> 接入提供方
      </button>
    </div>

    <div v-else class="space-y-3">
      <div v-for="group in groups" :key="group.provider.id">
        <div class="mb-1 flex items-center gap-1.5 px-0.5 text-[10.5px] text-ink-2">
          <span class="h-2 w-2 rounded-full" :style="{ background: providerColor(group.provider) }"></span>
          <span class="font-medium text-ink-1">{{ group.provider.name }}</span>
          <span class="rounded-full px-1.5 py-0.5 text-[9.5px]" :class="healthMeta(group.provider).cls">
            {{ healthMeta(group.provider).label }}
          </span>
        </div>

        <button
          v-for="model in group.models"
          :key="model.id"
          type="button"
          class="mb-1 flex w-full cursor-pointer items-center gap-2 rounded-xl border px-2.5 py-2 text-left transition-colors"
          :class="isBound(group.provider.id, model.id)
            ? 'border-brand/45 bg-brand/5'
            : 'border-line hover:border-brand/30'"
          @click="emit('pick', group.provider.id, model.id)"
        >
          <Radio :size="13" class="shrink-0" :class="isBound(group.provider.id, model.id) ? 'text-brand' : 'text-ink-2'" />
          <span class="min-w-0 flex-1">
            <span class="block truncate font-mono text-[11.5px] text-ink-0">{{ model.id }}</span>
            <span class="block truncate text-[10px] text-ink-2">
              {{ model.label && model.label !== model.id ? model.label : '' }}
              <template v-if="model.context"> · {{ Math.round(model.context / 1000) }}K</template>
            </span>
          </span>
          <span v-for="cap in model.caps.slice(0, 2)" :key="cap" class="rounded bg-bg-2 px-1 py-0.5 text-[9.5px] text-ink-2">{{ capLabel(cap) }}</span>
          <Check v-if="isBound(group.provider.id, model.id)" :size="13" class="shrink-0 text-brand" />
        </button>
      </div>
    </div>

    <template #footer>
      <button
        v-if="binding"
        type="button"
        class="mr-auto cursor-pointer text-[11.5px] text-err hover:underline"
        @click="emit('unbind')"
      >解除绑定</button>
      <button type="button" class="h-8 cursor-pointer rounded-xl border border-line px-3 text-[12px] text-ink-1" @click="emit('close')">取消</button>
    </template>
  </ModalShell>
</template>
