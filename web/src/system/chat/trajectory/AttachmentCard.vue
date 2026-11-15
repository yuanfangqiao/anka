<script setup lang="ts">
/** DSH 式附件卡片：缩略图 + 文件名 + 类型/大小/尺寸，点击放大预览。 */
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { X } from 'lucide-vue-next'
import type { TrajectoryAttachment } from './types'

const props = defineProps<{ attachment: TrajectoryAttachment }>()
const open = ref(false)

function onKey(event: KeyboardEvent) {
  if (event.key === 'Escape') open.value = false
}
watch(open, (value) => {
  if (value) window.addEventListener('keydown', onKey)
  else window.removeEventListener('keydown', onKey)
})
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))

const sizeText = computed(() => {
  const bytes = props.attachment.bytes
  if (!bytes || bytes < 1024) return `${bytes || 0}B`
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)}KB`
  return `${(bytes / 1024 / 1024).toFixed(1)}MB`
})

const meta = computed(() => {
  const parts = [props.attachment.mime, sizeText.value]
  if (props.attachment.width && props.attachment.height) {
    parts.push(`${props.attachment.width} × ${props.attachment.height}`)
  }
  return parts.join(' · ')
})
</script>

<template>
  <li class="traj-attachment">
    <button type="button" class="traj-attachment-thumb" :aria-label="`预览 ${attachment.name}`" @click="open = true">
      <img :src="attachment.url" :alt="attachment.name" loading="lazy" />
    </button>
    <div class="traj-attachment-info">
      <span class="traj-attachment-name" :title="attachment.name">{{ attachment.name }}</span>
      <span class="traj-attachment-meta">{{ meta }}</span>
    </div>
    <Teleport to="body">
      <div v-if="open" class="traj-attachment-lightbox" @click="open = false">
        <button type="button" class="traj-attachment-close" aria-label="关闭预览" @click.stop="open = false">
          <X :size="18" />
        </button>
        <img :src="attachment.url" :alt="attachment.name" @click.stop />
        <p class="traj-attachment-caption">{{ attachment.name }} · {{ meta }}</p>
      </div>
    </Teleport>
  </li>
</template>

<style src="./trajectory-attachment.css"></style>
