<script setup lang="ts">
import { MousePointer2 } from 'lucide-vue-next'
import { computed } from 'vue'
import { pauseWebUse, resumeWebUse, webUseActivity, webUseCommand, webUseRunId } from '../../runtime/webUse/client'
import { agentClick, agentCursor } from '../../runtime/webUse/cursor'
import { useChat } from './useChat'

const { stopRun } = useChat()
const labels: Record<string, string> = {
  open_app: '正在打开应用', tap: '正在点击', fill: '正在输入', scroll: '正在滚动', stroke: '正在绘制',
  double_tap: '正在双击', hover: '正在悬停', press: '正在按键', drag: '正在拖动', swipe: '正在滑动',
}
const message = computed(() => {
  switch (webUseActivity.value) {
    case 'paused': return '你已接管，网页操作暂停'
    case 'observing': return 'Anka 正在查看页面'
    case 'acting': return 'Anka ' + (labels[webUseCommand.value] ?? '正在操作')
    default: return 'Anka 正在准备下一步'
  }
})
const showEdge = computed(() => !!webUseRunId.value && webUseActivity.value !== 'paused')
const position = ({ x, y }: { x: number; y: number }) => ({ transform: `translate3d(${x}px, ${y}px, 0)` })
</script>

<template>
  <Teleport to="body">
    <div v-if="showEdge" class="agent-web-edge" :data-phase="webUseActivity" aria-hidden="true">
      <div class="agent-web-breath" />
    </div>
    <div v-if="agentClick" :key="agentClick.key" class="agent-web-click"
      :style="position(agentClick)" aria-hidden="true" />
    <div v-if="showEdge && agentCursor" class="agent-web-cursor" :class="{ gliding: agentCursor.gliding }"
      :style="position(agentCursor)" aria-hidden="true">
      <MousePointer2 :size="24" :stroke-width="1.6" />
    </div>
    <div v-if="webUseRunId" class="agent-web-status" aria-label="网页操作状态">
      <span class="agent-web-dot" :class="{ paused: webUseActivity === 'paused' }" aria-hidden="true" />
      <span class="agent-web-message" role="status">{{ message }}</span>
      <button v-if="webUseActivity === 'paused'" type="button" @click="resumeWebUse">继续</button>
      <button v-else type="button" @click="pauseWebUse">接管</button>
      <button type="button" class="agent-web-end" @click="stopRun(webUseRunId)">结束</button>
    </div>
  </Teleport>
</template>

<style scoped>
.agent-web-edge {
  position: fixed; inset: 1px; border-radius: 16px; pointer-events: none; z-index: 85;
  opacity: .94; transition: opacity 520ms ease-in-out;
}
.agent-web-breath {
  position: absolute; inset: 0; border-radius: inherit;
  box-shadow: inset 0 0 0 4px #2c6df1, inset 0 0 10px 1px #317dec40;
  animation: agent-edge 3.8s cubic-bezier(.42, 0, .58, 1) infinite;
}
.agent-web-edge[data-phase="observing"] { opacity: .79; }
.agent-web-edge[data-phase="waiting"] { opacity: .67; }
.agent-web-cursor, .agent-web-click {
  position: fixed; top: 0; left: 0; width: 0; height: 0;
  pointer-events: none; z-index: 2147483646;
}
.agent-web-cursor { z-index: 2147483647; }
.agent-web-cursor.gliding { transition: transform 165ms cubic-bezier(.25, .1, .3, 1); }
.agent-web-cursor svg {
  position: absolute; left: -4px; top: -4px; overflow: visible;
  color: #235ccb; fill: #fff;
  filter: drop-shadow(0 0 3px #39caff) drop-shadow(0 0 8px #1984ff);
}
.agent-web-click::after {
  content: ''; position: absolute; inset: -12px; width: 24px; height: 24px;
  box-sizing: border-box; border: 2px solid #62c9ff; border-radius: 50%;
  box-shadow: 0 0 9px #268dff, inset 0 0 5px #268dff8c;
  animation: agent-click 340ms ease-out both;
}
.agent-web-status {
  position: fixed; z-index: 84; top: calc(env(safe-area-inset-top, 0px) + 9px);
  left: 50%; transform: translateX(-50%); max-width: calc(100vw - 24px);
  display: flex; align-items: center; gap: 7px; padding: 4px 7px 4px 11px;
  background: var(--bg-1); color: var(--text-0); border: 1px solid var(--line);
  border-radius: 999px; box-shadow: 0 4px 20px #26457723; font-size: 12px; pointer-events: none;
}
.agent-web-dot { width: 6px; height: 6px; flex: none; background: var(--primary); border-radius: 50%; }
.agent-web-dot.paused { background: var(--warn); }
.agent-web-message { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
button { color: var(--primary); padding: 4px 6px; cursor: pointer; pointer-events: auto; flex: none; }
.agent-web-end { color: var(--text-1); }
@keyframes agent-edge {
  0%, 100% { box-shadow: inset 0 0 0 3px #2456c8, inset 0 0 8px 0 #2456c82e; }
  43% { box-shadow: inset 0 0 0 6px #7aceff, inset 0 0 27px 3px #449df569; }
}
@keyframes agent-click {
  from { transform: scale(.6); opacity: 1; }
  to { transform: scale(1.9); opacity: 0; }
}
@media (prefers-reduced-motion: reduce) {
  .agent-web-breath, .agent-web-click::after { animation: none; }
  .agent-web-edge, .agent-web-cursor.gliding { transition: none; }
}
</style>
