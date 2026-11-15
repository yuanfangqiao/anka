/** 操作序列 / 真实耗时投影（移植自 DSH `client-ui-trajectory/src/client/timeline.ts`）。 */

import type { TrajectoryCell, TrajectoryCellKind, TrajectoryTurn } from './types'

export type TrajectoryTimelineMode = 'sequence' | 'duration' | 'time' | 'actual'

export interface TrajectoryTimeRange {
  start: number
  end: number
}

export interface TrajectoryTimelineSpan extends TrajectoryTimeRange {
  index: number
  isError: boolean
  kind: TrajectoryCellKind
  label: string
  lane: number
}

export interface TrajectoryTimelineTurnBoundary {
  turn: number
  time: number
}

export interface TrajectoryTimelineModel extends TrajectoryTimeRange {
  spans: TrajectoryTimelineSpan[]
  turnBoundaries: TrajectoryTimelineTurnBoundary[]
}

export function formatDurationMillis(milliseconds: number | null): string {
  if (milliseconds === null || !Number.isFinite(milliseconds)) return '—'
  return `${Math.round(milliseconds).toLocaleString('zh-CN')} 毫秒`
}

export function formatTimelineOffset(milliseconds: number): string {
  return formatDurationMillis(milliseconds)
}

function laneFor(kind: TrajectoryCellKind): number {
  if (kind === 'tool') return 2
  if (kind === 'message') return 1
  return 0
}

function finite(value: number | null | undefined): value is number {
  return value !== null && value !== undefined && Number.isFinite(value)
}

function cellRange(cell: TrajectoryCell): TrajectoryTimeRange | null {
  if (!finite(cell.startedAt)) return null
  const durationMs = finite(cell.timeSeconds) ? Math.max(0, cell.timeSeconds * 1000) : 0
  return { start: cell.startedAt, end: cell.startedAt + durationMs }
}

function cellsOf(turn: TrajectoryTurn): TrajectoryCell[] {
  return turn.groups.flatMap((group) => group.cells)
}

/** 每个可见记录投影到固定的三条泳道。 */
export function deriveTrajectoryTimeline(
  turns: readonly TrajectoryTurn[],
  mode: TrajectoryTimelineMode = 'sequence',
): TrajectoryTimelineModel | null {
  if (mode !== 'sequence') {
    return deriveTimedTimeline(turns, mode === 'duration' || mode === 'actual', mode === 'duration')
  }
  const spans: TrajectoryTimelineSpan[] = []
  const turnBoundaries: TrajectoryTimelineTurnBoundary[] = []
  for (const turn of turns) {
    const cells = cellsOf(turn)
    if (cells.length === 0) continue
    turnBoundaries.push({ turn: turn.turn, time: spans.length })
    spans.push(...cells.map((cell, offset): TrajectoryTimelineSpan => ({
      start: spans.length + offset,
      end: spans.length + offset + 1,
      index: cell.index,
      isError: cell.isError,
      kind: cell.kind,
      label: cell.text,
      lane: laneFor(cell.kind),
    })))
  }
  if (spans.length === 0) return null
  return { start: 0, end: spans.length, spans, turnBoundaries }
}

function deriveTimedTimeline(
  turns: readonly TrajectoryTurn[],
  actualDuration: boolean,
  compressIdle: boolean,
): TrajectoryTimelineModel | null {
  const timedTurns = turns.flatMap((turn) => {
    const rawSpans = cellsOf(turn).flatMap((cell): TrajectoryTimelineSpan[] => {
      const range = cellRange(cell)
      return range === null ? [] : [{
        ...range,
        index: cell.index,
        isError: cell.isError,
        kind: cell.kind,
        label: cell.text,
        lane: laneFor(cell.kind),
      }]
    })
    return rawSpans.length === 0 ? [] : [{ turn: turn.turn, rawSpans }]
  })
  const rawSpans = timedTurns.flatMap((turn) => turn.rawSpans)
  if (rawSpans.length === 0) return null

  const removedIdleBySpan = new Map<TrajectoryTimelineSpan, number>()
  let removedIdle = 0
  let coveredUntil: number | null = null
  for (const span of [...rawSpans].sort((a, b) => a.start - b.start || a.end - b.end)) {
    if (compressIdle && coveredUntil !== null && span.start > coveredUntil) {
      removedIdle += span.start - coveredUntil
    }
    removedIdleBySpan.set(span, removedIdle)
    coveredUntil = coveredUntil === null ? span.end : Math.max(coveredUntil, span.end)
  }

  const spans: TrajectoryTimelineSpan[] = []
  const turnBoundaries: TrajectoryTimelineTurnBoundary[] = []
  for (const turn of timedTurns) {
    const projected = turn.rawSpans.map((span): TrajectoryTimelineSpan => {
      const offset = removedIdleBySpan.get(span) ?? 0
      return {
        ...span,
        start: span.start - offset,
        end: (actualDuration ? span.end : span.start) - offset,
      }
    })
    spans.push(...projected)
    turnBoundaries.push({
      turn: turn.turn,
      time: Math.min(...projected.map((span) => span.start)),
    })
  }
  return {
    start: Math.min(...spans.map((span) => span.start)),
    end: Math.max(...spans.map((span) => span.end)),
    spans,
    turnBoundaries,
  }
}

/** 选中区间内任意时刻处于活动的记录。 */
export function trajectoryTimelineFocusIndexes(
  turns: readonly TrajectoryTurn[],
  range: TrajectoryTimeRange,
  mode: TrajectoryTimelineMode = 'sequence',
): ReadonlySet<number> {
  const model = deriveTrajectoryTimeline(turns, mode)
  return new Set(
    (model?.spans ?? [])
      .filter((span) => span.start <= range.end && span.end >= range.start)
      .map((span) => span.index),
  )
}
