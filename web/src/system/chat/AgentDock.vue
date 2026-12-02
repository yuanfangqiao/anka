<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ChevronDown, ChevronRight } from 'lucide-vue-next'
import DockBar from '../../components/DockBar.vue'
import { useAppNavigation } from '../../services/navigation'
import { detectPlatform } from '../useInstallPrompt'
import AgentQuickInput from './AgentQuickInput.vue'
import AgentFeedback from './AgentFeedback.vue'
import ChatView from './ChatView.vue'
import { useChat } from './useChat'
import { pauseWebUse, webUseActivity, webUseRunId } from '../../runtime/webUse/client'

const props = defineProps<{ desktop: boolean }>()
const ChatMarkdown = defineAsyncComponent(() => import('./ChatMarkdown.vue'))
type Mode = 'closed' | 'quick' | 'chat'
type Direction = 'left' | 'up' | 'right' | 'down'
const mode = ref<Mode>('closed')
const dockMinimized = ref(false)
const dockBar = ref<InstanceType<typeof DockBar>>()
const restoreButton = ref<HTMLButtonElement>()
const lastOpen = ref<Exclude<Mode, 'closed'>>('quick')
const closeDown = ref(false)
const quick = ref<InstanceType<typeof AgentQuickInput>>()
const chat = ref<InstanceType<typeof ChatView>>()
const orb = ref<HTMLElement>()
const chatMounted = ref(false)
const keyboardOffset = ref(0)
const availableHeight = ref(window.innerHeight)
const { displayMessages, activeSessionId, lastWebUseResult, sending } = useChat()
const quickSession = ref<string>()
const quickMessageId = ref(0)
const resultVisible = ref(false)
let resultTimer = 0

const scale = computed(() => props.desktop && detectPlatform() === 'desktop' ? 2 / 3 : 1)
const desktopOrbSize = computed(() => 58 * scale.value)
const desktopGap = 8
const styles = computed(() => ({
  '--agent-size': props.desktop ? desktopOrbSize.value + 'px' : undefined,
  '--agent-scale': scale.value,
  '--agent-gap': desktopGap + 'px',
  '--agent-inset': (props.desktop ? 8 * scale.value : 0) + 'px',
  '--agent-keyboard': keyboardOffset.value + 'px',
  '--agent-viewport': availableHeight.value + 'px',
}))

const quickReply = computed(() => {
  if (quickSession.value !== activeSessionId.value) return ''
  return displayMessages.value.filter(m => m.role === 'assistant' && m.id > quickMessageId.value)
    .flatMap(m => m.blocks.flatMap(block => block.kind === 'text' ? [block.text] : []))
    .join('\n').trim()
})

function rememberQuickSend() {
  quickSession.value = activeSessionId.value
  quickMessageId.value = displayMessages.value.at(-1)?.id ?? 0
}

async function open(next: 'quick' | 'chat') {
  if (next === 'chat') {
    if (webUseRunId.value) pauseWebUse()
    chatMounted.value = true
  }
  if (next !== 'quick') quick.value?.cancelVoice()
  closeDown.value = false
  resultVisible.value = false
  dockBar.value?.closeExpanded()
  dockMinimized.value = false
  mode.value = next
  lastOpen.value = next
  await nextTick()
  if (mode.value !== next) return
  if (next === 'quick') quick.value?.focus()
  else chat.value?.focus()
}

async function restoreDock(event: MouseEvent) {
  dockMinimized.value = false
  if (event.detail !== 0) return
  await nextTick()
  const dockElement = dockBar.value?.$el as HTMLElement | undefined
  dockElement?.querySelector<HTMLButtonElement>(props.desktop ? '.minimize-dock' : '.expand-dock')?.focus({ preventScroll: true })
}

watch(dockMinimized, async minimized => {
  const dockElement = dockBar.value?.$el as HTMLElement | undefined
  if (!minimized || !dockElement?.contains(document.activeElement)) return
  await nextTick()
  restoreButton.value?.focus({ preventScroll: true })
})

function close(down = false, restoreFocus = true) {
  if (mode.value === 'closed') return
  quick.value?.cancelVoice()
  closeDown.value = down
  mode.value = 'closed'
  if (restoreFocus) orb.value?.querySelector<HTMLButtonElement>('.up')?.focus({ preventScroll: true })
}

function select(direction: Direction) {
  if (direction === 'left') void open('quick')
  else if (direction === 'up') void open('chat')
  else close(direction === 'down')
}

function onKey(event: KeyboardEvent) {
  if (event.isComposing || event.defaultPrevented) return
  if (event.ctrlKey && event.key === 'Tab') {
    event.preventDefault()
    if (mode.value === 'closed') void open(lastOpen.value)
    else close()
  } else if (event.key === 'Escape') {
    if (webUseRunId.value && webUseActivity.value !== 'paused') pauseWebUse()
    else if (mode.value !== 'closed') close()
    else return
    event.preventDefault()
  }
}

