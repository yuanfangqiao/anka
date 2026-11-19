<script setup lang="ts">
import { ref } from 'vue'
import { GitBranch, LoaderCircle } from 'lucide-vue-next'
import BaseButton from '../../components/ui/BaseButton.vue'
import BaseCard from '../../components/ui/BaseCard.vue'

const props = defineProps<{
  disabled: boolean
  installing: boolean
  install: (url: string) => Promise<boolean>
}>()
const url = ref('')

async function submit() {
  if (props.disabled || !url.value.trim()) return
  if (await props.install(url.value.trim())) url.value = ''
}
</script>

<template>
  <BaseCard class="!p-3.5">
    <form class="space-y-2.5" @submit.prevent="submit">
      <label class="flex items-center gap-2 text-sm font-semibold text-ink-0" for="plugin-git-url">
        <GitBranch :size="16" class="text-brand" />
        从 Git 安装
      </label>
      <div class="flex flex-col gap-2 sm:flex-row">
        <input
          id="plugin-git-url"
          v-model="url"
          type="url"
          placeholder="https://github.com/owner/repo.git"
          autocomplete="off"
          autocapitalize="off"
          spellcheck="false"
          maxlength="2048"
          required
          :disabled="disabled"
          class="h-10 w-full min-w-0 rounded-xl border border-line bg-bg-0 px-3 text-sm outline-none placeholder:text-ink-2 focus:border-brand/60 disabled:opacity-60"
        />
        <BaseButton type="submit" class="shrink-0" :disabled="disabled || !url.trim()">
          <LoaderCircle v-if="installing" :size="16" class="animate-spin" />
          {{ installing ? '正在安装…' : '下载并安装' }}
        </BaseButton>
      </div>
    </form>
  </BaseCard>
</template>
