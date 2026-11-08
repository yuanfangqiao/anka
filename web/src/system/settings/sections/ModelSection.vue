<script setup lang="ts">
/**
 * 模型服务 v2：应用能力（bindings）+ 提供方（providers）+ 提供方详情。
 *
 * 结构：
 * - 上半屏回答"应用现在能用什么"（能力 → 提供方 · 模型）
 * - 下半屏回答"能力从哪来"（多提供方、多模态、模型 ID 即版本）
 * - 详情页维护凭证 / 健康 / 模型清单
 *
 * 所有变更由本组件统一调 API 并重载快照，子组件只负责草稿与上抛。
 */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { AlertCircle, RefreshCw } from 'lucide-vue-next'
import { api, type ModelService, type Provider } from '../../../services/api'
import { useToast } from '../../../composables/useToast'
import { useAppNavigation } from '../../../services/navigation'
import CapabilityRows from './model/CapabilityRows.vue'
import ProviderList from './model/ProviderList.vue'
import ProviderDetail from './model/ProviderDetail.vue'
import AddProviderDialog from './model/AddProviderDialog.vue'
import ModelPicker from './model/ModelPicker.vue'

const toast = useToast()
const navigation = useAppNavigation()

const svc = ref<ModelService | null>(null)
const loading = ref(true)
const busy = ref(false)
const error = ref('')
const detailId = ref<string | null>(null)
const adding = ref(false)
const picking = ref<string | null>(null)

const providers = computed(() => svc.value?.providers ?? [])
const bindings = computed(() => svc.value?.bindings ?? {})
const capabilities = computed(() => svc.value?.capabilities ?? [])
const detailProvider = computed(() => providers.value.find((p) => p.id === detailId.value) ?? null)
const pickCapability = computed(() => capabilities.value.find((c) => c.key === picking.value) ?? null)

