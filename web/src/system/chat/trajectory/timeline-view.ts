/** 时间概览的纯计算：详情、定义域、投影区间与 span 样式（DSH timeline 移植）。 */

import { KIND_LABEL } from './labels'
import {
  formatTimelineOffset,
  type TrajectoryTimelineModel, type TrajectoryTimelineSpan, type TrajectoryTimeRange,
} from './timeline'
import type { TrajectoryTurn } from './types'

export interface TimelineDetail {
  durationMs?: number
  startedAt?: number
  ttftMs?: number
  decodingMs?: number
}

export function buildTimelineDetails(turns: readonly TrajectoryTurn[]): Map<number, TimelineDetail> {
  const map = new Map<number, TimelineDetail>()
  for (const turn of turns) for (const group of turn.groups) for (const cell of group.cells) {
    const metrics = cell.assistantMetrics
    map.set(cell.index, {
      ...(cell.timeSeconds === null ? {} : { durationMs: Math.max(0, cell.timeSeconds * 1000) }),
      startedAt: cell.startedAt,
      ...(metrics?.firstTokenTime !== null && metrics?.firstTokenTime !== undefined
        && metrics.completedTime !== null && metrics.completedTime !== undefined
        ? {
          ttftMs: metrics.firstTokenTime - metrics.stepStartTime,
          decodingMs: metrics.completedTime - metrics.firstTokenTime,
        }
        : {}),
    })
  }
  return map
}

export function clampFraction(value: number): number {
  return Math.min(1, Math.max(0, value))
}

export function orderedRange(a: number, b: number): TrajectoryTimeRange {
  return a <= b ? { start: a, end: b } : { start: b, end: a }
}

export function centeredRange(
  center: number, width: number, minimum: number, maximum: number,
): TrajectoryTimeRange {
  const clamped = Math.min(maximum - minimum, Math.max(0, width))
  const start = Math.min(Math.max(center - clamped / 2, minimum), maximum - clamped)
  return { start, end: start + clamped }
}

export function fractionRange(
  range: TrajectoryTimeRange, start: number, duration: number,
  minimum: number, maximum: number,
) {
  const bounded = orderedRange(
    Math.min(maximum, Math.max(minimum, range.start)),
    Math.min(maximum, Math.max(minimum, range.end)),
  )
  return {
    start: (bounded.start - start) / duration,
    end: (bounded.end - start) / duration,
  }
}

export interface TimelineDomain {
  fullDuration: number
  viewportDuration: number
  domainStart: number
  domainDuration: number
  projectedStyle: Record<string, string>
}

export function timelineDomain(
  model: TrajectoryTimelineModel | null,
  viewport: TrajectoryTimeRange | null,
): TimelineDomain {
  const fullDuration = Math.max(1, (model?.end ?? 0) - (model?.start ?? 0))
  const viewportDuration = Math.min(fullDuration,
    Math.max(1, (viewport?.end ?? 0) - (viewport?.start ?? 0)))
  const baseStart = model?.start ?? 0
  const domainStart = model === null ? 0
    : viewport === null ? model.start
      : Math.min(Math.max(viewport.start, model.start), model.end - viewportDuration)
  return {
    fullDuration,
    viewportDuration,
    domainStart,
    domainDuration: viewport === null ? fullDuration : viewportDuration,
    projectedStyle: model === null ? {} : {
      '--traj-domain-left': `${-(domainStart - model.start) / (viewport === null ? fullDuration : viewportDuration) * 100}%`,
      '--traj-domain-width': `${fullDuration / (viewport === null ? fullDuration : viewportDuration) * 100}%`,
    },
  }
}

export function turnBoundariesIn(
  model: TrajectoryTimelineModel | null, domainStart: number, domainDuration: number,
) {
  if (model === null) return []
  return model.turnBoundaries.filter((item) => item.time > model.start
    && item.time >= domainStart && item.time <= domainStart + domainDuration)
}

export function visibleSpansIn(
  model: TrajectoryTimelineModel | null, selectedIndex: number | null,
  domainStart: number, domainDuration: number,
) {
  if (model === null) return []
  return model.spans.filter((item) => item.index === selectedIndex
    || (item.end >= domainStart && item.start <= domainStart + domainDuration))
}

export function boundaryStyle(model: TrajectoryTimelineModel | null, time: number): Record<string, string> {
  if (model === null) return {}
  return { '--traj-turn-left': `${(time - model.start) / Math.max(1, model.end - model.start) * 100}%` }
}

export function spanStyle(model: TrajectoryTimelineModel | null, span: TrajectoryTimelineSpan): Record<string, string> {
  if (model === null) return {}
  const full = Math.max(1, model.end - model.start)
  const width = (span.end - span.start) / full
  return {
    '--traj-span-left': `${(span.start - model.start) / full * 100}%`,
    '--traj-span-width': `${width * 100}%`,
    '--traj-span-lane': String(span.lane),
    '--traj-span-gap': `min(${width * 8}%, 1px)`,
  }
}

export function selectionProjection(
  model: TrajectoryTimelineModel | null, domain: TimelineDomain,
  visible: { start: number; end: number } | null,
): Record<string, string> {
  if (model === null || visible === null) return {}
  const scale = domain.fullDuration / domain.domainDuration
  const offset = -(domain.domainStart - model.start) / domain.domainDuration
  return {
    '--traj-selection-left': `${(offset + visible.start * scale) * 100}%`,
    '--traj-selection-width': `${(visible.end - visible.start) * scale * 100}%`,
  }
}

export function spanTtft(details: Map<number, TimelineDetail>, span: TrajectoryTimelineSpan): number | null {
  const detail = details.get(span.index)
  if (detail?.ttftMs === undefined || detail.decodingMs === undefined) return null
  const total = detail.ttftMs + detail.decodingMs
  return total <= 0 ? null : detail.ttftMs / total
}

export function spanSelected(range: TrajectoryTimeRange | null, span: TrajectoryTimelineSpan): boolean {
  return range !== null && span.start <= range.end && span.end >= range.start
}

export function formatTimelineTime(ts: number): string {
  const date = new Date(ts)
  const clock = date.toLocaleTimeString(undefined, {
    hour: '2-digit', minute: '2-digit', second: '2-digit',
  })
  return `${clock}.${String(date.getMilliseconds()).padStart(3, '0')}`
}

export function spanTitle(details: Map<number, TimelineDetail>, span: TrajectoryTimelineSpan): string {
  const detail = details.get(span.index)
  const heading = KIND_LABEL[span.kind]
  const duration = detail?.durationMs === undefined ? null : `总时长 ${formatTimelineOffset(detail.durationMs)}`
  const range = detail?.startedAt === undefined ? null
    : detail.durationMs === undefined ? `开始 ${formatTimelineTime(detail.startedAt)}`
      : `${formatTimelineTime(detail.startedAt)} → ${formatTimelineTime(detail.startedAt + detail.durationMs)}`
  const segments = detail?.ttftMs === undefined || detail.decodingMs === undefined ? null
    : `首 token ${formatTimelineOffset(detail.ttftMs)} · 生成 ${formatTimelineOffset(detail.decodingMs)}`
  return [heading, range, [duration, segments].filter(Boolean).join(' · ')].filter(Boolean).join('\n')
}
