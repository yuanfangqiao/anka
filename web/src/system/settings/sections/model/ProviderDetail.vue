<script setup lang="ts">
/**
 * 提供方详情：凭证、健康状态与模型清单。
 * 变更一律上抛（父组件统一调 API + 重载），这里只维护表单草稿。
 */
import { computed, reactive, ref, watch } from 'vue'
import {
  AlertTriangle, ArrowLeft, MoreHorizontal, Plus, Power, RefreshCw, Trash2, Zap,
} from 'lucide-vue-next'
import type { Binding, CapabilityMeta, Provider, ProviderModel } from '../../../../services/api'
import ModalShell from './ModalShell.vue'
import {
  MODALITY_LABEL, MODALITY_ORDER, capLabel, fmtTime, healthDetail, healthMeta,
  modalityChip, modalityLabel, primaryCapability, providerColor, providerInitial,
} from './modelMeta'

const props = defineProps<{
  provider: Provider
  bindings: Record<string, Binding>
  capabilities: CapabilityMeta[]
  busy?: boolean
}>()

const emit = defineEmits<{
  back: []
  save: [payload: { name: string; base_url: string; api_key?: string }]
  test: []
  sync: []
  'toggle-model': [payload: { modelId: string; enabled: boolean }]
  'add-model': [payload: { id: string; label: string; modalities: string[] }]
  'remove-model': [modelId: string]
  'set-default': [payload: { capability: string; modelId: string }]
  'toggle-enabled': []
  delete: []
}>()

const form = reactive({ name: '', base_url: '', api_key: '' })
const menuOpen = ref(false)
const addOpen = ref(false)
const removing = ref<ProviderModel | null>(null)
const confirmDelete = ref(false)
const addForm = reactive({ id: '', label: '', modalities: ['text'] as string[] })

watch(
  () => props.provider,
  (provider) => {
    form.name = provider.name
    form.base_url = provider.base_url
    form.api_key = ''
  },
  { immediate: true },
)

const dirty = computed(() =>
  form.name.trim() !== props.provider.name
  || form.base_url.trim() !== props.provider.base_url
  || Boolean(form.api_key.trim()),
)

const status = computed(() => healthMeta(props.provider))
const boundTitles = computed(() => {
  const map = new Map<string, string>()
  for (const cap of props.capabilities) {
    const binding = props.bindings[cap.key]
    if (!binding || binding.provider_id !== props.provider.id) continue
    map.set(binding.model_id, cap.title)
  }
  return map
})

function suggested(model: ProviderModel): CapabilityMeta | undefined {
  return props.capabilities.find((cap) => cap.key === primaryCapability(model))
}

function toggleModality(modality: string) {
  const index = addForm.modalities.indexOf(modality)
  if (index >= 0) addForm.modalities.splice(index, 1)
  else addForm.modalities.push(modality)
}

function openAdd() {
  addForm.id = ''
  addForm.label = ''
  addForm.modalities = ['text']
  addOpen.value = true
}

function submitAdd() {
  if (!addForm.id.trim()) return
  emit('add-model', {
    id: addForm.id.trim(),
    label: addForm.label.trim(),
    modalities: addForm.modalities.length ? [...addForm.modalities] : ['text'],
  })
  addOpen.value = false
}

function save() {
  if (!dirty.value) return
  emit('save', {
    name: form.name.trim(),
    base_url: form.base_url.trim(),
    api_key: form.api_key.trim() || undefined,
  })
  form.api_key = ''
}

function confirmRemove() {
  if (!removing.value) return
  emit('remove-model', removing.value.id)
  removing.value = null
}
</script>