async function load() {
  loading.value = true
  error.value = ''
  try {
    svc.value = await api.modelService()
    if (detailId.value && !svc.value.providers.some((p) => p.id === detailId.value)) {
      detailId.value = null
    }
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}

onMounted(load)

// 移动端：详情页优先响应系统返回；弹层打开时先关弹层
const unregister = navigation.register({
  appId: 'settings',
  priority: 20,
  canGoBack: () => Boolean(adding.value || picking.value || detailId.value),
  back: () => {
    if (adding.value) adding.value = false
    else if (picking.value) picking.value = null
    else detailId.value = null
  },
})
onUnmounted(unregister)

function onCreated(provider: Provider) {
  adding.value = false
  void load().then(() => {
    detailId.value = provider.id
    toast.ok(`已添加 ${provider.name}，可在详情里继续调整模型`)
  })
}

async function bind(capability: string, providerId: string, modelId: string) {
  if (busy.value) return
  busy.value = true
  try {
    svc.value = await api.bindCapability(capability, providerId, modelId)
    picking.value = null
    const cap = capabilities.value.find((c) => c.key === capability)
    toast.ok(`${cap?.title ?? '能力'}已切换为 ${bindings.value[capability]?.model_id ?? modelId}，新会话生效`)
  } catch (e) {
    toast.err(`绑定失败：${(e as Error).message}`)
  } finally {
    busy.value = false
  }
}

async function unbind(capability: string) {
  busy.value = true
  try {
    svc.value = await api.unbindCapability(capability)
    picking.value = null
    toast.ok('已解除绑定')
  } catch (e) {
    toast.err(`解绑失败：${(e as Error).message}`)
  } finally {
    busy.value = false
  }
}

async function saveProvider(payload: { name: string; base_url: string; api_key?: string }) {
  if (!detailProvider.value) return
  busy.value = true
  try {
    await api.updateProvider(detailProvider.value.id, payload)
    await load()
    toast.ok('提供方已保存')
  } catch (e) {
    toast.err(`保存失败：${(e as Error).message}`)
  } finally {
    busy.value = false
  }
}

async function testProvider() {
  if (!detailProvider.value) return
  busy.value = true
  try {
    const result = await api.testProvider(detailProvider.value.id)
    await load()
    if (result.ok) toast.ok(`连接成功 · ${result.model ?? ''}${result.latency_ms ? ` · ${result.latency_ms} ms` : ''}`)
    else toast.err(result.message || '连接失败')
  } catch (e) {
    toast.err(`测试失败：${(e as Error).message}`)
  } finally {
    busy.value = false
  }
}

async function syncModels() {
  if (!detailProvider.value) return
  busy.value = true
  try {
    const provider = await api.syncProviderModels(detailProvider.value.id)
    await load()
    toast.ok(`已获取 ${provider.models.length} 个模型`)
  } catch (e) {
    await load()
    toast.err(`获取模型失败：${(e as Error).message}`)
  } finally {
    busy.value = false
  }
}

async function toggleModel(payload: { modelId: string; enabled: boolean }) {
  if (!detailProvider.value) return
  busy.value = true
  try {
    await api.updateProviderModel(detailProvider.value.id, payload.modelId, { enabled: payload.enabled })
    await load()
  } catch (e) {
    toast.err(`操作失败：${(e as Error).message}`)
  } finally {
    busy.value = false
  }
}

async function addModel(payload: { id: string; label: string; modalities: string[] }) {
  if (!detailProvider.value) return
  busy.value = true
  try {
    await api.addProviderModel(detailProvider.value.id, {
      id: payload.id,
      label: payload.label || undefined,
      modalities: payload.modalities,
    })
    await load()
    toast.ok('模型已添加')
  } catch (e) {
    toast.err(`添加失败：${(e as Error).message}`)
  } finally {
    busy.value = false
  }
}

async function removeModel(modelId: string) {
  if (!detailProvider.value) return
  busy.value = true
  try {
    const result = await api.deleteProviderModel(detailProvider.value.id, modelId)
    await load()
    toast.ok(result.unbound.length ? `已移除，并解除 ${result.unbound.length} 个绑定` : '模型已移除')
  } catch (e) {
    toast.err(`移除失败：${(e as Error).message}`)
  } finally {
    busy.value = false
  }
}

async function toggleProviderEnabled() {
  if (!detailProvider.value) return
  const next = !detailProvider.value.enabled
  busy.value = true
  try {
    await api.updateProvider(detailProvider.value.id, { enabled: next })
    await load()
    toast.ok(next ? '提供方已启用' : '提供方已停用，绑定会保留但不再可用')
  } catch (e) {
    toast.err(`操作失败：${(e as Error).message}`)
  } finally {
    busy.value = false
  }
}

async function removeProvider() {
  if (!detailProvider.value) return
  const id = detailProvider.value.id
  busy.value = true
  try {
    const result = await api.deleteProvider(id, true)
    detailId.value = null
    await load()
    toast.ok(result.unbound.length ? `已删除，并解除 ${result.unbound.length} 个绑定` : '提供方已删除')
  } catch (e) {
    toast.err(`删除失败：${(e as Error).message}`)
  } finally {
    busy.value = false
  }
}

function addProviderFromPicker() {
  picking.value = null
  adding.value = true
}

function pickModel(providerId: string, modelId: string) {
  if (!picking.value) return
  void bind(picking.value, providerId, modelId)
}

function openPicker(capability: string) {
  if (!providers.value.length) {
    adding.value = true
    return
  }
  picking.value = capability
}
</script>

<template>
  <section class="space-y-3">
    <div v-if="error && !svc" class="flex items-start gap-2 rounded-card border border-err/25 bg-err/10 p-4">
      <AlertCircle :size="16" class="mt-0.5 shrink-0 text-err" />
      <div class="min-w-0 flex-1">
        <p class="text-[13px] font-medium">模型服务加载失败</p>
        <p class="mt-0.5 break-words text-[11px] text-ink-2">{{ error }}</p>
      </div>
      <button
        type="button"
        class="inline-flex h-8 shrink-0 cursor-pointer items-center gap-1 rounded-xl border border-line px-2.5 text-[12px]"
        @click="load"
      ><RefreshCw :size="13" /> 重试</button>
    </div>

    <template v-else-if="!detailProvider">
      <CapabilityRows
        :capabilities="capabilities"
        :bindings="bindings"
        :providers="providers"
        @pick="openPicker"
      />
      <ProviderList
        :providers="providers"
        :loading="loading"
        @open="detailId = $event"
        @add="adding = true"
      />
    </template>

    <ProviderDetail
      v-else
      :provider="detailProvider"
      :bindings="bindings"
      :capabilities="capabilities"
      :busy="busy"
      @back="detailId = null"
      @save="saveProvider"
      @test="testProvider"
      @sync="syncModels"
      @toggle-model="toggleModel"
      @add-model="addModel"
      @remove-model="removeModel"
      @set-default="bind($event.capability, detailProvider.id, $event.modelId)"
      @toggle-enabled="toggleProviderEnabled"
      @delete="removeProvider"
    />

    <AddProviderDialog v-if="adding" @close="adding = false" @created="onCreated" />

    <ModelPicker
      v-if="pickCapability"
      :capability="pickCapability"
      :providers="providers"
      :bindings="bindings"
      @pick="pickModel"
      @unbind="unbind(pickCapability.key)"
      @close="picking = null"
      @add-provider="addProviderFromPicker"
    />
  </section>
</template>
