"""Join tool receipts to their originating call, including older request-only receipts."""
from app import trajectory_format as fmt


def result_candidates(pending, current_cells, event):
    call_id = event.get('call_id')
    if call_id:
        return [cell for cell in reversed(pending) if cell['callId'] == call_id][:1]
    # Old executors logged name and arguments only. Never carry a guess across decisions.
    return [cell for cell in current_cells if '_response_ts' in cell
            and cell['toolName'] == event.get('tool')
            and ('args' not in event or cell['raw']['args'] == event['args'])]


def complete(pending, cell, result, ts, line, free_at=None):
    pending.remove(cell)
    begin = cell.pop('_response_ts')
    begin = max(begin, free_at or begin)
    text = fmt.clip(result)[0]
    error = fmt.is_error(result)
    cell.update(startedAt=fmt.ms(begin), timeSeconds=round(max(0, ts - begin), 3),
                outputDetail=text, result=fmt.preview(text, 160), resultPreviewMarkdown=fmt.preview(text, 160),
                isError=error, status='error' if error else 'done', line=line,
                raw={**cell['raw'], 'event': 'tool_result', 'call_id': cell['callId'], 'result': text})


def recover_from_request(pending, current_cells, messages, ts, line):
    """Older pre-dispatch rejections only appeared in the next request's tool messages."""
    unresolved = [cell for cell in current_cells if '_response_ts' in cell]
    if not unresolved:
        return
    history = fmt.strip_context(messages)
    first = len(history)
    while first and history[first - 1].get('role') == 'tool':
        first -= 1
    # Some older providers didn't supply IDs. AgentLoop added them in the follow-up.
    calls = (history[first - 1].get('tool_calls') or []) if first else []
    cells = [cell for cell in current_cells if cell['kind'] == 'tool']
    if len(calls) == len(cells):
        for cell, call in zip(cells, calls):
            if not cell['callId'] and call.get('function', {}).get('name') == cell['toolName']:
                cell['callId'] = call.get('id')
    by_id = {cell['callId']: cell for cell in unresolved if cell['callId']}
    for receipt in history[first:]:
        cell = by_id.pop(receipt.get('tool_call_id'), None)
        if cell is not None:
            complete(pending, cell, receipt.get('content'), ts, line)
