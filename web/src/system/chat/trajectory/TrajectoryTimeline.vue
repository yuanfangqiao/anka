<script setup lang="ts">
/** 轨迹时间概览：三泳道、拖选区间、滚轮缩放、右键平移（移植自 DSH TrajectoryTimeline）。 */
import { computed, onBeforeUnmount, ref } from 'vue'
import { TEXT } from './labels'
import {
  deriveTrajectoryTimeline,
  type TrajectoryTimeRange, type TrajectoryTimelineMode, type TrajectoryTimelineSpan,
} from './timeline'
import {
  boundaryStyle, buildTimelineDetails, centeredRange, clampFraction, fractionRange,
  orderedRange, selectionProjection, spanSelected, spanStyle, spanTitle, spanTtft,
  timelineDomain, turnBoundariesIn, visibleSpansIn,
} from './timeline-view'
import type { TrajectoryTurn } from './types'

const props = defineProps<{
  turns: readonly TrajectoryTurn[]
  mode: TrajectoryTimelineMode
  range: TrajectoryTimeRange | null
  selectedIndex: number | null
  searchMatchIndexes: ReadonlySet<number> | null
}>()

const emit = defineEmits<{
  'update:range': [range: TrajectoryTimeRange | null]
  select: [index: number]
  focus: [index: number]
}>()

const MINIMUM_DRAG_PX = 3
const MINIMUM_ZOOM_OPERATIONS = 4
const EDGE_PAN_ZONE_FRACTION = 0.08
const EDGE_PAN_STEP_FRACTION = 0.025
const MAXIMUM_EDGE_PAN_PX = 32

const trackEl = ref<HTMLElement>()
const draft = ref<TrajectoryTimeRange | null>(null)
const hover = ref<{ fraction: number; recordIndex: number | null } | null>(null)
const viewport = ref<TrajectoryTimeRange | null>(null)
const animateViewport = ref(false)
const panning = ref(false)
const tip = ref<string | null>(null)
let tipTimer: number | undefined

const model = computed(() => deriveTrajectoryTimeline(props.turns, props.mode))
const details = computed(() => buildTimelineDetails(props.turns))
const domain = computed(() => timelineDomain(model.value, viewport.value))
const turnBoundaries = computed(() => turnBoundariesIn(
  model.value, domain.value.domainStart, domain.value.domainDuration))
const visibleSpans = computed(() => visibleSpansIn(
  model.value, props.selectedIndex, domain.value.domainStart, domain.value.domainDuration))

const visibleRange = computed(() => {
  if (!model.value) return null
  const source = draft.value ?? props.range
  if (!source) return null
  return fractionRange(source, domain.value.domainStart, domain.value.domainDuration, model.value.start, model.value.end)
})

function fractionAt(event: PointerEvent): number {
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  return clampFraction((event.clientX - rect.left) / Math.max(1, rect.width))
}
function recordIndexAt(event: PointerEvent): number | null {
  const el = event.target instanceof HTMLElement ? event.target.closest<HTMLElement>('[data-timeline-record-index]') : null
  const value = el?.dataset.timelineRecordIndex
  if (value === undefined) return null
  const index = Number(value)
  return Number.isFinite(index) ? index : null
}

const drag = ref<{ pointerId: number; anchorTime: number; anchorClientX: number; recordIndex: number | null } | null>(null)
const pan = ref<{ pointerId: number; anchorClientX: number; anchorStart: number; moved: boolean; pannable: boolean } | null>(null)

function onWheel(event: WheelEvent) {
  event.preventDefault()
  if (!model.value || !trackEl.value) return
  animateViewport.value = false
  const rect = trackEl.value.getBoundingClientRect()
  const anchor = clampFraction((event.clientX - rect.left) / Math.max(1, rect.width))
  const minimum = props.mode === 'sequence' ? MINIMUM_ZOOM_OPERATIONS : 20
  const nextDuration = Math.min(domain.value.fullDuration,
    Math.max(Math.min(minimum, domain.value.fullDuration), domain.value.domainDuration * Math.exp(event.deltaY * 0.0015)))
  if (nextDuration >= domain.value.fullDuration * 0.999) { viewport.value = null; return }
  const anchorTime = domain.value.domainStart + anchor * domain.value.domainDuration
  const nextStart = Math.min(Math.max(anchorTime - anchor * nextDuration, model.value.start),
    model.value.end - nextDuration)
  viewport.value = { start: nextStart, end: nextStart + nextDuration }
}

