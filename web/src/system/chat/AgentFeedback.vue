<script setup lang="ts">
import { computed } from 'vue'
import { pauseWebUse, resumeWebUse, webUseActivity, webUseCommand, webUseCommandName, webUseRunId } from '../../runtime/webUse/client'
import { agentAim, agentClick, agentCursor, agentCursorHome, agentEntry, arrivalLabel } from '../../runtime/webUse/cursor'
import { useChat } from './useChat'

const { stopRun } = useChat()
const labels: Record<string, string> = {
  open_app: '正在打开应用', app_action: '正在执行应用命令', tap: '正在点击',
  fill: '正在输入', scroll: '正在滚动', stroke: '正在绘制',
  double_tap: '正在双击', hover: '正在悬停', press: '正在按键', drag: '正在拖动', swipe: '正在滑动',
}
const message = computed(() => {
  switch (webUseActivity.value) {
    case 'paused': return '你已接管，网页操作暂停'
    case 'observing': return 'Anka 正在查看页面'
    case 'acting': return webUseCommandName.value ? 'Anka 正在执行 ' + webUseCommandName.value
      : 'Anka ' + (labels[webUseCommand.value] ?? '正在操作')
    default: return arrivalLabel.value ? 'Anka 已进入「' + arrivalLabel.value + '」' : 'Anka 正在准备下一步'
  }
})
const showEdge = computed(() => !!webUseRunId.value && webUseActivity.value !== 'paused')
const pointerCommands = new Set(['tap', 'double_tap', 'hover', 'drag', 'swipe', 'stroke'])
const cursor = computed(() => agentAim.value ?? agentCursor.value)
const pointing = computed(() => !!(agentAim.value || agentClick.value || agentEntry.value) ||
  webUseActivity.value === 'acting' && pointerCommands.has(webUseCommand.value))
const position = ({ x, y }: { x: number; y: number }) => ({ transform: `translate3d(${x}px, ${y}px, 0)` })
</script>

<template>
  <Teleport to="body">
    <div v-if="showEdge" class="agent-web-edge" :data-phase="webUseActivity" aria-hidden="true" />
    <div v-if="showEdge && agentEntry" :key="agentEntry.key" class="agent-web-entry"
      :style="position(agentEntry)" aria-hidden="true" />
    <div v-if="showEdge && agentClick" :key="agentClick.key" class="agent-web-click"
      :style="position(agentClick)" aria-hidden="true" />
    <div v-if="showEdge && cursor" class="agent-web-cursor" :class="{ resting: !pointing }"
      :data-aiming="agentAim ? '' : undefined" :style="position(cursor)" aria-hidden="true">
      <span class="agent-web-cursor-tip" />
    </div>
    <div v-if="webUseRunId" class="agent-web-status" aria-label="网页操作状态">
      <span class="agent-web-dot" :class="{ paused: webUseActivity === 'paused' }" aria-hidden="true" />
      <span class="agent-web-message" role="status">{{ message }}</span>
      <button v-if="webUseActivity === 'paused'" type="button" @click="resumeWebUse">继续</button>
      <button v-else type="button" @click="pauseWebUse">接管</button>
      <button type="button" class="agent-web-end" @click="stopRun(webUseRunId)">结束</button>
      <span ref="agentCursorHome" class="agent-web-home" aria-hidden="true">
        <span v-if="showEdge && !cursor" class="agent-web-cursor resting" data-waiting>
          <span class="agent-web-cursor-tip" />
        </span>
      </span>
    </div>
  </Teleport>
</template>

<style scoped>
@property --anka-web-edge-angle {
  syntax: '<angle>';
  inherits: true;
  initial-value: 12deg;
}

