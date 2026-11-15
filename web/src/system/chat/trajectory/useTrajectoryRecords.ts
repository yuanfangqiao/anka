/** 账本行的摊平 / 搜索 / 折叠（移植自 DSH `TrajectoryTable` 的纯函数部分）。 */

import { TEXT } from './labels'
import type { TableRecord, TrajectoryCell, TrajectoryTurn } from './types'

export function recordKey(cell: TrajectoryCell): string {
  return String(cell.index)
}

export function flattenRecords(turns: readonly TrajectoryTurn[]): TableRecord[] {
  return turns.flatMap((turn, section) => {
    let firstInSection = true
    const records = turn.groups.flatMap((group) => group.cells.map((cell, index) => {
      const turnStart = firstInSection && cell.kind !== 'system'
      if (turnStart) firstInSection = false
      return {
        turn: turn.turn,
        section,
        group: group.title,
        groupStart: index === 0,
        turnStart,
        turnEnd: false,
        cell,
      }
    }))
    const last = records[records.length - 1]
    if (last !== undefined) last.turnEnd = true
    return records
  })
}

export function searchMatches(
  turns: readonly TrajectoryTurn[],
  query: string,
): ReadonlySet<number> | null {
  const needle = query.trim().toLowerCase()
  if (!needle) return null
  const matches = new Set<number>()
  for (const turn of turns) {
    for (const group of turn.groups) {
      for (const cell of group.cells) {
        const haystack = [
          TEXT_KIND[cell.kind], cell.text, cell.toolName, cell.previewMarkdown,
          cell.inputDetail, cell.outputDetail, cell.thinkingDetail, cell.result,
        ].filter(Boolean).join('\n').toLowerCase()
        if (haystack.includes(needle)) matches.add(cell.index)
      }
    }
  }
  return matches
}

const TEXT_KIND = {
  system: TEXT.tabSystemPrompt,
  user: '用户',
  context: '上下文',
  message: '助手',
  tool: '工具',
} as const

export function filterRecords(
  records: readonly TableRecord[],
  matches: ReadonlySet<number>,
): TableRecord[] {
  const filtered = records
    .filter((record) => matches.has(record.cell.index))
    .map((record) => ({ ...record, groupStart: false, turnStart: false, turnEnd: false }))
  const startedSections = new Set<number>()
  for (const [index, record] of filtered.entries()) {
    const previous = filtered[index - 1]
    const next = filtered[index + 1]
    record.groupStart = previous === undefined
      || previous.section !== record.section
      || previous.group !== record.group
    record.turnStart = !startedSections.has(record.section) && record.cell.kind !== 'system'
    if (record.turnStart) startedSections.add(record.section)
    record.turnEnd = next === undefined || next.section !== record.section
  }
  return filtered
}

export function summarizeTurn(records: readonly TableRecord[]): string {
  const steps = new Set(records.map((record) => record.group)).size
  const toolCalls = records.filter((record) => record.cell.kind === 'tool').length
  return [TEXT.summarySteps(steps), TEXT.summaryToolCalls(toolCalls)].join(' · ')
}

export function collapseTurnRecords(
  records: readonly TableRecord[],
  collapsedTurns: ReadonlySet<number>,
): TableRecord[] {
  const byTurn = new Map<number, TableRecord[]>()
  for (const record of records) {
    const list = byTurn.get(record.turn) ?? []
    list.push(record)
    byTurn.set(record.turn, list)
  }
  return records.flatMap((record) => {
    if (!collapsedTurns.has(record.turn)) return [record]
    const turnRecords = byTurn.get(record.turn) ?? [record]
    if (record.cell.kind === 'system') return [record]
    const content = turnRecords.filter((candidate) => candidate.cell.kind !== 'system')
    if (content.length <= 1) return [record]
    if (record.cell.index !== content[0]?.cell.index) return []
    return [
      { ...record, turnEnd: false },
      {
        ...record,
        groupStart: false,
        turnStart: false,
        turnEnd: true,
        collapsedSummary: summarizeTurn(content.slice(1)),
        collapsedSummaryKind: 'turn' as const,
      },
    ]
  })
}

export function assistantToolCalls(
  records: readonly TableRecord[],
  assistantIndex: number,
): TableRecord[] {
  const at = records.findIndex((record) => record.cell.index === assistantIndex)
  if (at === -1 || records[at]?.cell.kind !== 'message') return []
  const calls: TableRecord[] = []
  for (let i = at + 1; i < records.length; i++) {
    const record = records[i]
    if (record === undefined || record.cell.kind !== 'tool') break
    calls.push(record)
  }
  return calls
}

export function summarizeCalls(records: readonly TableRecord[]): string {
  const names = [...new Set(records.map((record) => {
    const separator = record.cell.text.indexOf(' · ')
    return separator === -1 ? record.cell.text : record.cell.text.slice(0, separator)
  }).filter(Boolean))]
  const summary = TEXT.summaryToolCalls(records.length)
  return names.length > 0 ? `${summary} · ${names.join(', ')}` : summary
}

export function collapseCallRecords(
  records: readonly TableRecord[],
  collapsedIds: ReadonlySet<string>,
  kind: 'assistant' | 'tool',
): TableRecord[] {
  const out: TableRecord[] = []
  for (let i = 0; i < records.length; i++) {
    const record = records[i]
    if (record === undefined) continue
    out.push(record)
    if (
      record.collapsedSummary !== undefined
      || record.cell.kind !== (kind === 'assistant' ? 'message' : 'tool')
      || !collapsedIds.has(recordKey(record.cell))
    ) continue
    const calls: TableRecord[] = []
    for (let j = i + 1; j < records.length; j++) {
      const candidate = records[j]
      if (
        candidate === undefined
        || candidate.collapsedSummary !== undefined
        || candidate.cell.kind !== 'tool'
      ) break
      calls.push(candidate)
    }
    if (calls.length === 0) continue
    const last = calls[calls.length - 1]
    out[out.length - 1] = { ...record, turnEnd: false }
    out.push({
      ...record,
      groupStart: false,
      turnStart: false,
      turnEnd: last?.turnEnd ?? false,
      collapsedSummary: summarizeCalls(calls),
      collapsedSummaryKind: kind,
    })
    i += calls.length
  }
  return out
}

/** DSH 的行内展示文本：优先 previewMarkdown，其次 text。 */
export function displayText(cell: TrajectoryCell): string {
  if (cell.previewMarkdown !== undefined && cell.previewMarkdown !== null) {
    const preview = cell.previewMarkdown.replace(/\s+/g, ' ').trim()
    if (!cell.text) return preview
    return preview ? `${cell.text} · ${preview}` : cell.text
  }
  if (cell.text) return cell.text
  return ''
}

export function resultText(cell: TrajectoryCell): string | undefined {
  return cell.resultPreviewMarkdown ?? cell.result ?? undefined
}
