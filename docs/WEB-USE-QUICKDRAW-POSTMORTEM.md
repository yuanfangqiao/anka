# Web Use 改进记录 · Quickdraw 时序图与任务收尾

2026-11-12

用户在 Anka 的「网页操作」模式中发送「使用画板，画个 TCP 三次握手和四次挥手，新开一个画板」。Quickdraw 打开了新白板，画面上只出现一条竖线。对话没有收到最终回复，界面上的思考计时继续增长。

## 排查过程

| 证据 | 查到的情况 |
| --- | --- |
| 对话截图与会话记录 | Agent 成功打开 Quickdraw，也读取了页面。会话记录保留了原请求，最终回复为空。 |
| 服务日志 | 22:07:00 至 22:08:24 的约 84 秒内，DeepSeek 完成了 32 轮请求，达到 Web Use 的单次任务轮数上限。服务日志累计记录 6,211 个模型流式片段。 |
| Quickdraw 同步日志 | 这段时间内只新增一条 `line` 记录，和截图里的竖线一致。 |
| 任务管理器 | 原实现把 5,000 条事件同时用作回放上限和广播上限。缓冲满后，`emit()` 直接返回，最终回复和 `done` 也会被丢弃。Web Use 当时从回放缓冲提取最终文本，历史会话因此也没拿到结果。 |

当时的 Web Use 只有通用网页和画布工具。绘图要经过选择工具、观察、换算坐标和发送笔画等步骤，一张带文字的时序图还需要放置和填写标签。原始会话只保留用户请求和最终答复，逐条工具参数与画面没有写入历史，因此无法从旧记录确认哪一次坐标操作、工具切换或画面读取先出了问题。

## 让 Web Use 发现应用提供的操作

沿用现有的应用 SDK 命令，增加 `commands.register(name, handler, { webUse: description })`。注册时填写 `webUse` 的命令会出现在当前应用的 `web_observe` 结果中，和页面元素一起提供给模型。说明里写清参数、动作副作用和成功后会返回的字段。

模型在观察结果里找到能完成任务的操作后，通过 `web_app_action` 调用。工具参数包括本次观察的 `observationId`、操作名 `name` 和序列化为字符串的 JSON 对象 `json`。浏览器校验观察仍有效、当前应用与观察一致、操作名出现在该次观察中，然后消费该观察并调用 SDK 命令。由插件校验业务参数和返回执行结果。

```text
用户请求 → AgentLoop → WebSocket → 当前 Anka 窗口
  web_open_app     打开并等待应用显示
  web_observe      读取页面元素及公开操作
  web_app_action   调用应用 SDK 命令，拿到执行结果
  web_observe      按需核对页面
最终回复和任务结束状态 → SSE → 对话界面
```

