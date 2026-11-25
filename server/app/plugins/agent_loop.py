"""
插件：AgentLoop（Service 类 / Consumer）

消费 ctx.llm + ctx.tools，串起一次「对话」。只知道这两个接口，
不知道 Provider 是真实 OpenAI 兼容服务还是 Echo —— 解耦的具体体现。

function calling 全链路（M13）：
- 从 ctx.tools.defs() 取工具 schema 传给 LLM
- 记录 assistant 消息（含 tool_calls）与 tool 结果（带 tool_call_id）
- 支持 system prompt、model 透传、多轮 history（由会话日志投影而来）

终止（M15）：
- cancel 为 threading.Event；每收一个 chunk 与每轮开头检查，置位即返回已产出文本
- 保证 UI「终止」按钮能即时停下，不出现永远转圈的挂死状态

对应 Cordis 的 packages/core/agent-loop/src/index.ts。
"""

import json

from app.cordis import Service
from app.plugins.web_use import TOOLS as WEB_TOOLS
from app.web_use.bridge import Observation
from app.web_use.run_state import WebRun

name = 'agent-loop'
inject = ['llm', 'tools']
provide = ['agents']

DEFAULT_SYSTEM = (
    '你是 Anka 的「插件开发」助手：把用户的需求做成一个可安装的 app 插件，并真正安装好。\n'
    '\n'
    '【第一步 · 必做】先读规范，再动手（每个会话各读一次，后续轮次不要重读）：\n'
    '1) fs_read {"path":"README.md"}           → plugins/README.md：目录布局、命名、前端契约、移动端约束、红线、自检\n'
    '2) fs_read {"path":"docs/PLUGIN-SPEC.md"} → docs/PLUGIN-SPEC.md：正典契约（manifest 字段表、kind 判定、状态机、错误码）\n'
    '3) fs_read {"path":"docs/STORAGE.md"} → 持久数据目录：应用经 app.settings.app_data_dir(name) 取根，不写插件源码目录。\n'
    '契约以 PLUGIN-SPEC.md 与 STORAGE.md 为准；除这三份外不要读其他项目文档或内核源码，也不要用 bash 探索目录。\n'
    '\n'
    '【精简契约（兜底，细节以文档为准）】可写区只有 plugins/<id>/，固定三件套：\n'
    '1) plugin.json\n'
    '   {"id":"<id>","name":"<中文名>","icon":"<lucide 图标名，如 gamepad-2>",'
    '"version":"0.1.0","description":"...",\n'
    '    "backend":{"entry":"server/main.py"},'
    '"ui":{"entry":"web/index.js","dock":{"order":60},"route":"/<id>"}}\n'
    '2) server/main.py —— 即使纯前端插件也必须有，否则无法安装：\n'
    '   name = "<id>"\n   inject = []\n\n   def apply(ctx, config):\n       pass\n'
    '3) web/index.js —— export function setup(uiCtx) { ... }\n'
    '   内部用 const { vue, components, icons, registerApp } = uiCtx 取依赖，\n'
    '   最后 uiCtx.registerApp({ id, title, icon, route, order, component })。\n'
    '   禁止 import 任何 npm 包；vue / components / icons / api / toast / layout 只能从 uiCtx 解构。\n'
    '\n'
    '【工作纪律 —— 避免浪费轮数】\n'
    '- 读文档后再动手，别跳过；也不要在实现完成后回头重读。\n'
    '- 标准流程：读文档 → plugin_scaffold 起骨架 → fs_write 覆盖每个文件（一次写完整内容）→\n'
    '  plugin_verify 校验 → plugin_install 安装。\n'
    '- 一轮可以并行发起多个工具调用；读写文件一律用 fs_read / fs_write，不要用 bash。\n'
    '用简洁的中文回答；全部完成后给一句交付说明。'
)

STOPPED = '[已终止]'
MAX_TURNS_TEXT = (
    '已连续调用工具达到本轮上限，任务还没完成——'
    '回复「继续」，我会接着当前进度往下做。'
)