function onPointerDown(event: PointerEvent) {
  if (!model.value) return
  if (event.button === 2) {
    pan.value = { anchorClientX: event.clientX, anchorStart: domain.value.domainStart,
      moved: false, pannable: viewport.value !== null, pointerId: event.pointerId }
    if (viewport.value !== null) animateViewport.value = false
    panning.value = true
    ;(event.currentTarget as HTMLElement).setPointerCapture?.(event.pointerId)
    return
  }
  if (event.button !== 0) return
  const fraction = fractionAt(event)
  const anchorTime = domain.value.domainStart + fraction * domain.value.domainDuration
  drag.value = { pointerId: event.pointerId, anchorTime,
    anchorClientX: event.clientX, recordIndex: recordIndexAt(event) }
  hover.value = { fraction, recordIndex: recordIndexAt(event) }
  ;(event.currentTarget as HTMLElement).setPointerCapture?.(event.pointerId)
  draft.value = { start: anchorTime, end: anchorTime }
}

function onPointerMove(event: PointerEvent) {
  if (!model.value) return
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  const fraction = clampFraction((event.clientX - rect.left) / Math.max(1, rect.width))
  hover.value = { fraction, recordIndex: recordIndexAt(event) }
  if (pan.value && pan.value.pointerId === event.pointerId) {
    if (Math.abs(event.clientX - pan.value.anchorClientX) >= MINIMUM_DRAG_PX) pan.value.moved = true
    if (!pan.value.pannable) return
    const delta = (event.clientX - pan.value.anchorClientX) / Math.max(1, rect.width)
    const start = Math.min(Math.max(pan.value.anchorStart - delta * domain.value.domainDuration, model.value.start),
      model.value.end - domain.value.domainDuration)
    viewport.value = { start, end: start + domain.value.domainDuration }
    return
  }
  const active = drag.value
  if (!active || active.pointerId !== event.pointerId) return
  let nextStart = domain.value.domainStart
  if (viewport.value !== null) {
    const localX = event.clientX - rect.left
    const edge = Math.min(MAXIMUM_EDGE_PAN_PX, Math.max(1, rect.width * EDGE_PAN_ZONE_FRACTION))
    const direction = localX < edge ? -1 : localX > rect.width - edge ? 1 : 0
    if (direction !== 0) {
      const distance = direction < 0 ? edge - localX : localX - (rect.width - edge)
      const strength = clampFraction(distance / edge)
      const desired = domain.value.domainStart + direction * domain.value.domainDuration * EDGE_PAN_STEP_FRACTION * Math.max(0.2, strength)
      nextStart = Math.min(Math.max(desired, model.value.start), model.value.end - domain.value.domainDuration)
      if (nextStart !== domain.value.domainStart) {
        animateViewport.value = false
        viewport.value = { start: nextStart, end: nextStart + domain.value.domainDuration }
      }
    }
  }
  const pointTime = nextStart + fraction * domain.value.domainDuration
  draft.value = orderedRange(active.anchorTime, pointTime)
}

function onPointerEnd(event: PointerEvent) {
  if (!model.value) return
  if (pan.value && pan.value.pointerId === event.pointerId) {
    const moved = pan.value.moved || Math.abs(event.clientX - pan.value.anchorClientX) >= MINIMUM_DRAG_PX
    pan.value = null
    panning.value = false
    if (!moved) emit('update:range', null)
    return
  }
  const active = drag.value
  if (!active || active.pointerId !== event.pointerId) return
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  const pointTime = domain.value.domainStart
    + clampFraction((event.clientX - rect.left) / Math.max(1, rect.width)) * domain.value.domainDuration
  const selected = orderedRange(active.anchorTime, pointTime)
  drag.value = null
  draft.value = null
  const click = Math.abs(event.clientX - active.anchorClientX) < MINIMUM_DRAG_PX
  const span = click && active.recordIndex !== null
    ? model.value.spans.find((candidate) => candidate.index === active.recordIndex)
    : undefined
  if (span) { emit('update:range', null); emit('select', span.index); return }
  const minimum = Math.min(domain.value.domainDuration, domain.value.fullDuration / model.value.spans.length)
  if (selected.end - selected.start < minimum) {
    const centered = centeredRange(click ? selected.start : (selected.start + selected.end) / 2,
      minimum, model.value.start, model.value.end)
    emit('update:range', centered)
    if (click) {
      const nearest = model.value.spans.reduce((candidate, current) => {
        const distance = (spanValue: TrajectoryTimelineSpan) => pointTime < spanValue.start
          ? spanValue.start - pointTime : pointTime > spanValue.end ? pointTime - spanValue.end : 0
        return distance(current) < distance(candidate) ? current : candidate
      })
      emit('focus', nearest.index)
    }
    return
  }
  emit('update:range', selected)
}