.agent-web-edge {
  position: fixed; inset: 0; border-radius: 14px; pointer-events: none; z-index: 85;
  --edge-width: 3px;
  box-shadow: inset 0 0 0 var(--edge-width) #79aefa, inset 0 0 50px #799ffc80;
  opacity: .96; transition: opacity 420ms ease-in-out;
  --edge-depth: clamp(38px, 8.5vmin, 112px);
  --edge-colors: conic-gradient(from var(--anka-web-edge-angle, 12deg),
    #6ac9f7, #78aefa 18%, #9b8cf4 41%, #9a9ef7 69%, #7eb7fa 86%, #6ac9f7);
}
@supports (mask-composite: exclude) or (-webkit-mask-composite: xor) {
  .agent-web-edge {
    box-shadow: none;
    animation: agent-edge-flow 10s linear infinite;
  }
  .agent-web-edge::before, .agent-web-edge::after {
    content: ''; position: absolute; inset: 0; border-radius: inherit;
    background: var(--edge-colors);
  }
  .agent-web-edge::before {
    opacity: .82; padding: var(--edge-width);
    -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    -webkit-mask-composite: xor;
    mask-composite: exclude;
  }
  .agent-web-edge::after {
    opacity: .5;
    -webkit-mask:
      linear-gradient(#000, #0006 45%, transparent) top / 100% var(--edge-depth) no-repeat,
      linear-gradient(to top, #000, #0006 45%, transparent) bottom / 100% var(--edge-depth) no-repeat,
      linear-gradient(to right, #000, #0006 45%, transparent) left / var(--edge-depth) 100% no-repeat,
      linear-gradient(to left, #000, #0006 45%, transparent) right / var(--edge-depth) 100% no-repeat;
    mask:
      linear-gradient(#000, #0006 45%, transparent) top / 100% var(--edge-depth) no-repeat,
      linear-gradient(to top, #000, #0006 45%, transparent) bottom / 100% var(--edge-depth) no-repeat,
      linear-gradient(to right, #000, #0006 45%, transparent) left / var(--edge-depth) 100% no-repeat,
      linear-gradient(to left, #000, #0006 45%, transparent) right / var(--edge-depth) 100% no-repeat;
  }
}
.agent-web-edge[data-phase="observing"] { opacity: .72; }
.agent-web-edge[data-phase="waiting"] { opacity: .54; }
.agent-web-cursor, .agent-web-click, .agent-web-entry {
  position: fixed; top: 0; left: 0; width: 0; height: 0;
  pointer-events: none; z-index: 2147483646;
}
.agent-web-cursor { z-index: 2147483647; }
.agent-web-cursor.resting {
  opacity: .72;
}
.agent-web-cursor-tip {
  position: absolute; inset: 0 auto auto 0; width: 21px; height: 23px;
  filter: drop-shadow(0 0 3px #39caff) drop-shadow(0 0 8px #1984ff);
}
.agent-web-cursor-tip::before, .agent-web-cursor-tip::after {
  content: ''; position: absolute; inset: 0;
}
.agent-web-cursor-tip::before {
  background: #235ccb; clip-path: polygon(0 0, 100% 54%, 63% 62%, 45% 100%);
}
.agent-web-cursor-tip::after {
  background: #fff; clip-path: polygon(12% 11%, 84% 51%, 58% 56%, 46% 83%);
}
.agent-web-click::after {
  content: ''; position: absolute; inset: -12px; width: 24px; height: 24px;
  box-sizing: border-box; border: 2px solid #62c9ff; border-radius: 50%;
  box-shadow: 0 0 9px #268dff, inset 0 0 5px #268dff8c;
  animation: agent-click 340ms ease-out both;
}
.agent-web-entry::after {
  content: ''; position: absolute; inset: -15px auto auto -15px; width: 30px; height: 30px;
  border: 2px solid #70b5ff; border-radius: 9px;
  box-shadow: 0 0 10px #268dff;
  animation: agent-entry 380ms ease-out both;
}
.agent-web-status {
  position: fixed; z-index: 86; top: calc(env(safe-area-inset-top, 0px) + 9px);
  left: 50%; transform: translateX(-50%); max-width: calc(100vw - 24px);
  display: flex; align-items: center; gap: 7px; padding: 4px 7px 4px 11px;
  background: var(--bg-1); color: var(--text-0); border: 1px solid var(--line);
  border-radius: 999px; box-shadow: 0 4px 20px #26457723; font-size: 12px; pointer-events: none;
}
.agent-web-home { position: absolute; left: 50%; top: calc(100% + 6px); pointer-events: none; }
.agent-web-home .agent-web-cursor { position: absolute; opacity: .55; }
.agent-web-dot { width: 6px; height: 6px; flex: none; background: var(--primary); border-radius: 50%; }
.agent-web-dot.paused { background: var(--warn); }
.agent-web-message { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
button { color: var(--primary); padding: 4px 6px; cursor: pointer; pointer-events: auto; flex: none; }
.agent-web-end { color: var(--text-1); }
@keyframes agent-edge-flow { to { --anka-web-edge-angle: 372deg; } }
@keyframes agent-click {
  from { transform: scale(.6); opacity: 1; }
  to { transform: scale(1.9); opacity: 0; }
}
@keyframes agent-entry { 65% { opacity: 1; } to { opacity: 0; } }
@media (prefers-reduced-motion: reduce) {
  .agent-web-edge, .agent-web-click::after, .agent-web-entry::after { animation: none; }
  .agent-web-edge { transition: none; }
}
</style>
