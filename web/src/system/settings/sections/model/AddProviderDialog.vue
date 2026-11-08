<script setup lang="ts">
/**
 * 添加提供方：两步向导。
 * ① 选预设 + 填端点/Key，保存前先探测（GET /models + 一次最小对话）
 * ② 勾选要启用的模型 → 创建
 * 探测失败不阻断保存（允许先存后修，例如内网网关暂不通）。
 */
import { computed, reactive, ref } from 'vue'
import { Check, ChevronLeft, ChevronRight, LoaderCircle, Plus } from 'lucide-vue-next'
import { api, type Provider, type ProviderModel } from '../../../../services/api'
import { useToast } from '../../../../composables/useToast'
import ModalShell from './ModalShell.vue'
import { MODALITY_ORDER, capLabel, modalityChip, modalityLabel } from './modelMeta'

const emit = defineEmits<{ close: []; created: [provider: Provider] }>()
const toast = useToast()

interface Preset { id: string; name: string; base: string; initial: string; color: string }

const PRESETS: Preset[] = [
  { id: 'deepseek', name: 'DeepSeek', base: 'https://api.deepseek.com', initial: 'D', color: '#4d6bfe' },
  { id: 'minimax', name: 'MiniMax', base: 'https://api.minimax.chat/v1', initial: 'M', color: '#ff5a3c' },
  { id: 'hunyuan', name: '混元', base: 'https://api.hunyuan.cloud.tencent.com/v1', initial: 'HY', color: '#0052d9' },
  { id: 'openai', name: 'OpenAI', base: 'https://api.openai.com/v1', initial: 'AI', color: '#10a37f' },
  { id: 'ollama', name: '本地 Ollama', base: 'http://127.0.0.1:11434/v1', initial: 'OL', color: '#4b5563' },
  { id: 'custom', name: '自定义兼容端点', base: '', initial: '+', color: '#64748b' },
]

const step = ref<1 | 2>(1)
const presetId = ref('deepseek')
const form = reactive({ name: 'DeepSeek', base_url: 'https://api.deepseek.com', api_key: '' })
const probing = ref(false)
const probe = reactive({ ok: false, message: '', touched: false })
const models = ref<ProviderModel[]>([])
const selected = ref<Set<string>>(new Set())
const creating = ref(false)

const canProbe = computed(() => form.base_url.trim().length > 0 && form.name.trim().length > 0)
const allSelected = computed(() => models.value.length > 0 && selected.value.size === models.value.length)

function choose(preset: Preset) {
  presetId.value = preset.id
  form.name = preset.name
  form.base_url = preset.base
  form.api_key = ''
  probe.ok = false
  probe.message = ''
  probe.touched = false
  models.value = []
  selected.value = new Set()
}

async function runProbe() {
  if (!canProbe.value || probing.value) return
  probing.value = true
  probe.touched = true
  probe.ok = false
  probe.message = ''
  try {
    const result = await api.probeProvider({
      base_url: form.base_url.trim(),
      api_key: form.api_key.trim() || undefined,
    })
    probe.ok = result.ok
    probe.message = result.message
    models.value = result.models ?? []
    selected.value = new Set(models.value.map((model) => model.id))
    if (result.ok && models.value.length) step.value = 2
  } catch (error) {
    probe.ok = false
    probe.message = (error as Error).message
  } finally {
    probing.value = false
  }
}

