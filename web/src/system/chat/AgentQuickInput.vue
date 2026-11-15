<script setup lang="ts">
import { computed, ref } from 'vue'
import { Loader2, Mic, Send, Square } from 'lucide-vue-next'
import { useChat } from './useChat'
import { useDockVoice } from './useDockVoice'
import WebUseMode from './WebUseMode.vue'
import { webUseEnabled } from '../../runtime/webUse/client'

const emit = defineEmits<{ webSend: []; sent: [] }>()
const { draft, sending, send, stop } = useChat()
const input = ref<HTMLInputElement>()
const voice = useDockVoice(input, draft)
const { status } = voice
const voiceLabel = computed(() => ({
  idle: '长按空格说话', permission: '等待麦克风权限…',
  recording: '正在听，松开转文字', transcribing: '正在转写…',
})[status.value])

function submit(event: SubmitEvent) {
  event.preventDefault()
  const text = draft.value.trim()
  if (!text || sending.value || status.value !== 'idle') return
  const web = webUseEnabled.value
  draft.value = ''
  emit('sent')
  if (web) emit('webSend')
  void send(text, undefined, web)
}

function pressMic(event: PointerEvent) {
  if (event.button !== 0 || sending.value) return
  event.preventDefault()
  ;(event.currentTarget as HTMLButtonElement).setPointerCapture(event.pointerId)
  void voice.start()
}

function keyMic(event: KeyboardEvent) {
  if (!event.repeat && !sending.value) void voice.start()
}

defineExpose({
  focus: () => input.value?.focus({ preventScroll: true }),
  cancelVoice: voice.cancel,
})
</script>

<template>
  <form class="agent-quick-form" aria-label="Anka 快捷输入" @submit="submit">
    <input ref="input" v-model="draft" aria-label="快捷输入" enterkeyhint="send"
      :placeholder="status === 'idle' ? '问问 Anka…' : voiceLabel"
      @keydown="voice.keydown" @keyup="voice.keyup" @blur="voice.blur">
    <span class="voice-hint" :class="{ 'voice-active': status !== 'idle' }" aria-live="polite">{{ voiceLabel }}</span>
    <WebUseMode compact />
    <button class="voice-button" :class="{ 'voice-active': status === 'recording' }"
      type="button" aria-label="长按录音" :title="voiceLabel" :aria-pressed="status === 'recording'"
      :disabled="sending || status === 'transcribing'"
      @pointerdown="pressMic" @pointerup="voice.release" @pointercancel="voice.cancel" @lostpointercapture="voice.release"
      @keydown.space.prevent="keyMic" @keyup.space.prevent="voice.release"
      @keydown.enter.prevent="keyMic" @keyup.enter.prevent="voice.release">
      <Loader2 v-if="status === 'transcribing'" :size="16" class="animate-spin" />
      <Mic v-else :size="16" />
    </button>
    <button v-if="sending" type="button" class="send" aria-label="终止" @click="stop">
      <Square :size="14" fill="currentColor" />
    </button>
    <button v-else type="submit" class="send" aria-label="发送消息" :disabled="!draft.trim() || status !== 'idle'">
      <Send :size="15" />
    </button>
  </form>
</template>

<style scoped>
.agent-quick-form {
  display: flex; align-items: center; gap: 5px; width: 100%; height: 100%;
  padding: 3px 6px 3px 12px; background: var(--bg-1); border: 1px solid var(--line);
  border-radius: 16px; box-shadow: 0 6px 22px #17283d24;
}
input { width: 0; flex: 1; min-width: 0; background: transparent; outline: none; font-size: 13px; }
input::placeholder { color: var(--text-2); }
.voice-hint { color: var(--text-2); font-size: 10px; white-space: nowrap; }
.voice-active { color: var(--primary); }
.voice-button, .send {
  display: grid; place-items: center; width: 29px; height: 30px; flex: none;
  border-radius: 9px; cursor: pointer;
}
.voice-button { touch-action: none; }
.voice-button:hover, .voice-button.voice-active { background: var(--bg-2); }
.send { color: white; background: linear-gradient(115deg, var(--primary), var(--cyan)); }
button:disabled { opacity: .42; cursor: default; }
@media (max-width: 639px) {
  .voice-hint { display: none; }
  input { font-size: 16px; }
  .voice-button, .send { width: 36px; height: 40px; }
}
</style>