function onPointerCancel() {
  drag.value = null
  pan.value = null
  draft.value = null
  hover.value = null
  panning.value = false
}

function onKeyDown(event: KeyboardEvent) {
  if (event.key !== 'Escape' || props.range === null) return
  event.preventDefault()
  emit('update:range', null)
}

function spanEnter(span: TrajectoryTimelineSpan) {
  window.clearTimeout(tipTimer)
  tipTimer = window.setTimeout(() => { tip.value = spanTitle(details.value, span) }, 500)
}
function spanLeave() {
  window.clearTimeout(tipTimer)
  tip.value = null
}

onBeforeUnmount(() => window.clearTimeout(tipTimer))
</script>

<template>
  <section class="traj-timeline" :aria-label="TEXT.timelineAria">
    <div class="traj-timeline-plot">
      <div class="traj-timeline-labels" aria-hidden="true">
        <span>{{ TEXT.columnInput }}</span>
        <span>{{ TEXT.columnModel }}</span>
        <span>{{ TEXT.columnTools }}</span>
      </div>
      <div
        ref="trackEl"
        class="traj-timeline-track"
        :data-panning="panning || undefined"
        tabindex="0"
        :aria-label="TEXT.timelineAria"
        @wheel="onWheel"
        @keydown="onKeyDown"
        @pointerdown="onPointerDown"
        @pointermove="onPointerMove"
        @pointerup="onPointerEnd"
        @pointercancel="onPointerCancel"
        @pointerleave="onPointerLeave"
        @dblclick.prevent="emit('update:range', null)"
        @contextmenu.prevent
      >
        <span v-if="model === null" class="traj-timeline-empty">{{ TEXT.noTiming }}</span>
        <template v-else>
          <span
            v-if="hover && hover.recordIndex === null && draft === null"
            class="traj-timeline-hover-line"
            :style="{ '--traj-hover-left': `${hover.fraction * 100}%` }"
            aria-hidden="true"
          />
          <template v-if="visibleRange">
            <span
              class="traj-timeline-selection"
              :data-dragging="draft === null ? undefined : 'true'"
              :style="selectionProjection(model, domain, visibleRange)"
              aria-hidden="true"
            />
            <span
              class="traj-timeline-selection-edges"
              :data-dragging="draft === null ? undefined : 'true'"
              :style="selectionProjection(model, domain, visibleRange)"
              aria-hidden="true"
            />
          </template>
          <div class="traj-timeline-boundaries" :data-animate-viewport="animateViewport || undefined"
               :style="domain.projectedStyle" aria-hidden="true">
            <span
              v-for="boundary in turnBoundaries"
              :key="boundary.turn"
              class="traj-timeline-turn-boundary"
              :data-turn="boundary.turn"
              :style="boundaryStyle(model, boundary.time)"
            />
          </div>
          <div class="traj-timeline-lanes" :data-animate-viewport="animateViewport || undefined" :style="domain.projectedStyle">
            <span
              v-for="span in visibleSpans"
              :key="span.index"
              class="traj-timeline-span"
              :data-timeline-span="span.kind"
              :data-timeline-record-index="span.index"
              :data-error="span.isError || undefined"
              :data-current="span.index === selectedIndex || undefined"
              :data-hovered="hover?.recordIndex === span.index || undefined"
              :data-search-match="searchMatchIndexes === null ? undefined
                : searchMatchIndexes.has(span.index) ? 'true' : 'false'"
              :data-selected="range === null ? undefined : spanSelected(range, span) ? 'true' : 'false'"
              :data-assistant-timing="spanTtft(details, span) === null ? undefined : 'true'"
              :style="{ ...spanStyle(model, span), ...(spanTtft(details, span) === null ? {} : {
                '--traj-assistant-ttft': `${(spanTtft(details, span) ?? 0) * 100}%` }) }"
              @pointerenter="spanEnter(span)"
              @pointerleave="spanLeave"
            />
          </div>
        </template>
      </div>
    </div>
    <div v-if="tip" class="traj-timeline-tip" role="tooltip">{{ tip }}</div>
  </section>
</template>

<style src="./trajectory-timeline.css"></style>