function syncViewport() {
  const viewport = window.visualViewport
  availableHeight.value = viewport?.height ?? window.innerHeight
  const offset = viewport ? window.innerHeight - viewport.height - viewport.offsetTop : 0
  keyboardOffset.value = offset > 90 ? offset : 0
}

const unregisterBack = useAppNavigation().registerOverlay({
  canGoBack: () => mode.value !== 'closed',
  back: () => close(true),
  priority: 5,
})

watch(webUseRunId, id => {
  if (!id) return
  resultVisible.value = false
  close(false, false)
})
watch(activeSessionId, (id, previous) => {
  if (id && !previous && quickSession.value === '' && sending.value) quickSession.value = id
})
watch(lastWebUseResult, result => {
  if (!result || mode.value === 'chat') return
  resultVisible.value = true
  window.clearTimeout(resultTimer)
  resultTimer = window.setTimeout(() => { resultVisible.value = false }, 8000)
})

onMounted(() => {
  document.addEventListener('keydown', onKey)
  window.addEventListener('resize', syncViewport)
  window.visualViewport?.addEventListener('resize', syncViewport)
  window.visualViewport?.addEventListener('scroll', syncViewport)
  syncViewport()
})
onBeforeUnmount(() => {
  unregisterBack()
  window.clearTimeout(resultTimer)
  document.removeEventListener('keydown', onKey)
  window.removeEventListener('resize', syncViewport)
  window.visualViewport?.removeEventListener('resize', syncViewport)
  window.visualViewport?.removeEventListener('scroll', syncViewport)
})
</script>

<template>
  <div class="agent-dock-shell" :class="{ desktop }" :style="styles">
    <div class="agent-dock"
      :class="{ desktop, 'is-minimized': dockMinimized, 'is-quick': mode === 'quick', 'is-chat': mode === 'chat', 'close-down': closeDown }">
      <div class="dock-slot">
        <DockBar ref="dockBar" v-model:minimized="dockMinimized" class="app-dock" :desktop="desktop"
          :reserved-width="desktop ? desktopOrbSize + desktopGap : undefined" :inert="mode === 'quick'" />
        <div class="quick-slot" :inert="mode !== 'quick'">
          <AgentQuickInput ref="quick" @sent="rememberQuickSend" @web-send="close(false, false)" />
        </div>
      </div>
      <div ref="orb" class="agent-orb" role="group" aria-label="Anka" :inert="dockMinimized"
        @touchstart.passive="!desktop && dockBar?.gestureStart($event)"
        @touchmove.passive="!desktop && dockBar?.gestureMove($event)">
        <button class="direction left" type="button" aria-label="Anka 快捷输入" :aria-expanded="mode === 'quick'" @click="select('left')" />
        <button class="direction up" type="button" aria-label="Anka 完整对话" :aria-expanded="mode === 'chat'" @click="select('up')" />
        <button class="direction right" type="button" aria-label="Anka 向右收起" @click="select('right')" />
        <button class="direction down" type="button" aria-label="Anka 向下收起" @click="select('down')" />
        <span class="orb-center" aria-hidden="true" />
      </div>
      <section v-if="chatMounted" class="agent-dialog" aria-label="Anka 对话窗口" :inert="mode !== 'chat'">
        <header>
          <div class="chat-title"><img src="/icons/icon-192.png" alt="">Anka</div>
          <div class="dialog-controls">
            <button type="button" aria-label="向右收起对话" @click="close()"><ChevronRight :size="17" /></button>
            <button type="button" aria-label="向下收起对话" @click="close(true)"><ChevronDown :size="17" /></button>
          </div>
        </header>
        <div class="dialog-body"><ChatView ref="chat" embedded @web-send="close(false, false)" /></div>
      </section>
      <div v-if="mode !== 'chat' && (resultVisible || (mode === 'quick' && quickReply))" class="agent-result">
        <ChatMarkdown role="status" class="agent-result-text" :source="(resultVisible ? lastWebUseResult?.text : quickReply) ?? ''" />
        <button type="button" @click="open('chat')">打开对话</button>
        <button v-if="resultVisible" type="button" @click="resultVisible = false">收起</button>
      </div>
      <AgentFeedback />
    </div>
    <Transition name="agent-dock-line">
      <button
        v-if="dockMinimized"
        ref="restoreButton"
        type="button"
        class="agent-dock-restore"
        title="恢复 Dock"
        aria-label="恢复 Dock"
        @click="restoreDock"
        @touchstart.passive="dockBar?.gestureStart($event)"
        @touchmove.passive="dockBar?.gestureMove($event)"
      >
        <span aria-hidden="true"></span>
      </button>
    </Transition>
  </div>
</template>

<style scoped src="./agentDock.css"></style>
