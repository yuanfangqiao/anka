/** Trajectory 视图的数据形态（与 server/app/trajectory.py 投影一一对应）。 */

export type TrajectoryCellKind = 'system' | 'user' | 'context' | 'message' | 'tool'

export type TrajectoryRecordState = 'complete' | 'running' | 'error'

export interface TrajectoryAttachment {
  id: string
  mime: string
  ext?: string
  bytes: number
  width?: number | null
  height?: number | null
  name: string
  url: string
  source?: string
}

export interface TrajectoryAssistantMetrics {
  stepStartTime: number
  firstTokenTime: number | null
  completedTime: number | null
  timingRecorded: boolean
}

export interface TrajectoryCell {
  index: number
  kind: TrajectoryCellKind
  startedAt: number
  timeSeconds: number | null
  text: string
  isError: boolean
  status: 'running' | 'done' | 'error'
  pointerSource?: 'click' | 'command_entry' | 'app_entry' | 'navigation' | 'none'
  toolName?: string | null
  callId?: string | null
  previewMarkdown?: string | null
  inputDetail?: string | null
  outputDetail?: string | null
  thinkingDetail?: string | null
  result?: string | null
  resultPreviewMarkdown?: string | null
  messageSource?: unknown
  assistantMetrics?: TrajectoryAssistantMetrics | null
  images?: string[]
  attachments?: TrajectoryAttachment[]
  raw?: unknown
  line?: number
}

export interface TrajectoryGroup {
  title: string
  startedAt: number
  timeSeconds: number | null
  request_line?: number
  response_line?: number
  request_model?: string
  request_messages?: number
  request_images?: number
  response_ttft_ms?: number
  cells: TrajectoryCell[]
}

export interface TrajectoryTurn {
  turn: number
  groups: TrajectoryGroup[]
}

export interface TrajectoryStats {
  turns: number
  steps: number
  tools: number
  duration_ms: number
  model_ms: number
}

export interface TrajectoryRawEvent {
  index: number
  event: Record<string, unknown>
}

export interface TrajectoryPayload {
  session_id: string
  title: string
  model: string
  started_at: number
  ended_at: number
  stats: TrajectoryStats
  turns: TrajectoryTurn[]
}

/** 摊平后的账本行（轮次 / 步骤边界都挂在这里）。 */
export interface TableRecord {
  turn: number
  section: number
  group: string
  groupStart: boolean
  turnStart: boolean
  turnEnd: boolean
  cell: TrajectoryCell
  collapsedSummary?: string
  collapsedSummaryKind?: 'turn' | 'assistant' | 'tool'
}