<template>
  <div>
    <button
      type="button"
      class="mb-1 inline-flex h-7 cursor-pointer items-center gap-0.5 rounded-lg pl-0.5 pr-2 text-[11.5px] text-ink-2 transition-colors duration-micro hover:text-ink-0"
      @click="emit('back')"
    >
      <ArrowLeft :size="13" /> 所有提供方
    </button>

    <div class="mb-3 flex items-center gap-3">
      <span
        class="flex h-[46px] w-[46px] shrink-0 items-center justify-center rounded-[15px] text-[17px] font-bold text-white"
        :style="{ background: `linear-gradient(135deg, ${providerColor(provider)}, ${providerColor(provider)}bb)` }"
      >
        {{ providerInitial(provider.name) }}
      </span>
      <div class="min-w-0 flex-1">
        <div class="flex flex-wrap items-center gap-1.5">
          <h2 class="truncate text-[19px] font-bold tracking-tight">{{ provider.name }}</h2>
          <span class="inline-flex items-center gap-1 rounded-full px-1.5 py-0.5 text-[10px] font-medium" :class="status.cls">
            <span class="h-1.5 w-1.5 rounded-full" :class="status.dot"></span>{{ status.label }}
          </span>
        </div>
        <p class="mt-0.5 truncate font-mono text-[10.5px] text-ink-2">
          {{ provider.base_url }} · {{ provider.models.length }} 个模型
        </p>
      </div>

      <div class="flex shrink-0 items-center gap-1.5">
        <button
          type="button"
          class="inline-flex h-8 cursor-pointer items-center gap-1 rounded-xl border border-line bg-glass px-3 text-[12px] text-ink-1 transition-all duration-micro hover:border-brand/40 hover:text-ink-0 disabled:opacity-50"
          :disabled="busy"
          @click="emit('test')"
        >
          <Zap :size="13" class="text-brand-cyan" /> 测试连接
        </button>
        <div class="relative">
          <button
            type="button"
            class="flex h-8 w-8 cursor-pointer items-center justify-center rounded-xl border border-line bg-glass text-ink-2 hover:text-ink-0"
            aria-label="更多操作"
            @click="menuOpen = !menuOpen"
          >
            <MoreHorizontal :size="15" />
          </button>
          <div v-if="menuOpen" class="fixed inset-0 z-10" @click="menuOpen = false"></div>
          <div
            v-if="menuOpen"
            class="absolute right-0 top-9 z-20 w-36 overflow-hidden rounded-xl border border-line bg-bg-1 py-1 shadow-card"
          >
            <button
              type="button"
              class="flex w-full cursor-pointer items-center gap-2 px-3 py-2 text-left text-[12px] text-ink-1 hover:bg-bg-2"
              @click="menuOpen = false; emit('toggle-enabled')"
            >
              <Power :size="13" /> {{ provider.enabled ? '停用提供方' : '启用提供方' }}
            </button>
            <button
              type="button"
              class="flex w-full cursor-pointer items-center gap-2 px-3 py-2 text-left text-[12px] text-err hover:bg-err/10"
              @click="menuOpen = false; confirmDelete = true"
            >
              <Trash2 :size="13" /> 删除提供方
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- 接入 -->
    <section class="glass-panel rounded-card p-4 shadow-card">
      <div class="flex items-start justify-between gap-3">
        <div>
          <h3 class="text-sm font-medium">接入</h3>
          <p class="mt-0.5 text-[11px] text-ink-2">
            {{ provider.managed_by_env ? '由环境变量托管，此处只读' : '凭证在这里维护；同一提供方的模型共用端点与密钥' }}
          </p>
        </div>
        <span class="rounded-md bg-bg-2 px-1.5 py-0.5 text-[10px] text-ink-1">OpenAI 兼容</span>
      </div>

      <div class="mt-3 space-y-2.5 border-t border-line pt-3">
        <div>
          <label class="mb-1 flex items-center justify-between gap-2 text-[10.5px] font-medium text-ink-2">
            <span>Base URL</span>
            <span class="font-normal">请求发往 Base URL + /chat/completions</span>
          </label>
          <input
            v-model="form.base_url"
            type="url"
            spellcheck="false"
            autocomplete="off"
            :disabled="provider.managed_by_env"
            class="h-9 w-full rounded-xl border border-line bg-bg-0 px-3 font-mono text-[12px] text-ink-0 outline-none transition-colors focus:border-brand/50 disabled:opacity-60"
          />
        </div>

        <div>
          <label class="mb-1 flex items-center justify-between gap-2 text-[10.5px] font-medium text-ink-2">
            <span>API Key</span>
            <span class="font-normal">
              {{ provider.has_key ? `已配置 ${provider.api_key_masked ?? ''} · 只写不回读` : '未配置' }}
            </span>
          </label>
          <input
            v-model="form.api_key"
            type="password"
            spellcheck="false"
            autocomplete="new-password"
            :disabled="provider.managed_by_env"
            :placeholder="provider.has_key ? '留空则保持不变' : 'sk-…'"
            class="h-9 w-full rounded-xl border border-line bg-bg-0 px-3 text-[12px] text-ink-0 outline-none transition-colors focus:border-brand/50 disabled:opacity-60"
          />
        </div>
      </div>

      <div class="mt-3 flex flex-wrap items-center gap-2 border-t border-dashed border-line pt-2.5">
        <span class="inline-flex items-center gap-1 rounded-full px-1.5 py-0.5 text-[10px] font-medium" :class="status.cls">
          <span class="h-1.5 w-1.5 rounded-full" :class="status.dot"></span>{{ status.label }}
        </span>
        <span class="min-w-0 flex-1 truncate text-[10.5px] text-ink-2">
          <template v-if="provider.health.checked_at">
            {{ fmtTime(provider.health.checked_at) }} · {{ healthDetail(provider.health) }}
          </template>
          <template v-else>尚未验证</template>
          <template v-if="provider.health.message"> · {{ provider.health.message }}</template>
        </span>
        <button
          type="button"
          class="cursor-pointer text-[10.5px] text-ink-2 hover:text-brand disabled:opacity-40"
          :disabled="busy"
          @click="emit('test')"
        >重新检测</button>
        <button
          type="button"
          class="h-8 cursor-pointer rounded-xl bg-gradient-to-r from-brand to-brand-cyan px-3 text-[12px] font-medium text-white shadow-glow transition-all duration-micro active:scale-95 disabled:cursor-not-allowed disabled:opacity-40"
          :disabled="!dirty || busy"
          @click="save"
        >保存修改</button>
      </div>
    </section>

    <!-- 模型 -->
    <section class="glass-panel mt-2 rounded-card p-4 shadow-card">
      <div class="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 class="flex items-center gap-1.5 text-sm font-medium">
            模型
            <span class="rounded-full bg-bg-2 px-1.5 text-[10.5px] font-medium text-ink-2">{{ provider.models.length }}</span>
          </h3>
          <p class="mt-0.5 text-[11px] text-ink-2">模型 ID 即版本；清单来自 GET /models，也可手动补全</p>
        </div>
        <div class="flex items-center gap-1.5">
          <button
            type="button"
            class="inline-flex h-8 cursor-pointer items-center gap-1 rounded-xl border border-line bg-glass px-2.5 text-[12px] text-ink-1 transition-all duration-micro hover:border-brand/40 hover:text-ink-0 disabled:opacity-50"
            :disabled="busy"
            @click="emit('sync')"
          >
            <RefreshCw :size="13" :class="busy ? 'animate-spin' : ''" /> 获取模型
          </button>
          <button
            type="button"
            class="inline-flex h-8 cursor-pointer items-center gap-1 rounded-xl border border-brand/30 bg-brand/10 px-2.5 text-[12px] font-medium text-brand transition-all duration-micro hover:bg-brand/15"
            @click="openAdd"
          >
            <Plus :size="13" /> 手动添加
          </button>
        </div>
      </div>

      <div v-if="!provider.models.length" class="mt-3 rounded-xl border border-dashed border-line px-3 py-5 text-center">
        <p class="text-[12px] text-ink-1">还没有模型</p>
        <p class="mt-0.5 text-[10.5px] text-ink-2">点「获取模型」拉取 /models，或手动填写模型 ID</p>
      </div>

      <div v-else class="mt-3 overflow-hidden rounded-xl border border-line">
        <div class="hidden items-center gap-x-2 border-b border-line bg-bg-2/40 px-3 py-1.5 text-[10px] text-ink-2 sm:flex">
          <span class="min-w-0 flex-1">模型 ID</span>
          <span class="w-[60px] shrink-0">模态</span>
          <span class="w-[128px] shrink-0">默认</span>
          <span class="w-[40px] shrink-0 text-center">启用</span>
          <span class="w-[22px] shrink-0"></span>
        </div>

        <div
          v-for="model in provider.models"
          :key="model.id"
          class="flex flex-wrap items-center gap-x-2 gap-y-1.5 border-b border-line px-3 py-2.5 last:border-b-0"
        >
          <div class="min-w-[170px] flex-1">
            <div class="flex items-center gap-1.5">
              <code class="truncate font-mono text-[12px] font-medium text-ink-0">{{ model.id }}</code>
              <span v-if="model.source === 'manual'" class="shrink-0 rounded border border-line px-1 text-[9.5px] text-ink-2">手工</span>
            </div>
            <p class="mt-0.5 flex flex-wrap items-center gap-1 text-[10px] text-ink-2">
              <span v-for="cap in model.caps.slice(0, 3)" :key="cap" class="rounded bg-bg-2 px-1 py-px text-[9.5px]">{{ capLabel(cap) }}</span>
              <span v-if="model.label && model.label !== model.id" class="truncate">{{ model.label }}</span>
              <span v-if="model.context"> · {{ Math.round(model.context / 1000) }}K</span>
            </p>
          </div>

          <div class="flex w-[60px] shrink-0 flex-wrap gap-1">
            <span
              v-for="modality in model.modalities"
              :key="modality"
              class="rounded px-1 py-0.5 text-[9.5px]"
              :class="modalityChip(modality)"
            >{{ modalityLabel(modality) }}</span>
          </div>

          <div class="flex w-[128px] shrink-0 items-center">
            <span v-if="boundTitles.get(model.id)" class="truncate rounded-full bg-brand/10 px-1.5 py-0.5 text-[10px] font-medium text-brand">
              {{ boundTitles.get(model.id) }}默认
            </span>
            <button
              v-else-if="model.enabled && suggested(model)"
              type="button"
              class="cursor-pointer text-[10.5px] text-ink-2 hover:text-brand hover:underline"
              @click="emit('set-default', { capability: suggested(model)!.key, modelId: model.id })"
            >设为{{ suggested(model)!.title }}默认</button>
            <span v-else class="text-[10.5px] text-ink-2">—</span>
          </div>

          <div class="flex w-[40px] shrink-0 justify-center">
            <button
              type="button"
              role="switch"
              :aria-checked="model.enabled"
              class="relative h-5 w-9 shrink-0 cursor-pointer rounded-full transition-colors duration-micro"
              :class="model.enabled ? 'bg-gradient-to-r from-brand to-brand-cyan' : 'border border-line bg-bg-2'"
              @click="emit('toggle-model', { modelId: model.id, enabled: !model.enabled })"
            >
              <span
                class="absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-all duration-micro"
                :class="model.enabled ? 'left-[18px]' : 'left-0.5'"
              ></span>
            </button>
          </div>

          <button
            type="button"
            class="flex h-[22px] w-[22px] shrink-0 cursor-pointer items-center justify-center rounded-md text-ink-2 hover:text-err"
            aria-label="移除模型"
            @click="removing = model"
          ><Trash2 :size="13" /></button>
        </div>
      </div>

      <p class="mt-2 flex items-start gap-1 text-[10px] text-ink-2">
        <AlertTriangle :size="11" class="mt-0.5 shrink-0" />
        停用模型不会删除配置，只是不再出现在能力选择器里；切换默认只影响新会话。
      </p>
    </section>

    <!-- 手动添加模型 -->
    <ModalShell v-if="addOpen" title="手动添加模型" subtitle="用于 /models 未列出或自建网关的模型 ID" @close="addOpen = false">
      <div class="space-y-3">
        <div>
          <label class="mb-1 block text-[10.5px] font-medium text-ink-2">模型 ID</label>
          <input
            v-model="addForm.id"
            spellcheck="false"
            placeholder="deepseek-reasoner"
            class="h-9 w-full rounded-xl border border-line bg-bg-0 px-3 font-mono text-[12px] outline-none focus:border-brand/50"
            @keyup.enter="submitAdd"
          />
        </div>
        <div>
          <label class="mb-1 block text-[10.5px] font-medium text-ink-2">显示名（可选）</label>
          <input
            v-model="addForm.label"
            class="h-9 w-full rounded-xl border border-line bg-bg-0 px-3 text-[12px] outline-none focus:border-brand/50"
          />
        </div>
        <div>
          <label class="mb-1 block text-[10.5px] font-medium text-ink-2">模态</label>
          <div class="flex flex-wrap gap-1.5">
            <button
              v-for="modality in MODALITY_ORDER"
              :key="modality"
              type="button"
              class="h-7 cursor-pointer rounded-lg border px-2.5 text-[11.5px] transition-colors"
              :class="addForm.modalities.includes(modality)
                ? 'border-brand/40 bg-brand/10 text-brand'
                : 'border-line text-ink-2 hover:text-ink-0'"
              @click="toggleModality(modality)"
            >{{ MODALITY_LABEL[modality] }}</button>
          </div>
        </div>
      </div>
      <template #footer>
        <button type="button" class="h-8 cursor-pointer rounded-xl border border-line px-3 text-[12px] text-ink-1" @click="addOpen = false">取消</button>
        <button
          type="button"
          class="h-8 cursor-pointer rounded-xl bg-gradient-to-r from-brand to-brand-cyan px-3 text-[12px] font-medium text-white disabled:opacity-40"
          :disabled="!addForm.id.trim()"
          @click="submitAdd"
        >添加</button>
      </template>
    </ModalShell>

    <!-- 移除模型确认 -->
    <ModalShell
      v-if="removing"
      title="移除模型"
      :subtitle="removing.id"
      @close="removing = null"
    >
      <p class="text-[12px] leading-relaxed text-ink-1">
        从「{{ provider.name }}」的清单里移除该模型。
        <template v-if="boundTitles.get(removing.id)">
          它当前是「{{ boundTitles.get(removing.id) }}」的默认模型，移除后该能力会变为未绑定。
        </template>
        之后可以重新「获取模型」找回。
      </p>
      <template #footer>
        <button type="button" class="h-8 cursor-pointer rounded-xl border border-line px-3 text-[12px] text-ink-1" @click="removing = null">取消</button>
        <button type="button" class="h-8 cursor-pointer rounded-xl bg-err/15 px-3 text-[12px] font-medium text-err" @click="confirmRemove">移除</button>
      </template>
    </ModalShell>

    <!-- 删除提供方确认 -->
    <ModalShell v-if="confirmDelete" title="删除提供方" subtitle="该操作不可撤销" @close="confirmDelete = false">
      <p class="text-[12px] leading-relaxed text-ink-1">
        将删除「{{ provider.name }}」及其 {{ provider.models.length }} 个模型配置。
        引用它的能力绑定会一并解除，可稍后重新指派。
      </p>
      <template #footer>
        <button type="button" class="h-8 cursor-pointer rounded-xl border border-line px-3 text-[12px] text-ink-1" @click="confirmDelete = false">取消</button>
        <button
          type="button"
          class="h-8 cursor-pointer rounded-xl bg-err/15 px-3 text-[12px] font-medium text-err"
          @click="confirmDelete = false; emit('delete')"
        >确认删除</button>
      </template>
    </ModalShell>
  </div>
</template>