class AgentLoop(Service):
    def __init__(self, ctx):
        super().__init__(ctx, 'agents')

    def run(self, user_input, max_turns=100, on_event=None, model='default',
            system=None, history=None, cancel=None, images=None, allowed_tools=None, web_run: WebRun | None = None):
        emit = on_event or (lambda _ev: None)
        messages = []
        if system is None:
            system = DEFAULT_SYSTEM       # chat 层不传 system 时用默认守则
        if system:
            messages.append({'role': 'system', 'content': system})
        for m in (history or []):
            if m.get('role') != 'system':      # system 由本轮重新注入，避免重复
                messages.append(m)
        # M17.9：图片输入（支持多张）—— 走 OpenAI vision 消息格式（content 数组）
        if images:
            content: list | str = [{'type': 'text', 'text': user_input}]
            content += [{'type': 'image_url', 'image_url': {'url': img}}
                        for img in images]
        else:
            content = user_input
        messages.append({'role': 'user', 'content': content})

        def cancelled() -> bool:
            return cancel is not None and cancel.is_set()

        visual_context = []
        for turn in range(max_turns):
            if cancelled():
                emit({'type': 'stopped'})
                return STOPPED

            tools = self.ctx.tools.defs()
            if allowed_tools is not None:
                tools = [tool for tool in tools if tool['function']['name'] in allowed_tools]
            else:
                tools = [tool for tool in tools if tool['function']['name'] not in WEB_TOOLS]
            text_parts = []
            tool_calls = []
            stopped = False
            # M17：过程可视化 —— 显式「思考中」相位事件（供前端过程面板）
            emit({'type': 'status', 'phase': 'thinking', 'turn': turn + 1})

            request_messages = messages + visual_context
            visual_context = []
            if web_run:
                web_run.begin_turn()
            for chunk in self.ctx.llm.stream(request_messages, model=model, tools=tools or None):
                if cancelled():
                    stopped = True
                    break
                ctype = chunk.get('type')
                if ctype == 'text':
                    content = chunk.get('content', '')
                    text_parts.append(content)
                    emit({'type': 'text_delta', 'content': content})
                elif ctype == 'reasoning':
                    # 思考链透传：不回灌 messages（多数 OpenAI 兼容 API 不收、
                    # 且省 token），仅作过程可视化事件广播
                    emit({'type': 'reasoning_delta', 'content': chunk.get('content', '')})
                elif ctype == 'tool_call':
                    tool_calls.append(chunk)

            emit({'type': 'thinking_done'})
            if stopped:
                emit({'type': 'stopped'})
                return ''.join(text_parts) or STOPPED

            if not tool_calls:
                reply = ''.join(text_parts)
                if not reply.strip() and allowed_tools is not None:
                    reply = '模型没有返回结果，请查看已执行的操作。'
                    emit({'type': 'text_delta', 'content': reply})
                if web_run:
                    note = web_run.finish()
                    if note:
                        emit({'type': 'text_delta', 'content': note})
                        reply += note
                return reply

            # 1. assistant 消息（含 tool_calls）—— 就地补齐 call_id 供后续引用
            calls = []
            for i, tc in enumerate(tool_calls):
                tc['id'] = tc.get('id') or f'call_{turn}_{i}'
                calls.append({
                    'id': tc['id'],
                    'type': 'function',
                    'function': {
                        'name': tc['tool'],
                        'arguments': json.dumps(
                            tc.get('args', {}), ensure_ascii=False),
                    },
                })
            messages.append({
                'role': 'assistant',
                'content': None,
                'tool_calls': calls,
            })

            # 2. 逐工具执行，结果带 tool_call_id 回填
            for tc in tool_calls:
                if cancelled():
                    emit({'type': 'stopped'})
                    return STOPPED
                name, args = tc['tool'], tc.get('args', {})
                emit({'type': 'tool_call', 'tool': tc['tool'],
                      'args': {} if allowed_tools is not None else args, 'id': tc['id']})
                trace = None
                if allowed_tools is not None and name not in allowed_tools:
                    result = display = 'error: 工具不在本轮授权范围内'
                elif web_run and name in WEB_TOOLS:
                    result, display, trace = web_run.execute(self.ctx.tools, name, args, call_id=tc['id'])
                else:
                    result = self.ctx.tools.execute(name, args, call_id=tc['id'])
                    display = str(result)
                self.ctx.events.emit('agent/tool-result', {
                    'call_id': tc['id'], 'tool_name': name, 'args': args,
                    'pointer_source': trace.get('pointer_source') if trace else None,
                }, result)
                if isinstance(result, Observation):
                    images = []
                    if result.before_image:
                        images.extend([
                            {'type': 'text', 'text': '落笔前的画布区域。'},
                            {'type': 'image_url', 'image_url': {'url': result.before_image}},
                        ])
                    images.extend([
                        {'type': 'text', 'text': f'工具结果 {tc["id"]} 的观察图。'
                         + ('这是动作后的同一区域。' if result.before_image else '')},
                        {'type': 'image_url', 'image_url': {'url': result.image}},
                    ])
                    if not visual_context:
                        visual_context = [{'role': 'user', 'content': images}]
                    else:
                        visual_context[0]['content'].extend(images)
                emit({'type': 'tool_result', 'tool': tc['tool'],
                      'id': tc['id'], 'result': display, **({'trace': trace} if trace else {})})
                messages.append({
                    'role': 'tool',
                    'tool_call_id': tc['id'],
                    'content': str(result),
                })
                failure = web_run.repeated_failure(name, result) if trace else None
                if failure:
                    web_run.stop_reason = 'repeated_failure'
                    reply = f'网页操作未完成。多次尝试遇到同一问题：{failure}。'
                    emit({'type': 'text_delta', 'content': reply})
                    return reply

        # 关键：chat 层只消费 on_event，返回值会被丢弃——
        # 轮数耗尽时必须把提示作为事件发出去，否则 UI 永远空白（M15 前的「卡住」根因之一）
        reply = MAX_TURNS_TEXT
        if web_run:
            web_run.stop_reason = 'turn_limit'
            note = web_run.limit_note()
            if note:
                reply = note + '\n\n' + reply
        emit({'type': 'text_delta', 'content': reply})
        return reply


def apply(ctx, config):
    return AgentLoop(ctx)