function toggle(id: string) {
  const next = new Set(selected.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  selected.value = next
}

function toggleAll() {
  selected.value = allSelected.value ? new Set() : new Set(models.value.map((model) => model.id))
}

function groupByModality(): { modality: string; items: ProviderModel[] }[] {
  return MODALITY_ORDER
    .map((modality) => ({ modality, items: models.value.filter((m) => m.modalities.includes(modality)) }))
    .filter((group) => group.items.length > 0)
}

async function create() {
  if (creating.value || !canProbe.value) return
  creating.value = true
  try {
    const payloadModels = models.value
      .filter((model) => selected.value.has(model.id))
      .map((model) => ({
        id: model.id,
        label: model.label ?? model.id,
        modalities: model.modalities,
        enabled: true,
      }))
    const provider = await api.createProvider({
      name: form.name.trim(),
      base_url: form.base_url.trim(),
      api_key: form.api_key.trim() || undefined,
      preset: presetId.value === 'custom' ? '' : presetId.value,
      models: payloadModels,
    })
    toast.ok(`已添加 ${provider.name}`)
    emit('created', provider)
  } catch (error) {
    toast.err(`添加失败：${(error as Error).message}`)
  } finally {
    creating.value = false
  }
}
</script>

<template>
  <ModalShell
    :title="step === 1 ? '添加提供方' : '选择要启用的模型'"
    :subtitle="step === 1
      ? '一个提供方 = 一组端点与密钥，可同时提供多个模态的模型'
      : `${form.name} · 已选 ${selected.size} / ${models.length}`"
    wide
    @close="emit('close')"
  >
    <!-- 步骤条 -->
    <div class="mb-4 flex items-center gap-2 text-[10.5px] text-ink-2">
      <span class="flex items-center gap-1.5" :class="step === 1 ? 'font-medium text-ink-0' : ''">
        <b class="flex h-[17px] w-[17px] items-center justify-center rounded-full text-[9.5px]"
           :class="step === 1 ? 'bg-gradient-to-br from-brand to-brand-cyan text-white' : 'bg-ok/15 text-ok'">
          <Check v-if="step === 2" :size="10" /><template v-else>1</template>
        </b>接入账号
      </span>
      <span class="h-px flex-1 bg-line"></span>
      <span class="flex items-center gap-1.5" :class="step === 2 ? 'font-medium text-ink-0' : ''">
        <b class="flex h-[17px] w-[17px] items-center justify-center rounded-full text-[9.5px]"
           :class="step === 2 ? 'bg-gradient-to-br from-brand to-brand-cyan text-white' : 'bg-bg-2'">2</b>选择模型
      </span>
    </div>

    <template v-if="step === 1">
      <div class="mb-1 flex items-center justify-between gap-2">
        <p class="text-[10.5px] font-medium text-ink-2">常用服务方</p>
        <p class="text-[10px] text-ink-2">已内置官方端点，也可选「自定义」接自己的网关</p>
      </div>

      <div class="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
        <button
          v-for="preset in PRESETS"
          :key="preset.id"
          type="button"
          class="flex h-11 cursor-pointer items-center gap-2 rounded-xl border px-2.5 text-left text-[11.5px] transition-all duration-micro"
          :class="presetId === preset.id
            ? 'border-brand/50 bg-brand/5 font-medium text-ink-0 shadow-[0_0_0_3px_rgba(63,110,242,0.08)]'
            : 'border-line text-ink-1 hover:border-brand/35'"
          @click="choose(preset)"
        >
          <span
            class="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg text-[10px] font-bold text-white"
            :style="{ background: preset.color }"
          >{{ preset.initial }}</span>
          <span class="truncate">{{ preset.name }}</span>
        </button>
      </div>

      <div class="mt-3 grid gap-2.5 sm:grid-cols-[150px_minmax(0,1fr)]">
        <div>
          <label class="mb-1 block text-[10.5px] font-medium text-ink-2">名称</label>
          <input v-model="form.name" class="h-9 w-full rounded-xl border border-line bg-bg-0 px-3 text-[12px] outline-none focus:border-brand/50" />
        </div>
        <div>
          <label class="mb-1 flex items-center justify-between text-[10.5px] font-medium text-ink-2">
            <span>Base URL</span><span class="font-normal">可填到 /v1</span>
          </label>
          <input
            v-model="form.base_url"
            spellcheck="false"
            placeholder="https://api.example.com/v1"
            class="h-9 w-full rounded-xl border border-line bg-bg-0 px-3 font-mono text-[12px] outline-none focus:border-brand/50"
          />
        </div>
      </div>

      <div class="mt-2.5">
        <label class="mb-1 flex items-center justify-between text-[10.5px] font-medium text-ink-2">
          <span>API Key</span><span class="font-normal">只写不回读</span>
        </label>
        <input
          v-model="form.api_key"
          type="password"
          autocomplete="new-password"
          placeholder="sk-…（本地服务可留空）"
          class="h-9 w-full rounded-xl border border-line bg-bg-0 px-3 text-[12px] outline-none focus:border-brand/50"
        />
      </div>

      <div
        v-if="probe.touched && (probe.message || probing)"
        class="mt-2.5 flex items-start gap-1.5 rounded-xl border px-2.5 py-2 text-[10.5px]"
        :class="probe.ok ? 'border-ok/20 bg-ok/10 text-ok' : 'border-err/20 bg-err/10 text-err'"
      >
        <LoaderCircle v-if="probing" :size="13" class="mt-px animate-spin" />
        <Check v-else-if="probe.ok" :size="13" class="mt-px" />
        <span class="min-w-0 flex-1 break-words">{{ probing ? '正在测试连接并获取模型…' : probe.message }}</span>
        <button
          v-if="!probe.ok && !probing"
          type="button"
          class="shrink-0 underline hover:no-underline"
          @click="step = 2"
        >仍然添加</button>
      </div>
    </template>

    <template v-else>
      <div class="mb-2 flex items-center justify-between gap-2">
        <p class="text-[10.5px] text-ink-2">未勾选的模型不会出现在能力选择器里，之后可在详情里调整</p>
        <button type="button" class="cursor-pointer text-[10.5px] text-brand hover:underline" @click="toggleAll">
          {{ allSelected ? '全不选' : '全选' }}
        </button>
      </div>

      <div v-if="!models.length" class="rounded-xl border border-dashed border-line px-3 py-6 text-center">
        <p class="text-[12px] text-ink-1">没有获取到模型</p>
        <p class="mt-0.5 text-[10.5px] text-ink-2">可以先用空清单创建，进详情后手动添加模型 ID</p>
      </div>

      <div v-else class="max-h-[46vh] space-y-3 overflow-y-auto pr-0.5">
        <div v-for="group in groupByModality()" :key="group.modality">
          <p class="mb-1 flex items-center gap-1.5 text-[10.5px] font-medium text-ink-2">
            <span class="rounded px-1 py-0.5 text-[10px]" :class="modalityChip(group.modality)">
              {{ modalityLabel(group.modality) }}
            </span>
            {{ group.items.length }} 个
          </p>
          <label
            v-for="model in group.items"
            :key="model.id"
            class="mb-1 flex cursor-pointer items-center gap-2 rounded-xl border px-2.5 py-2 transition-colors"
            :class="selected.has(model.id) ? 'border-brand/40 bg-brand/5' : 'border-line hover:border-brand/25'"
          >
            <input
              type="checkbox"
              class="h-3.5 w-3.5 accent-[var(--primary)]"
              :checked="selected.has(model.id)"
              @change="toggle(model.id)"
            />
            <span class="min-w-0 flex-1">
              <span class="block truncate font-mono text-[11.5px] text-ink-0">{{ model.id }}</span>
              <span class="block truncate text-[10px] text-ink-2">
                {{ model.label && model.label !== model.id ? model.label : modalityLabel(model.modalities[0] ?? 'text') }}
              </span>
            </span>
            <span v-for="cap in model.caps.slice(0, 2)" :key="cap" class="rounded bg-bg-2 px-1 py-0.5 text-[9.5px] text-ink-2">{{ capLabel(cap) }}</span>
          </label>
        </div>
      </div>
    </template>

    <template #footer>
      <button
        v-if="step === 1"
        type="button"
        class="h-8 cursor-pointer rounded-xl border border-line px-3 text-[12px] text-ink-1"
        @click="emit('close')"
      >取消</button>
      <button
        v-if="step === 1"
        type="button"
        class="inline-flex h-8 cursor-pointer items-center gap-1 rounded-xl bg-gradient-to-r from-brand to-brand-cyan px-3.5 text-[12px] font-medium text-white shadow-glow disabled:opacity-40"
        :disabled="!canProbe || probing"
        @click="runProbe"
      >
        <LoaderCircle v-if="probing" :size="13" class="animate-spin" />
        测试连接并继续 <ChevronRight v-if="!probing" :size="13" />
      </button>

      <template v-else>
        <button
          type="button"
          class="mr-auto inline-flex h-8 cursor-pointer items-center gap-0.5 rounded-xl px-2 text-[12px] text-ink-2 hover:text-ink-0"
          @click="step = 1"
        ><ChevronLeft :size="13" /> 上一步</button>
        <button type="button" class="h-8 cursor-pointer rounded-xl border border-line px-3 text-[12px] text-ink-1" @click="emit('close')">取消</button>
        <button
          type="button"
          class="inline-flex h-8 cursor-pointer items-center gap-1 rounded-xl bg-gradient-to-r from-brand to-brand-cyan px-3.5 text-[12px] font-medium text-white shadow-glow disabled:opacity-40"
          :disabled="creating"
          @click="create"
        >
          <Plus :size="13" /> {{ creating ? '添加中…' : '添加提供方' }}
        </button>
      </template>
    </template>
  </ModalShell>
</template>
