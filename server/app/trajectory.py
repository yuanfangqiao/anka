"""会话轨迹只读投影（对齐 DSH `client-ui-trajectory`）。

日志 → turns → groups（第 N 步）→ cells（系统 / 用户 / 上下文 / 助手 / 工具）；
不参与模型上下文，不改写日志。不可得的数据（token 用量、compaction、子调用）
显示为「未报告 / 不可用」，不虚构。
"""

from collections import deque

from app import attachments, trajectory_format as fmt, trajectory_store as store
from app.plugins import session_log

STOPPED_TEXTS = {'[已终止]'}


def build(session_id: str) -> dict | None:
    """把会话日志投影成 DSH 形态的轨迹；日志为空时返回 None。"""
    raw = session_log.read_events(session_id)
    if not raw:
        return None
    has_trace = any(str(event.get('event', '')).startswith('trace/') for event in raw)

    turns: list[dict] = []
    pending: deque[dict] = []
    index = 0
    turn_no = 0
    step_no = 0
    users_seen = 0
    first_request = True
    model = ''
    started: float | None = None
    ended: float | None = None
    title = '新会话'
    group: dict | None = None
    tool_free_at: float | None = None
    response_ts: float | None = None

    def add_cell(kind: str, ts: float, **fields) -> dict:
        nonlocal index
        cell = {
            'index': index,
            'kind': kind,
            'startedAt': fmt.ms(ts),
            'timeSeconds': 0,
            'text': '',
            'isError': False,
            'status': 'done',
            'toolName': None,
            'callId': None,
            'previewMarkdown': None,
            'inputDetail': None,
            'outputDetail': None,
            'thinkingDetail': None,
            'result': None,
            'resultPreviewMarkdown': None,
            'messageSource': None,
            'assistantMetrics': None,
            'images': [],
            'attachments': [],
            'raw': None,
            'line': 0,
            **fields,
        }
        assert group is not None
        group['cells'].append(cell)
        index += 1
        return cell

    trace_user_counts: set[int] = set()
    trace_messages: list = []
    skip_synthetic_turn = False
    for line, ev in enumerate(raw, 1):
        kind = ev.get('event')
        is_trace = isinstance(kind, str) and kind.startswith('trace/')
        if is_trace:
            kind = kind[len('trace/'):]
        synthetic = bool(ev.get('synthetic')) or (
            has_trace and not is_trace and kind in ('request', 'response'))
        if synthetic and kind == 'request':
            if len(fmt.real_user_messages(ev.get('messages') or [])) in trace_user_counts:
                skip_synthetic_turn = True
                continue
            skip_synthetic_turn = False
        elif synthetic and kind == 'response':
            if skip_synthetic_turn:
                skip_synthetic_turn = False
                continue
        ts = float(ev.get('ts') or 0)
        if started is None:
            started = ts
        ended = ts

        if kind == 'session/start':
            model = ev.get('model') or model
            continue

        if kind == 'request':
            messages = store.request_messages(ev, trace_messages)
            user_messages = fmt.real_user_messages(messages)
            if is_trace:
                trace_user_counts.add(len(user_messages))
                trace_messages = fmt.strip_context(messages)
            model = ev.get('model') or model
            new_turn = len(user_messages) > users_seen
            if new_turn:
                users_seen = len(user_messages)
                turn_no = users_seen
                step_no = 0
                turns.append({'turn': turn_no, 'groups': []})
            step_no += 1
            group = {'title': f'第 {step_no} 步', 'startedAt': fmt.ms(ts),
                     'timeSeconds': None, 'request_line': line,
                     'request_model': model, 'request_messages': len(messages),
                     'request_images': 0, 'cells': []}
            turns[-1]['groups'].append(group)
            tool_free_at = None

            if first_request:
                for message in messages:
                    if message.get('role') != 'system':
                        continue
                    text, _ = fmt.split_content(message.get('content'))
                    if text:
                        add_cell('system', ts, text='初始系统提示词', inputDetail=text,
                                 messageSource={'kind': 'system'},
                                 raw=fmt.safe_message(message), line=line)
                first_request = False

            if new_turn and user_messages:
                last_user = user_messages[-1]
                text, _ = fmt.split_content(last_user.get('content'))
                user_meta = attachments.collect_attachments(last_user.get('content'))
                user_images = [item['url'] for item in user_meta]
                if title == '新会话' and text:
                    title = fmt.preview(text, 24)
                group['request_images'] += len(user_images)
                add_cell('user', ts, text=f'图片 x{len(user_images)}' if user_images else '',
                         previewMarkdown=text or None, inputDetail=text,
                         images=user_images, attachments=user_meta,
                         messageSource={'kind': 'user'},
                         raw=fmt.safe_message(last_user), line=line)

            for context in fmt.context_messages(messages):
                context_text, _ = fmt.split_content(context.get('content'))
                context_meta = attachments.collect_attachments(context.get('content'))
                context_images = [item['url'] for item in context_meta]
                group['request_images'] += len(context_images)
                add_cell('context', ts,
                         text='观察图' if context_images else '上下文',
                         previewMarkdown=context_text or None,
                         inputDetail=context_text,
                         images=context_images, attachments=context_meta,
                         messageSource={'kind': 'context'},
                         raw=fmt.safe_message(context), line=line)
            continue

        if kind == 'response':
            response_ts = ts
            if group is not None:
                group['timeSeconds'] = round(max(0, ts - group['startedAt'] / 1000), 3)
                group['response_line'] = line
                group['response_ttft_ms'] = ev.get('ttft_ms')
            reasoning = ev.get('reasoning') or ''
            reply = ev.get('text') or ''
            stopped = reply.strip() in STOPPED_TEXTS
            output_text = fmt.clip(reply)[0]
            thinking_text = fmt.clip(reasoning)[0]
            preview_source = reply or reasoning
            tool_calls = ev.get('tool_calls') or []
            message_text = '' if (reply or reasoning) else ('（仅工具调用）' if tool_calls else '')
            ttft = ev.get('ttft_ms')
            started_at = group['startedAt'] if group is not None else fmt.ms(ts)
            add_cell(
                'message', ts,
                startedAt=started_at,
                timeSeconds=round(max(0, ts - started_at / 1000), 3),
                text=message_text,
                previewMarkdown=fmt.preview(preview_source) if preview_source else None,
                outputDetail=output_text if reply else None,
                thinkingDetail=thinking_text if reasoning else None,
                isError=stopped,
                status='error' if stopped else 'done',
                messageSource={'kind': 'assistant'},
                assistantMetrics={
                    'stepStartTime': started_at,
                    'firstTokenTime': started_at + int(ttft) if ttft is not None else None,
                    'completedTime': fmt.ms(ts),
                    'timingRecorded': ttft is not None,
                },
                raw={'event': 'response', 'text': output_text,
                     'reasoning': thinking_text, 'reasoning_ms': ev.get('reasoning_ms'),
                     'ttft_ms': ttft, 'tool_calls': [
                         {'tool': tc.get('tool'), 'args': tc.get('args'), 'id': tc.get('id')}
                         for tc in tool_calls]},
                line=line,
            )

            for call in tool_calls:
                args_text, _ = fmt.clip(call.get('args') or {}, 4000)
                cell = add_cell(
                    'tool', ts,
                    text=f'{call.get("tool") or "工具"} · {fmt.preview(args_text, 120)}',
                    toolName=call.get('tool'), callId=call.get('id'),
                    inputDetail=args_text, status='running',
                    messageSource={'kind': 'tool', 'name': call.get('tool')},
                    raw={'event': 'tool_call', 'tool': call.get('tool'),
                         'args': call.get('args')},
                    line=line,
                )
                cell['_response_ts'] = ts
                pending.append(cell)

            web_steps = ev.get('web_steps') or []
            if web_steps:
                total_ms = sum(int((s.get('trace') or {}).get('elapsed_ms') or 0)
                               for s in web_steps)
                cursor = ts - total_ms / 1000
                for step in web_steps:
                    elapsed = int((step.get('trace') or {}).get('elapsed_ms') or 0)
                    args_text, _ = fmt.clip(step.get('args') or {}, 4000)
                    result_text, _ = fmt.clip(step.get('result'))
                    add_cell(
                        'tool', cursor,
                        text=f'{step.get("name") or "网页操作"} · {fmt.brief_url(args_text)}',
                        timeSeconds=round(elapsed / 1000, 3),
                        toolName=step.get('name'),
                        inputDetail=args_text, outputDetail=result_text,
                        result=fmt.preview(result_text, 160),
                        resultPreviewMarkdown=fmt.preview(result_text, 160),
                        status='done', trace=step.get('trace'),
                        messageSource={'kind': 'tool', 'name': step.get('name')},
                        raw={'event': 'web_step', **step}, line=line,
                    )
                    cursor += elapsed / 1000
            continue

        if kind == 'tool_result':
            name = ev.get('tool')
            target = next((c for c in pending if c.get('toolName') == name), None)
            if target is None and pending:
                target = pending[0]
            result_text, _ = fmt.clip(ev.get('result'))
            if target is None:
                add_cell('tool', ts, text=name or '工具',
                         toolName=name, inputDetail=fmt.clip(ev.get('args') or {}, 4000)[0],
                         outputDetail=result_text, result=fmt.preview(result_text, 160),
                         isError=fmt.is_error(result_text),
                         status='error' if fmt.is_error(result_text) else 'done',
                         messageSource={'kind': 'tool', 'name': name},
                         raw={'event': 'tool_result', **ev}, line=line)
                continue
            pending.remove(target)
            begin = float(target.pop('_response_ts', ts))
            if tool_free_at is not None:
                begin = max(begin, tool_free_at)
            target['startedAt'] = fmt.ms(begin)
            target['timeSeconds'] = round(max(0, ts - begin), 3)
            target['outputDetail'] = result_text
            target['result'] = fmt.preview(result_text, 160)
            target['resultPreviewMarkdown'] = fmt.preview(result_text, 160)
            target['isError'] = fmt.is_error(result_text)
            target['status'] = 'error' if target['isError'] else 'done'
            target['line'] = line
            target['raw'] = {'event': 'tool_result', 'tool': name,
                             'args': ev.get('args'), 'result': result_text}
            tool_free_at = ts
            continue

    if started is None or not turns:
        return None

    # 收尾：仍在等待结果的工具标记 running；补齐 group 耗时
    for turn in turns:
        for group in turn['groups']:
            if group['timeSeconds'] is None:
                group['timeSeconds'] = 0
            for cell in group['cells']:
                if cell.get('_response_ts'):
                    cell.pop('_response_ts', None)
                    cell['status'] = 'running'

    groups = [g for turn in turns for g in turn['groups']]
    return {
        'session_id': session_id,
        'title': title,
        'model': model,
        'started_at': started,
        'ended_at': ended,
        'stats': {
            'turns': len(turns),
            'steps': len(groups),
            'tools': sum(1 for g in groups for c in g['cells'] if c['kind'] == 'tool'),
            'duration_ms': int(max(0, ended - started) * 1000),
            'model_ms': sum(int(c['assistantMetrics']['completedTime']
                                - c['assistantMetrics']['stepStartTime'])
                            for g in groups for c in g['cells']
                            if c.get('assistantMetrics')),
        },
        'turns': turns,
    }