- 调用沿用 Web Use 的登录校验、同源连接和单窗口任务租约。可调用范围是本次观察所绑定的前台应用及其公开命令。命令卸载或页面切换后，需要重新观察。
- 截图、坐标点击、元素点击、滚动和输入继续处理需要看画面或逐步操作的任务。应用操作适合参数和结果能表达清楚的完整动作，例如创建时序图。
- 连接中断或接管发生在提交之后时，应用可能已经完成写入。先观察实际页面和结果，再决定是否需要再次调用。
- 新增的服务日志记录命令名、状态和耗时。工具卡会区分打开应用、观察、点击、应用操作和绘制等步骤。请求了截图但未返回图像时，观察卡会显示该状态。页面内容、截图和操作参数仍按 [Web Use 的传输与记录边界](WEB-USE.md#传输与任务边界)处理。

相关实现见 [Web Use 工具与提示词](../server/app/plugins/web_use.py)、[浏览器执行器](../web/src/runtime/webUse/execute.ts)和 [应用命令契约](APP-RUNTIME.md#6-iframe-sdk)。

## Quickdraw 如何生成新白板

Quickdraw 注册 `create-sequence-diagram`。模型提交图名、参与者、阶段和按时间排序的消息，每条消息包含发送方索引、接收方索引和标签。TCP 示例用客户端和服务端两个参与者，以及三次握手、四次挥手两个阶段。单次操作包含七条消息，生成过程只依赖结构化文本。

1. 先校验整个输入。参与者为 2–6 个，阶段为 1–4 个，每阶段有 1–12 条消息。消息两端必须是不同的有效参与者。校验完成后才创建白板。
2. 根据文字宽度排版，将标题、标签、生命线和箭头写为 Quickdraw 原生对象，再把完整快照交给应用现有的建档和打开逻辑。生成后自动适配视野。
3. 保存原画板，为新白板写入本地快照和文件索引，再切到独立同步文档 `quickdraw/main/<boardId>`。后续由 Quickdraw 的同步连接异步保存到服务端，使用文件 ID 保留切换期间尚未确认的增量。旧版画板继续使用已有的共享同步文档。
4. 返回 `boardId`、`boardName`、各阶段的消息数和总图形数。工具返回表示应用已创建并打开新画板，本地保存和服务端同步确认发生在不同阶段。

插件实现在独立仓库 `plugins/anka-quickdraw` 的 `apps/app/src/sequence-diagram.js`、`main.js` 和 `sync.js`。宿主与 Quickdraw 插件的产物分别构建。

## 任务事件和思考计时

- 每个任务的回放缓冲改用固定长度队列，保存最近 5,000 条事件。事件序号独立递增，在线订阅者仍能接收后续事件。任务结束时设置完成状态并广播 `done`。重连时按序号回放尚在缓冲内的事件。
- Web Use 的会话记录直接保存 AgentLoop 的最终返回值。轮数用完时保存未完成提示，模型只返回思考内容时给出明确提示。
- SSE 事件携带服务端时间戳，AgentLoop 在每轮模型流结束时发出 `thinking_done`。界面据此关闭该轮思考计时，重放时也使用原事件时间。

相关实现见 [任务运行器](../server/app/run_manager.py)、[AgentLoop](../server/app/plugins/agent_loop.py)、[会话记录](../server/app/plugins/session_log.py)和 [对话事件处理](../web/src/system/chat/useChat.ts)。

## 验证结果

| 验证方式 | 结果 |
| --- | --- |
| 现有 DeepSeek 配置，隔离账号和画板，重跑原句 | 约 13 秒完成。依次列应用、打开 Quickdraw、观察、调用一次应用操作、重新观察。生成 25 个可编辑对象，七条消息的箭头方向与标签核对通过。 |
| Chrome 桌面 1440×900 与手机 390×844 视口 | 两种尺寸均通过。无效参与者索引被拒绝，随后生成七条正确的箭头。有内容的旧画板保留，收到新画板快照的服务端确认，刷新后可以恢复新图。 |
| 任务事件回归 | 发送 6,200 条思考事件后，在线订阅和断点回放仍能收到最终文本和 `done`。 |
| 宿主回归 | 前端类型检查、生产构建和应用 SDK 运行时回归通过。后端 91 项测试通过，Python 3.10 运行器临时补齐了既有图片测试所需的 `TestCase.enterContext`。 |

真实模型结果是本次请求的一次实测。手机尺寸使用 Chrome 模拟视口，iOS 已安装 PWA 的真机验收另行执行。

## 本地复测

在仓库根目录执行以下命令。浏览器脚本使用隔离数据和确定性模型，适合重复验证。

```sh
npm --prefix plugins/anka-quickdraw run build --workspace=quickdraw-app
npm --prefix web run typecheck
npm --prefix web run build
(cd web && ANKA_TEST_QUICKDRAW=1 node scripts/check-web-use.mjs)
PYTHONPATH=server .venv/bin/python -m unittest discover -s server/tests -p test_run_stop.py
```

Playwright 安装在项目外时，按 [Web Use 验证说明](WEB-USE.md#验证)设置 `ANKA_PLAYWRIGHT_MODULE`。用配置好的模型手工复测时，在 Anka 开启「网页操作」，发送原句，检查新白板的标题、两段时序、七条带标签的箭头，以及对话是否正常结束。
