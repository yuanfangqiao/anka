# CHANGELOG

记录每次核心修改。格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，最新在上。

## [Dock] 对齐图标与上下箭头 · 2026-12-02

- 手机图标以胶囊中线居中，上下箭头与中间图标等距。当前应用仅显示灰绿外环，原长线样式留在代码注释中。

## [Dock] 双端整组收纳与低饱和配色 · 2026-12-02

- 桌面和手机使用同一个灰色恢复线。收起 Dock 时，Anka 圆和底栏容器一起收起。
- Dock 与应用网格改用低饱和配色，当前应用以灰绿描边标记。

## [移动端] 常用 Dock 和应用抽屉 · 2026-12-02

- 手机底栏采用四个常用入口和独立等高的 Anka 圆。展开的「全部应用」与底栏按列对齐，展示其余应用。
- 中间入口上下可点按展开或收起。收起后整个 Dock 容器归零，浮层白线支持点击和上滑恢复。

## [移动端] 收纳整个 Dock · 2026-12-02

- 手机收起 Dock 时同步收起 Anka 圆形入口，恢复线居中于整个底栏。

## [移动端] 对齐 Dock 上下留白 · 2026-12-02

- 手机 Dock 的图标和状态标记在单页及分页时保持同一垂直位置。

## [移动端] 调整底部 Dock 比例 · 2026-12-01

- 收窄并降低手机 Dock 与 Anka 按钮，增加两者之间和屏幕底部的留白。分页按图标行实际宽度计算。

## [Web Use] 命令切页后的光标与调用轨迹 · 2026-11-24

- 插件命令切换当前应用页面后，光标指向可确认的可见导航项。桌面侧栏和移动端对应标签共用宿主定位逻辑。
- 轨迹按调用 ID 区分拦截和实际执行，兼容旧会话的模型回执。新工具详情显示光标位置来源。

## [对话与 Web Use] Markdown 回复和持续光标 · 2026-11-19

- AI 回复支持 Markdown 标题、表格、列表和代码，涵盖流式显示、历史对话和程序坞预览。
- 网页操作期间持续显示指针。观察、应用命令和页面切换保留上一落点。内侧流光不透明度调至 50%。
- 点击光圈和指针尖端对齐浏览器实际事件坐标。缩放后的 iframe 使用小数尺寸映射落点。
- 首次落点前由状态栏显示任务进度。程序化点击可见控件时同步显示光标和光圈。
- 点击前光标跟随控件短暂滑移，支持中途接管和减少动态效果。打开应用可指向程序坞入口，插件命令可声明可视入口。
- Web Use 开场先显示状态栏和待命指针，提前到达的浏览器命令等待任务绑定。首个点击从状态栏实际位置起步，图像坐标点击也有滑移和落点校验。

## [插件管理] 实时扫描与 Git 安装 · 2026-11-19

- 刷新时由服务端重新扫描插件文件夹，即时更新可安装清单。
- 支持粘贴 HTTPS Git 仓库地址下载、构建并安装插件，安装成功后即时同步到 Dock。

## [Web Use] 流动渐变边框 · 2026-11-18

- 网页操作时沿窗口边缘流动蓝、青和淡紫渐变，并在四边向内铺开柔光。查看和等待时亮度降低，减少动态效果时显示静态渐变。
- 将网页操作边框收细到 3px，加深内侧流光。

## [架构] 新增 2.5D 动态架构导览 · 2026-11-18

- 新增「架构」应用 `/architecture`（应用插件 `anka-architecture-design`），用六个步骤串联 PWA 宿主、FastAPI、cordis 内核、Agent Loop、模型工具、应用运行时与持久层。
- 从系统静态捆入改为 `plugins/anka-architecture-design/` 应用插件：前端入口收敛到 `web/index.ts`，图标改由 `uiCtx.icons` 注入，不再跨目录 import 宿主源码或 npm 依赖。
- 使用 Vue 3、原生 SVG、CSS 与按需 `requestAnimationFrame` 实现等距节点、动态连线、数据包、镜头补间和步骤时间线，不新增 Three.js / WebGL 依赖。
- 支持播放 / 暂停、重播、前后步骤、键盘操作、后台暂停与减少动态效果偏好；桌面采用三栏导览，手机改为纵向滚动布局。
- 场景数据、几何计算、播放器、舞台和节点组件拆分维护；设计说明见 `design/ui/architecture-showcase.md`。

## [Web Use] 分步回看与持续操作反馈

- 精简网页操作系统提示。控件变化、可核对的字段值和动作附图能提供更新后的观察凭证，供模型决定下一步。
- 指针从首次落点起跨步骤显示，点击前滑向目标并重新命中。蓝边在任务内连续渐变深浅、宽度与光晕，查看与等待平滑降低亮度。

## [Web Use] 连续曲线与操作反馈

- `web_stroke` 支持一笔混合直线段和三次贝塞尔曲线，兼容旧点列。每组可只画一笔，笔画结束后用前后图和新观察凭证决定下一步。
- Agent 操作显示贴合实际落点的发光指针，点击时显示光圈，拖动、滑动和绘制时跟随轨迹。窗口边缘以 4px 蓝线呼吸显示操作状态，并响应系统减少动态效果偏好。

## [对话] 新增会话轨迹查看

- 对话页新增「轨迹」标签页：按轮次 / 步骤查看系统、用户、上下文、助手与工具事件，三泳道时间线支持拖选区间、滚轮缩放、右键平移与点击定位。
- 点击事件打开检查器，提供概述、预览、原始内容、来源、请求、响应页签；请求 / 响应按事件序号原样读取日志并按步骤展示，支持复制完整原文。
- 用户消息、视觉观察（上下文）事件的图片在账本行内显示缩略图，检查器与请求原文中展开为图片列表。
- 网页操作不再跳过日志：`trace/request` / `trace/response` / `trace/tool_result` 保存每一步真实调用和截图上下文；合成 `request` / `response` 仍只用于聊天历史，轨迹不会重复。
- 图片附件改为内容寻址存储（`data/ai/attachments/`）：日志只存 `anka-attachment://<sha>` 引用与元数据，发给模型前还原；旧内联 data URL 继续兼容。检查器按 DSH 样式展示附件卡片（文件名 / mime / 大小 / 宽高）并支持放大预览。
- 会话日志补充首 token 时间（`ttft_ms`）；新增 `GET /api/sessions/{id}/trajectory`、`.../trajectory/raw/{index}` 与 `GET /api/attachments/{id}` 只读接口，日志本身仍然只追加不修改。

## [Web Use] 补齐操作测试与手势

- 网页操作的默认模型轮数和上限设为 128。
- 增加手指滑动。指定区无法滚动时返回错误，HTML 拖放目标未接受时反馈拒绝。
- DOM 截图统一排除私密和隐藏控件。双视口回归检查截图像素、裁剪坐标与上传失败后的控件操作。

## [Web Use] 调整任务轮数

- 网页操作的默认模型轮数和上限从 32 提高到 320，普通对话默认仍为 100 轮。

## [Web Use] 接入观察、执行和结果核对

- 每次模型决策最多派发一个页面动作，反馈待核对时先重新观察。会话历史可回看已执行的网页操作步骤。
- 增加双击、页面内悬停事件、常用按键、拖放和追加输入。坐标动作自动取得结果画面，DOM 重绘无可见像素时明确报错。
- 宿主加密画布输入采样并检查路径命中。自由绘制走分组回看的 UI 路径，原有应用命令继续支持明确的批量任务与进度恢复。

## [Web Use] 增加目标上下文与动作回看

- 从普通应用的页面读取控件所属行、分组和弹窗，在列表重排后重新核对目标并检查遮挡。
- 点击和填入文字后返回实际观察到的文字、控件状态或错误。支持等待新出现的确认文字，并拦截状态未变时重复点击未确认的动作。
- 画布和应用截图可裁剪。画布落笔后返回同一区域的前后图、像素变化和新观察凭证。

## [Web Use] 修复绘制时观察凭证失效

- 将滚动失效限定到目标应用及其外层容器，保留窗口位置和画布坐标检查。
- 区分截图缺失、来源错误和凭证过期，同一操作反复遇到相同的观察错误时报告失败。
- 将接管和中止传给正在执行的 iframe 应用命令。

## [Web Use] 修复长任务收尾并接入应用操作

- 任务事件缓冲满后保留最新事件，继续发送最终回复和结束信号。对话历史直接保存最终回复，界面按每轮模型输出结束时停止思考计时。
- Web Use 可调用当前应用通过 SDK 明确公开的操作，沿用观察凭证和前台窗口限制。

## [模型] 修复旧版模型选项切错提供方 · 2026-11-12

- 聊天选择旧单端点的模型时，保留原提供方的端点与凭据。读取旧配置时修复由裸模型 ID 导致的错误对话绑定。

## [同步] Quickdraw 图片持久化 · 2026-11-12

- 新增需要登录的图片上传接口。图片按内容哈希存入应用文件目录，画布同步保留现有消息上限，持久化图片地址。

## [Anka] 程序坞快捷输入、对话与网页接管

- 程序坞右侧增加等高 Anka 圆形入口。点左侧展开快捷输入，点上侧打开完整对话，右侧或下侧收回到圆。
- 两个入口与原对话共享会话和草稿。长按空格或麦克风录音，使用设置中绑定的语音识别模型转写。
- 网页操作显示蓝边和动作落点，接管会中断网页动作，继续后由当前任务重新观察。
- 生产 Chrome 桌面与手机视口验证交互、录音转写夹具和接管继续。导航、应用运行时和后端回归通过。

## [模型] 修复流式错误被 ResponseNotRead 吞掉 · 2026-11-08

- 现象：Kimi（`api.moonshot.cn`）返回 429 时，聊天里只显示「出错了：Attempted to access streaming response content, without having called `read()`」，真实的限流原因完全丢失。
- 根因：`llm-openai` 在 `client.stream()` 的非 200 分支直接读 `resp.text`；httpx 要求流式响应先 `read()`，否则抛 `ResponseNotRead`。该异常在 httpx 0.28 继承自 `RuntimeError`（不再是 `HTTPError`），逃过了原有 `except httpx.HTTPError`，冒泡成整轮 run 失败。
- 修复：错误体先 `read()` 再取 text；429/5xx 在尚未输出任何内容前自动重试（尊重 `Retry-After`，最多 3 次），最终提示带状态码、上游 body 与重试次数；上游状态 / body / request id / 重试全部写入日志。
- 补强：捕获 `httpx.StreamError` 与未知异常并转成可读回复；SSE 内 `data: {"error": …}` 与「HTTP 200 但零内容」显式提示；请求成功后自动把提供方健康从「限流 / 认证失败」恢复为「已连接」。
- 验证：本地假上游 7 项用例（429 重试耗尽、429 后恢复、400 直出、500 重试、SSE 错误、空流）；对 mock 429 上游跑通完整 run（事件流为可读文本 + done，无 ResponseNotRead）；全量 86 项后端单测通过。

## [模型] 模型服务 v2：多提供方与能力绑定 · 2026-11-08

- 设置 → 模型服务从「一个端点 + 一个默认模型」改为「应用能力 + 提供方」：对话 / 嵌入 / 语音合成 / 语音识别 / 图像生成 / 图像理解 / 3D 生成 各自绑定到「提供方 · 模型 ID」；一级菜单仍只有「模型服务」一项，模态降级为标签与筛选。
- 后端新增 `providers.json` 注册表（每个提供方的端点、模型清单、健康状态、bindings），Key 按 `provider_id` 存 `credentials.json`；旧版单端点配置惰性迁移为 `p_default` 提供方 + `chat` 绑定，旧 `/api/settings`、env `AGENTOS_OPENAI_*` 与手工模型 ID 继续兼容。
- 新增 `/api/model-service`：提供方 CRUD、保存前 `probe`（拉 `/models` + 一次最小对话）、连通性 `test`、`models/sync`、手工模型增删改、能力 `bindings`；模型引用支持 `p_xxx::model-id`，`llm-openai` 按 provider 解析端点与 Key，401/403/404 回写提供方健康状态。
- 前端：能力台（按模态分组）→ 提供方列表（模态筛选）→ 提供方详情（凭证 / 健康 / 模型表 / 设默认 / 启停）；新增两步添加向导（预设 → 端点与 Key → 探测 → 勾选模型）；移动端沿用控制台钻取返回栈。
- 安全：保存前探测只使用用户本次输入的 Key，不会回退到已保存的默认 Key（避免把 Key 发到任意端点）。
- 代码结构：模型服务拆为 `model_meta.py`（元数据）/ `providers.py`（资源）/ `provider_models.py`（模型维护）/ `model_service.py`（绑定与兼容），`settings.py` 保留配置与兼容导出，单文件均 < 300 行。
- 验证：78 项后端单测通过；`npm run typecheck`、`npm run build` 通过；真实 Chrome 桌面/移动视口完成迁移、连接测试、拉取模型、能力绑定与解绑；真实 DeepSeek 端点 probe/test/sync 通过。

## [Web Use] 白板/画图支持多笔路径 · 2026-11-07

- 定位「只画一个圆」：这次 web-use run 的 24 次 LLM 调用正好用满 `max_turns=24`，原先只有 tap/scroll/fill，没有拖拽或笔画，模型只能用形状工具点击生成一个默认圆，随后反复观察/尝试耗尽预算，最终回复为空。
- 新增 `web_stroke`：在 `scope=canvas` 的观察图上按 0–1 坐标提交 1–8 笔、每笔 2–64 个点，派发完整 pointerdown/move/up + mouse 事件，支持画笔、形状和直线工具；单次调用可画完整个图案。
- web-use 的 turn 预算从 24 提到 32；系统提示明确要求「先选画笔 → 观察画布 → 一次规划 4–8 笔」，不要用 tap 逐个摆形状。
- 验证：web-use 夹具新增画布笔画检查，真实 Chrome 桌面/手机视口通过；后端 66 项单测与 smoke 通过。

## [Run] 后台任务「终止」立即生效 · 2026-11-07

- 根因：`POST /api/runs/{id}/stop` 只置 cancel；worker 若卡在长时间无 chunk 的 LLM 请求（或阻塞工具）中，SSE 收不到 `stopped/done`，后台任务胶囊会一直显示运行中，重复点击只是重复置位。
- 修复：`Run.stop()` 在锁内立即追加并广播 `stopped` + `done`、标记 `done`；迟到事件由 `emit` 丢弃。`/stop` 返回 `stopped/active`，前端按钮显示「终止中…」，404 时本地收尾，其他错误弹出提示。
- 验证：慢模型挂起 30 秒场景下点击终止，3 秒内后台任务胶囊消失；66 项后端单测、smoke 全部通过。

## [Web Use] 通用 DOM 交互与截图修复 · 2026-11-07

- 观察器不再只认原生控件：`cursor:pointer` 的卡片/容器、`contenteditable`、`role`/`tabindex` 元素都会进入 `elements`，并附带输入框/编辑器的当前值。
- 点击改为完整 pointer/mouse 事件序列；contenteditable 优先用 `execCommand('insertText')` 写入，兼容常见富文本编辑器；滚动改为即时执行，避免 smooth 动画导致回传 0。
- `html-to-image` 由动态 import 改为静态依赖，修复 Vite dev 的 `Failed to fetch dynamically imported module`；DOM 截图现在也支持 0–1 坐标点击，不再只限 Canvas。
- 验收夹具增加可点击卡片、contenteditable 和 DOM 截图坐标点击；真实 Chrome 桌面/手机视口均通过，包含原有的 iframe 导航、中文输入、滚动、Canvas 回传与旧观察拒绝。

## [模型] 模型服务改为可配置的 OpenAI 兼容端点 · 2026-11-07

- 设置 → 模型服务不再写死 TokenHub：可填任意 OpenAI Chat Completions 兼容的 Base URL、API Key，并拉取 `GET {base_url}/models` 缓存模型清单；也可直接填写模型 ID。
- `llm-tokenhub` 泛化为 `llm-openai`，以通配 `'*'` 注册到 `ctx.llm`，自定义模型不再落到 Echo；Base URL / Key 每次请求动态解析，旧 `credentials.json` 的 `tokenhub_api_key` 与 `AGENTOS_TOKENHUB_*` env 继续兼容。
- 新增 `POST /api/settings/models`；`POST /api/settings/test` 支持用未保存的 Base URL / Key / 模型先测再存；Base URL 校验 http(s)、长度与账号信息。
- 切换端点时丢弃旧端点缓存的模型清单，避免把 A 服务的模型发给 B 服务；未配置模型时 `/api/chat` 返回可读错误。
- 验证：63 项后端单测通过；本地假 OpenAI 服务完成保存、拉取模型、连通性测试与自定义模型对话；真实 Chrome 桌面/手机视口完成同一流程；`npm run typecheck`、`npm run build` 通过。

## [Web Use] 当前窗口内的 Agent 网页操作 · 2026-11-06

- 对话新增「网页操作」模式；后端 Harness 通过登录且同源的 WebSocket 调用当前窗口，复用现有应用导航和 SSE 进度。
- 已安装插件支持 DOM 观察、点击、滚动、填文字；可按需导出画布和应用预览，观察图片只进入下一轮模型，不随工具日志持久化。
- Web Use run 独立工具白名单；关闭模式、切后台、终止或断线撤销执行通道。旧观察不得用于动作，重连不重放操作。
- 验证：真实 Chrome 桌面/手机视口完成 iframe 切换、中文输入、滚动、Canvas 图片回传及点击计分；跨账号绑定和旧观察被拒绝。类型检查、生产构建、导航及应用运行时开发/生产回归通过。

## [文档] 补齐存储目录树与开发入口 · 2026-10-31

- docs/STORAGE.md 补齐项目与 AI 分类目录树、独立登录鉴权目录及内容归属，作为完整存储开发规范。
- AGENT 开工流程明确存储开发必读该规范；ARCHITECTURE 源码目录章节及存储章节统一引用，原设计稿保留为决策记录。
- 仅文档更新，未变更代码或运行数据。

## [存储] 本地目录规范落地 · 2026-10-31

- 宿主持久数据改为根 data，配置、数据库、安装状态与会话分别进入 system/config、system/databases、system/state、ai/sessions；保持用户登录文件在 ~/.anka。
- 提供应用数据路径入口及登录保护的 GET/HEAD/Range 附件接口，应用文件与插件源码分离；数据/插件代码根支持显式配置，PID 移入 run。
- 迁移本地已有数据并验证内容一致；只创建实际使用目录。AGENT、架构、插件契约和存储文档统一新规范，同步备份待定。
- 验证：55 项宿主回归、前端构建和类型检查通过，覆盖自定义根、不同启动目录、按需创建及附件鉴权/越界/Range；重启后从后端端口与开发代理验证真实数据和附件可读。

## [设计] 项目存储目录规范 · 2026-10-31

- 当前方案精简为项目目录、用户鉴权位置和内容归属；移除状态机制、构建策略、持久化规则、迁移步骤与备份流程等扩展设计。
- 用户登录鉴权继续使用 ~/.anka；宿主、应用、AI 持久数据按 data/system、data/apps、data/ai 分类，日志与缓存单独存放。
- 同步和备份方案待定，旧审阅和实施清单转为历史资料。仅文档更新，未执行代码改造或数据迁移。

## [M21] 电脑 Dock 留白与间距 · 2026-10-31

- 电脑图标保持 24px，净间距从 4px 调为 8px（评审后从 7px 再调至 8px），两端留白从约 6.7px 调为 10px；胶囊高度保持现状。
- 分页与单行共用间距计算，超量应用按新槽位容量分页；iPad/手机保留原尺寸和间距。
- 构建、类型检查通过；电脑及手机/iPad 横竖屏共 9 组尺寸检查、双端视觉检查与电脑分页/展开/收窄/菜单检查通过。

## [M21] Dock 缩放仅用于电脑 · 2026-10-31

- 电脑保留 2/3 尺寸；手机与 iPad 恢复原始尺寸和布局占位，横竖屏均按设备平台判断，兼容使用桌面 UA 的 iPad。
- 构建、类型检查和导航保活回归通过；浏览器模拟检查电脑、iPhone、Android 与 iPad 横竖屏的图标/胶囊/布局占位，桌面网站模式的 iPad 同样保持原尺寸。

## [M21] Dock 缩至原尺寸的 2/3 · 2026-10-31

- 双端 Dock 整体缩至原来的 2/3，图标、间距、圆角和运行指示同比缩小，保持底部居中；布局占位同步缩小。
- 展开遮罩保持全屏，图标操作菜单保持正常尺寸。
- 翻页点击范围按缩放后的可见宽度计算；构建、类型检查、双端视觉检查、导航/运行时回归，以及缩放比例、翻页、遮罩和收窄恢复检查通过。

## [M21] Dock 状态精简与 10 个应用实例上限 · 2026-10-31

- 移除 Dock 上方运行数量入口；当前应用保留长线，后台应用显示小点。桌面右键/手机长按图标可关闭、重启、分屏与应用更新。
- Dock 拆分双端视图、共享交互、状态指示和菜单，保留翻页/展开/收窄行为。
- 常驻界面最多 10 个，串行准入防止并发超额；满额按最近使用顺序回收可关闭后台窗口，整组检查嵌套保护。当前/分屏、继续运行、加载中、重新使用或受保护的应用不自动回收；无法回收时停留当前应用并提示，预执行满额直接跳过。
- 同步运行契约、架构与使用文档，补充并发容量、LRU、保护和 Dock 菜单/指示回归。
- 验证：构建、类型检查、5 组容量压力/保护检查、开发与生产运行时/真实 Jot 导航通过，桌面/手机视口及手机长按逻辑检查通过；物理手机行为仍需真机验收。

## [M21] 应用运行平台与切换保活 · 2026-10-31

- 原生 Vue 与 iframe 应用按 appId 保留稳定窗口，切换不销毁草稿、光标、滚动或 iframe 文档；增加前后台、运行列表、关闭保护、重启、桌面分屏与嵌套。
- 插件目录发现与前端 setup 解耦，首次打开才初始化；空闲资源预取与选择性预执行分开配置，卸载取消预热。
- 新增绑定应用身份的生命周期、事件、命令、按用户/应用分区的本机存储、AppPortal 与 iframe SDK v1；SDK 虚拟路由、深链镜像、焦点返回和主题统一接入。
- 更新发现保留运行中实例，显式重新启动才应用新产物；初始化失败提供单应用重试，异步加载与卸载有失效保护。
- 更新架构、里程碑、插件/导航规范，新增 APP-RUNTIME 契约、原生/网页可运行示例及本地 reference/app-runtime 参考笔记。
- 验证：前端构建/类型检查、后端 53 项、开发/生产运行时和真实 Jot 导航回归通过；生产 SW 激活与 manifest 可读，桌面/手机视口检查通过。Android/iOS 已安装 PWA 的系统手势、回收及设备行为仍需真机验收。

## [M20] 自定义 BLE GATT 设备接入 · 2026-10-30

- 新增独立ESP32-S31原生应用 `device/anka-gatt-gamepad`，复用现有控制/校准/扫码核心；固定原生NimBLE依赖，保留WS应用。
- devices服务新增GATT控制平面，沿用User/Share归属和独立Device绑定；精确receiver、单设备、传输隔离与短租约。
- 宿主提供共享浏览器GATT编解码/接收模块，输入和反馈走本机BLE；增加协议、安装文档、跨C/JS与服务端回归。

## 静态资源压缩与缓存 · 2026-10-30

- 宿主构建默认生成 Brotli/Gzip；生产 FastAPI 和开发 Vite 协商压缩插件及宿主静态资源，无副本时回退动态 Gzip。
- 保留登录/访客权限、Range 和实时接口行为；带哈希的资源使用浏览器私有不可变缓存，入口保持更新检查。
- 增加压缩、缓存和权限回归及交付文档；宿主40项测试与前端构建通过，开发/生产真实资源路径验证通过。

## [M20] 手机实时转身与完整累计转角 · 2026-10-30

- 顶排横滑改为半格激活，门槛后每格180°、1/3格60°；一次按住只激活一次，支持连续反向回滑。
- Device JSON增加可选turnTotal完整角度快照，避免快速跨180°和队列合并丢失圈数；保持旧turn客户端兼容。
- 补充手机/ESP功能差异与实现文档、门槛和高幅转身回归；宿主30项测试通过。

## [M20] 中心移动与顶排跟手转身 · 2026-10-29

- 手机手柄按触摸起点分流：中央圆移动、顶排横滑超过一格转身，保留短点功能与单指所有权，增加门槛反馈。
- Device JSON新增可选turn绝对快照，校验并合并最新值；抬手/缓存恢复保留已转方向，避免丢包与重复累计。
- 补充手势、协议与真实浏览器回归，宿主全套29项通过。

## [M20] 设备姿态与连接恢复 · 2026-10-29

- 修复手柄单位向量舍入导致断连，接收端临时失联保留绑定并自动恢复；新增完整姿态pose支持，手机完善体感权限/HTTPS与震动能力反馈。

## [M20] 扫码设备通道与手机手柄 · 2026-10-28

- Review 修复设备重连期间旧连接输入竞争、解绑后旧关闭回调恢复过期状态、过载关闭和大整数校验异常；手机增加缓存页面恢复重连、常亮请求并发保护及连接地址错误处理，补充生命周期回归。

- 对外地址复用 `ANKA_PUBLIC_URL`，根 `.env` 启动加载，监听仍使用 `HOST`/`PORT`；开发态同源 localhost 页面可生成 LAN 二维码，生产来源校验保持严格。
- 新增可逆 `devices` infra：User、Share 和 Device 三套独立鉴权，单玩家单设备，120 秒一次性二维码及独立重连凭证。
- JSON WebSocket 支持移动、视角、保持按键、动作结果与设备反馈；150ms 输入超时、neutral 恢复、有界队列、撤权与查询凭证日志脱敏。
- 公开轻量手机手柄页提供双键、四灯、九宫格、滑动移动/单击功能、体感授权校准与触控观察；设备接口和页面不进入 PWA 离线缓存。
- 增加真实 HTTP/WS 权限测试、并发绑定/队列测试、手势测试与隔离浏览器验收；契约见 `docs/DEVICES.md`，调研资料见 `doc/mosaico/`。

## [Unreleased] 横屏与全屏切换保留应用状态 · 2026-10-27

- 手机/桌面壳合并为 `AppShell`，保持路由内容的 DOM 位置，仅切换布局样式与 dock 属性。
  修复跨过 639/640px 断点时销毁游戏 iframe、重置到开始页面的问题。
- 导航回归增加横竖屏、断点两侧和桌面尺寸的连续切换，检查应用元素、iframe、文档身份
  及运行中状态；构建、开发/生产导航回归和手机/桌面布局检查通过。
  Android Chrome 的原生全屏与横屏锁定仍需真机回归。

## [Startup] 启动健康检查与耗时诊断 · 2026-10-26

- 本机健康检查绕过代理并限制单次耗时，后端使用 `/api/health`；前后端并行等待，
  子进程退出快速报错，失败返回非零状态，避免服务已就绪仍等待 120 秒及失败后误报成功。
- 增加 `logs/startup.log` 和阶段/总耗时；后端日志带毫秒与 PID，记录模块导入、
  infra 初始化、目录扫描、逐插件加载与构建缓存决策；构建步骤记录耗时与退出码，
  长构建每 5 秒提示，便于区分 `npm ci`、游戏编译与宿主初始化。

## [M19] 插件房间、受限访客与 App 源码构建 · 2026-10-26

- 新增可逆注册的 `rooms` infra 能力：10 分钟一次性邀请、兑换后独立 24 小时访客 Cookie、
  房间成员权限、双人大厅状态机、有界 WS 转发、断线保留与撤权。游戏定义由 App 插件注册。
- 最小邀请页与受保护游戏页独立于账号壳启动；访客只可读取获准游戏的编译资源与房间接口。
  来源、版本、协议、轮次与逐消息角色校验覆盖 WS，房间接口不使用离线 API 缓存。
- `app` 与 `page` 均可执行构建配方；App 安装先构建，再激活后端。原生入口构建使用
  暂存目录保留上一可用产物；构建支持最低补丁版本检查，原生入口 URL 带产物版本戳。
- 活跃房间禁止重建；插件停用注销房间能力。前端清单与重载事务拆为独立模块，保持单文件边界。
- 增加真实 HTTP/WS 权限与期限测试、并发兑换测试、编译失败保留产物测试。
  部署、期限和接入契约见 `docs/ROOMS.md`。

## [M14] 插件开发 Agent 先读规范，文档纳入只读白名单 · 2026-10-17

- `agent_loop.DEFAULT_SYSTEM` 改为「第一步必须读规范」：
  `fs_read {"path":"README.md"}`（= `plugins/README.md`：目录布局、前端契约、移动端
  与 iOS 约束、红线、自检）与 `fs_read {"path":"docs/PLUGIN-SPEC.md"}`（正典契约），
  冲突以 spec 为准；删除原先「不要读项目文档」的禁令，保留精简契约兜底，
  并要求每个会话各读一次、不重复读、不用 bash 探索。
- `_harness_support` 新增只读文档白名单 `resolve_read_path()`
  （`plugins/README.md`、`docs/PLUGIN-SPEC.md`、`docs/NAVIGATION.md`）与写路径规则
  `is_plugin_file_path()`；`harness_tools._fs_read` 走白名单，`harness_guard` 对
  `fs_read` / `fs_write` 分别校验。
- 修复既有缺口：`fs_write` 此前可覆盖 `plugins/README.md`；现在只允许
  `plugins/<id>/<file>`，根文档与 `docs/**` 一律 `denied`。

## [Naming] 项目定名 Anka，厘清 AgentOS 与 PWA · 2026-10-17

- 项目名统一为 **Anka**：清理 `pwa-demo` 旧名（README / ARCHITECTURE 目录树根部、`web/package.json` 与 lock 包名改为 `anka-web`、`IDEA.md` 标题）。
- 文档重新界定三者：**Anka** = 项目名，**AgentOS** = 以插件为基本单元的 Agent 操作系统实现方式，**PWA** = 前端当前的交付形态（换壳不影响内核）。
- 界面与运行期旧名 `AgentOS` 改为 Anka：`web/index.html`（iOS 安装标题）、`server/app/main.py`（FastAPI title 与启动日志）、`agent_loop` 系统提示词、`DEPLOY.md` systemd Description；CHANGELOG 历史条目保留原文不改。
- 同步更新 `README.md`（新增术语分工表）、`PROJECT.md`（一句话定义与目标）、`ARCHITECTURE.md`（技术选型注明内核/壳/PWA 分层）、`AGENT.md`（`web/**` 描述）。

## [P2] 源码型 page 插件：现场构建 + 加载更新 · 2026-10-17

- `plugin_builder.build_recipe()`：按 `manifest.build` 执行 `steps`（无 shell、逐条超时、
  `requires` 预检、产物校验），失败返回 `E_BUILD_FAILED` 与步骤/日志尾。
- `page` 类声明 `build` 时 `dist/` 不入库：首次安装「构建并安装」先构建再写 ledger；
  新增 `POST /api/plugins/{id}/build`（同 `PluginManager.build` / `PluginService.build`）
  供插件管理页「加载更新」重跑构建。
- 扫描器允许 `build.output.entry` 产物暂时缺失（刚拉源码），`doctor` 标记
  `build_pending` 而非问题；page 入口 URL 追加产物 mtime，前端重挂 iframe 即拿新构建。
- `PluginInfo` 增加 `version/kind/requires_build`，已安装 page 插件也出现在插件管理页
  （`state=PAGE`），卡片展示版本并提供「加载更新」；`StateBadge` 支持 `PAGE`。
- `plugins/anka-quickdraw`：manifest 改为 `kind: page` + `build` 配方（不再声明
  `page.entry`，`dist` 不入库），新增 `PLUGIN.md` 说明构建、拉源码后加载更新与
  「提交后必须 bump version」的规则。
- 文档：`docs/PLUGIN-SPEC.md` §2.5/§3.2/§3.4、`plugins/README.md` §7 与
  `AGENT.md` §4.1 补充源码型 page 插件契约与「提交后必须 bump version」规则；
  `smoke.py` 的全 ACTIVE 断言排除无 fiber 的 page 类。

## [P1] 插件契约定型（manifest v2 / ledger / CLI）· 2026-10-17

- 新增 `docs/PLUGIN-SPEC.md`：manifest v2 字段表、`infra/app/page` 判定优先级、生命周期状态机与 FiberState 映射、稳定错误码表（含 HTTP）、v1→v2 兼容规则。
- 新增 `server/app/plugin_service.py`：扫描缓存、可安装清单、安装/卸载决策、前端应用清单、体检下沉；`PluginManager` 收窄为内核装载 facade（`available/install/uninstall/apps` 签名不变）。
- 新增 `server/app/ledger.py`：`server/data/ledger.jsonl` append-only 事件 + `ledger.snapshot.json` 快照投影，替代 `installed.json`（启动时幂等迁移并改名 `.bak`）；安装状态唯一事实来源。
- 新增 `server/app/cli.py`：`python -m app.cli doctor|verify|pack`，离线、`--json`、退出码 0/1/2；`verify` 含 build 命令白名单与后端子进程 import 冒烟，`pack` 产出带 sha256 的 `.anka`。
- 新增 `doctor --fix` / `PluginService.reconcile()`：清理「ledger 已安装但目录缺失」的幽灵记录（追加 `uninstalled` + `detail.reason=missing_dir`，保留审计），只做卸载方向修正。
- 扫描器：page 类 manifest 的缺省路由改为 `/app/<id>`，与无 `plugin.json` 的自动发现同形，补 manifest 不再改变既有深链；`plugins/anka-quickdraw` 补上 `kind: page` 的 manifest 作为 page 参照。
- `folder_scanner` 解析 `kind/build/permissions/page.entry` 并输出 `codes`（`errors` 保留）；M11「无 plugin.json 的静态页目录」行为不变。
- `plugins/demo` 上移为唯一官方示例（manifest v2 + `ping()` 往返 + 前端错误重试 + README）；`schemas` 只增 `kind/codes/requires_build/code` 字段。
- 验证：`verify demo` / `pack demo` / 安装-数据通道-卸载链路通过；`smoke.py` 改为备份/恢复 ledger。本地 `plugins/` 存在历史嵌套目录（`plugins/<id>/<id>/`），回归前需先上移。

## [Unreleased] Jot 缩略图生成与性能 · 2026-10-17

- 列表改为 480px JPEG 缩略图，点击后才请求原图/原片；前端生成、后端 FFmpeg 补生成、历史封面修复和秒传封面地址闭环。
- 小图缓存不再下载原图，接近视口时才加载；服务端补生成需要 FFmpeg，缺少解码器保留原文件并明确报错。
- 更新架构及开发文档；验证与命令见 Jot 独立仓库 README/tests。

## [Unreleased] Android 返回与 Jot 媒体恢复 · 2026-10-17

- 系统返回复用已有历史记录，避免 pop 后 push 导致 Chromium 跳过；切应用同步底部边界 URL。
- Jot 原图预览、组件独立 URL 生命周期、前台恢复重试、附件地址修复、保留失败同步队列及下拉刷新（详见插件独立仓库）。
- 插件 callApp 支持可选 AbortSignal，Jot 同步请求超时可恢复。
- 本轮仅进行构建；未运行自动化测试，Android/iOS PWA 手势、熄屏恢复待真机验收。

## [Unreleased] 应用内部返回与插件导航契约 · 2026-10-16

- 壳层统一维护浏览器返回边界与每应用逻辑路由栈：Dock 切 A→B 后返回保持 B，内部页面可退回，根页面不切到其他插件；刷新复用边界。
- `uiCtx.navigation` 新增应用切换、内部导航、返回处理器注册与 hash 镜像；弹层优先；卸载清理处理器与导航位置。
- 控制台手机二级页面、Dock 展开、后台任务气泡、创造模式接入统一返回；后台任务与创造模式跳转使用统一应用切换。
- Jot（独立仓库）接入内部栈与深链恢复，移除独立顶层 popstate；图片/视频预览与动作面板优先关闭，录音返回先停止保存；宿主等待异步 setup 并执行卸载 teardown。
- 开发契约写入 `AGENT.md`、`ARCHITECTURE.md`、`PROJECT.md` 与 `docs/NAVIGATION.md`；新增隔离浏览器导航回归脚本。
- 验证：宿主与 Jot 构建通过；Chrome 开发源码/生产构建导航回归通过（应用隔离、内部栈、深链、连续返回、弹层、实际卸载重装）；生产 SW 激活与 manifest 可读；390×844 / 1440×900 界面检查通过。
- `tsc --noEmit` 与 HEAD 原始版本对照，仍为既有的 Vue 模块声明/注册类型等错误，无本次新增错误。Android/iOS 已安装 PWA 系统手势、真实录音保存待真机验证；任意 iframe 内部返回尚未接入。

## [M18.1] 登录跳转修复（dev 代理缺失 + redirect 脏值死循环）· 2026-10-12

**背景**：本地 dev 打开 `localhost:5173` 陷入无限重定向（地址栏 `redirect=%2Flogin%3Fredirect%3D…`
逐层嵌套、页面黑屏），且**登录成功后仍停在登录页**。

**根因**：dev 只代理了 `/api`，`/login` 被 Vite 用 SPA 兜底返回 `index.html` → 壳发现未登录
→ 又跳 `/login?redirect=<当前URL>` → 当前 URL 本身就是 `/login?…` → 自引用嵌套。

### 修复
- **`web/vite.config.ts`**：dev 代理补 `/login`（根因）。生产不受影响——登录页由后端直出
- **`web/src/main.ts`**：未登录跳转前先判断是否已在 `/login`，是则只报错不再跳，
  从源头杜绝 redirect 自引用
- **`server/app/auth.py`**：
  - 新增 `_safe_redirect()`（Python）与 `safeRedirect()`（登录页 JS）：只接受站内绝对路径，
    拒绝 `//evil.com`（**顺带修掉一个开放重定向**）与指回 `/login` 的脏值
  - **已登录访问 `/login` → 302 回应用**，不再出现「登录成功却停在登录页」
  - 登录页响应加 `Cache-Control: no-store`；前端 `replaceState` 当场清洗地址栏脏 URL

### 顺带核实（非代码问题）
- WS 鉴权与代理链路正常：带 cookie 握手 101、不带 403；已登录打开 `/app/quickdraw`
  其 iframe（同源、无 sandbox）WS 正常加入房间
- 日志中持续 403 的 quickdraw 连接来自**无有效会话的旧标签页**（不同 origin 的 cookie
  jar 不通用，如 `127.0.0.1` vs `localhost`），关闭旧标签即止

## [M18.0] 应用层会话鉴权（公网部署安全前提）· 2026-10-12

**背景**：内核含 `tool-bash`（Agent 可执行 shell 命令），公网裸暴露 = 任何人可 RCE；
原 DEPLOY 建议的 Caddy basic_auth 在 iOS 独立窗口（standalone PWA）有兼容坑且体验原始。
拍板：本服务内置应用层会话鉴权（方案 B），Caddy 只保留 TLS/限流。

### 新增
- **`server/app/auth.py`**：零新增依赖（标准库 pbkdf2/hmac/base64）
  - 账号存 `~/.anka/users.json`（`ANKA_USERS_FILE` 可覆盖；rsync 部署不会覆盖项目外账号）
    ，pbkdf2_sha256 哈希、权限 600；签名密钥 `~/.anka/auth_secret` 首次自动生成
  - 会话 = 自包含 HMAC 签名 cookie（HttpOnly + SameSite=Lax + 30 天；HTTPS 自动 Secure）
  - 路由：`POST /api/auth/login`、`POST /api/auth/logout`、`GET /api/auth/me`（恒 200，username=null 表示未登录）
  - **双层防爆破**：单账号 5 次失败锁 10 分钟；**单 IP 100 次失败封 24 小时**
    （`ANKA_ACCOUNT_MAX_FAILS` / `ANKA_IP_MAX_FAILS` / `ANKA_IP_BAN_SECONDS` 可调）
  - CLI：`python -m app.auth adduser <name> [password]` / `deluser` / `list`
- **后端直出登录页** `GET /login`（深色玻璃拟态内联样式）：登录发生在 SPA 之外，
  成功后 `location.replace()` 整页进入应用——彻底避开前端路由与懒加载模块状态竞态
- **保护范围**：`main.py` HTTP 中间件拦截全部 `/api/*`（含 SSE 对话流）与 `/plugins/`、
  `/plugin-dist/`；放行 `/api/auth/*`、`/api/health`、壳静态资源；
  未登录的页面导航由 `spa_fallback` 直接 302 到 `/login?redirect=…`（连空壳都不闪）
- **WS 握手单独校验**（HTTP 中间件不覆盖 WebSocket）：`sync_api.py` accept 前验证 cookie，
  失败 close 4401
- **前端**：`useAuth`（`/api/auth/me` 探测 + 登出）、路由守卫（未登录整页跳登录页）、
  `api.ts` 401 统一处理（跳过 auth 接口与登录页，防循环）、
  `shellBoot.ts`（登录态壳初始化：插件清单/首页偏好/run/会话/WS）、
  控制台「关于」新增账号卡与登出按钮
- **SW 排除**：`/login` 加入 `navigateFallbackDenylist`——否则 SW 会用缓存的 SPA 壳顶掉登录页
- 回归修补（code-explorer 核查发现的缺口）：SSE 流 401 与 shell WS 异常关闭时
  停止重连并回登录页（原先会无限空转重试）

### 变更
- `DEPLOY.md` 第 6 节重写：basic_auth → 应用层鉴权（adduser 流程、`~/.anka` 运维、
  systemd 用户须有 home、Caddy 只留 TLS+限流）

### 验证
- 接口：`/api/health` 200、`/api/sessions` 401、`/plugins/*` 401、`/chat` 未登录 302 → `/login`
- 封禁：单 IP 3 次失败（测试阈值）后**正确密码也被拒**（429 ip_banned）
- 浏览器双端：未登录落静态登录页（0 报错）→ 登录 → `/chat` 且插件全部加载 →
  WS 握手成功 → 关于页登出 → 回登录页

## [M17.13] 更新控制：本地自动检查开关 + 强制刷新 · 2026-10-10

**需求**：默认不主动检查更新，由本地设置决定是否自动检查；配置存在本机，
主动更新后不被替换；另加一键强制刷新。

### 新增
- **自动检查更新开关**（控制台 · 客户端 · 更新）：`agentos.update.auto` 存 localStorage
  （origin 存储，SW 更新/清缓存均不触碰 → 配置永不丢失），**默认关**；
  关闭时 SW 巡检与版本轮询全部静默，开启即检查一次并恢复定时/切前台巡检
- **强制刷新按钮**：两步确认（3s 内再次点击执行）→ 清全部 Cache API +
  注销 SW + 完整重载；与 M17.10 不可恢复兜底共用同一个 `forceRefresh()`；
  只清缓存不动 localStorage，本机设置保留
- 手动「检查更新」不受开关约束，任何状态可用

### 验证
- 默认关：加载后 0 次 /api/health 巡检请求；开开关 → 立即检查 + 偏好写入
- 强制刷新：两步确认 → 重载后 SW 重新 activated、`agentos.update.auto` 仍在
- 控制台 0 报错

## [M17.12.1] 首页跳转延迟修复（移动端 1~3s 停留空态）· 2026-10-10

**问题**：M17.12 把 `await ensureHomeApp()`（一次 /api/settings 网络往返）放进了
EmptyHome 跳转关键路径，移动端冷启动会白等 1~3s 并闪现「你的 AgentOS 还是空的」误导页。

### 修复
- `main.ts` bootstrap 起始即与 `syncAppPlugins` **并行**发起 `ensureHomeApp()`，
  挂载完成时偏好已解析，跳转回到即时（网络请求移出关键路径）
- EmptyHome 解析期间只显示 spinner，不再闪现空系统误导内容（慢网络兜底）
- 验证：设置首页为 tetris 后打开 `/`，无空态闪现、无停留，直接落地 `/tetris`

## [M17.12] 首页设置：自选启动应用 · 2026-10-10

**背景**：打开 PWA 默认硬编码跳「对话」，无法把笔记/游戏等应用插件设为第一入口。

### 新增
- **首页设置面板**（控制台 · 通用 · 首页，`system/settings/sections/HomeSection.vue`）：
  列出全部 dock 应用（系统应用 + 已安装应用插件）单选，含「默认」清除项；
  点击即存（乐观切换 + 失败回滚 + toast），无确认按钮
- **首页偏好存储**：后端 `data/settings.json` 的 `home_app` 字段，走既有
  `GET/POST /api/settings`；改动经 M17.10 的 `settings-changed` WS 广播，各终端即时同步
- **启动解析**（EmptyHome）：偏好应用 → 对话 → 首个 dock 应用 → 停留空态页；
  偏好指向已卸载应用时提示一次并回退，不会卡在空页

### 变更
- `registry` 导出 `byId`，消除 EmptyHome / TopBar 等处散落的 `apps.find`
- `SettingsPayload`/`SettingsView` 只增不改加 `home_app`；POST 的 default_model 与
  home_app 合并为**一次 read-modify-write**（save_user_settings 覆盖整文件，分次写会互相踩掉）
- `useShellSync` 的 settings-changed 分支补「重载首页偏好」

### 验证
- 双端：桌面选「俄罗斯方块」→ `/` 跳 `/tetris`；恢复默认 → `/chat`；
  偏好指向不存在应用 → 警告 + 回退 `/chat`；移动端钻取选「clock」→ `/app/clock`
- settings.json 写入后 `default_model` 完好；控制台 0 报错

## [M17.11] 控制台 master-detail 化 · 插件管理并入设置 · 2026-10-10

**背景**：设置项将增多（用户/Agent/MCP/Skills…），Tab 分段不扩展；插件管理也不该是独立子页。
定稿 macOS 系统设置式 master-detail（设计稿 `design/settings-master-detail.html`）：
桌面侧栏 + 内容，移动端 iOS 钻取，声明式 sections 注册表承载未来扩展。

### 新增
- **设置项注册表**（`system/settings/sections.ts`）：新增设置项 = 注册表加一行 + 一个组件；
  未来 agent/mcp/skills 乃至插件贡献设置面板同此入口
- **SettingsView master-detail 重写**：桌面 240px 分组侧栏（通用/服务/集成 + 关于）+ 内容区；
  移动端整页分组菜单 → 右滑钻取（自带玻璃返回键，壳层 chrome 不参与）；
  路由 `/settings/:section?`（URL 即事实源，深链/刷新直达；桌面裸 /settings 落默认项，
  非法 section 回菜单）
- **section 组件**：外观 / 客户端 / 模型服务 / 关于（自原长页抽取）；
  「客户端」新增**版本与更新卡**（展示 __APP_BUILD__ + 手动检查更新 → `useAppUpdate.checkForUpdatesNow()`）；
  「模型服务」新增**默认模型下拉**（POST /api/settings default_model 的前端入口，
  保存经 M17.10 WS 广播同步各端）
- **PluginsManagerView bare 模式**：去 AppFrame 外壳/大标题/自带滚动，刷新按钮移入统计卡，
  嵌入「插件管理」section；装/卸/启停/侧栏分组/store 逻辑零改动
- **主题快捷切换**（`components/ThemeToggle.vue`）：控制台主页右上角日/月图标按钮
  （旋转微动画），桌面详情头部与移动菜单主页均有；外观 section 内正式开关保留

### 变更
- plugins-manager 独立 app 注册移除（`inDock:false` 本就无 dock 图标，现连子页也消失）；
  `/plugins-manager` → `/settings/plugins` 重定向；EmptyHome「浏览插件」改指；
  systemApps 自指条目修正
- Playwright 双端验证：桌面侧栏分组与 bare 嵌入、移动端菜单/钻取/返回、
  旧路由重定向、控制台 0 报错

## [M17.10] PWA 更新一致性（版本戳巡检 + 统一更新横幅 + shell 事件推送）· 2026-10-09

**背景**：服务器更新前端/后端版本后，各端 PWA（尤其 iOS/Android 后台切回不重载页面）不刷新，
需手动清缓存。根因有三：SW 只在导航时检查更新；autoUpdate 静默 reload 会打断进行中的
agent run；仅后端发版时 sw.js 不变，SW 机制天生不可见。
策略「一版本 · 两通道 · 一动作」：Pull 管代码、Push 管数据、代码级变化一次整页重载、
数据级变化 WS 局部刷新；不做插件 URL 版本化（NetworkFirst + 整页重载已保证取新）。

### 新增
- **SW 单点 prompt 注册**（vite.config + main.ts）：registerType 改 prompt、injectRegister
  改 null（消除双重注册）；「切回前台 + 60s 定时」主动 registration.update()
- **版本戳基建**：构建注入 __APP_BUILD__（git sha 回退时间戳）+ 写 dist/version.json；
  /api/health 下发 front_build（读 version.json，30s 缓存）/ api_build（git sha），版本单一来源
- **统一更新横幅**（system/useAppUpdate + components/UpdateNotice.vue）：sw/front/backend
  三来源同一 notify/apply；autoApply 保证点击后必然生效（4s 超时兜底 reload）
- **不可恢复兜底**：vite:preloadError（部署后旧 hash chunk 404）→ 清缓存 + 注销 SW + 强制 reload
- **shell 级 WS 推送**（composables/useShellSync + server/shell_events.py）：插件装卸/启停、
  settings 变更经 M16 通道（shell/main/__shell__ 房间）广播 → 各终端局部刷新不 reload；
  断线指数退避重连，重连即对账（插件清单 → 配置 → 会话 → runs）；
  SyncHub 补 broadcast/max_seq（顺带修复 PUT /api/sync/index 的现存调用缺口）
- DockBar 配置改共享态 shellConfig（settings 变更即时生效）；App.vue 启动对账补 refreshSessions

### 变更
- main.py spa_fallback：sw.js / index.html / manifest.webmanifest / workbox-* 返回 no-cache
- Health 模型只增不改加 front_build/api_build；启动日志记录版本戳
- 部署约定见 DEPLOY.md「更新一致性约定」

## [M17.9] 图片输入支持多张 · 2026-10-09

- 全链路多图：粘贴多图/「+」号多选（file input multiple）→ 预览条多缩略图（逐张移除）
  → `ChatRequest.images: list` → `agent_loop.run(images=)` vision content 数组多 image_url
  → 会话日志权威记录多图、投影 `SessionMessage.images`、气泡多缩略图渲染；
  截屏修改/创造模式同步适配数组签名；实测双图粘贴发送、vision 请求含 2 张 image_url

## [M17.8] 对话输入框「+」号添加图片（双端）· 2026-10-09

- 输入框左侧新增「+」附件按钮：唤起系统文件选择器（accept=image/*，移动端 = 相册/相机），
  选中即进粘贴共用的预览条 → downscaleImage 压缩 → vision 链路发送；
  隐藏 file input，选中后重置 value（可连续选同一文件）；桌面 + 移动双端实测

## [M17.7] 对话输入框支持粘贴图片 · 2026-10-08

- 输入框 `@paste` 捕获剪贴板图片 → downscaleImage 压缩（宽 ≤1600 JPEG 重编码）→
  预览条（缩略图 + 移除）→ 随下一条消息走既有 vision 链路（与截屏修改同管线）；
  placeholder 动态切换、有图即可发送、空文案兜底「请根据这张图片进行修改」

## [M17.6] 对话页头部精简 · 2026-10-08

- 删除「Agent 对话」标题与「inject: llm, tools · provide: agents」契约文案；头部改为
  右上角 1/3 宽圆角胶囊，只保留模型选择器（对话区因此更宽）

## [M17.5] 截屏修改上下文精简化（插件标识取代 DOM 摘要）· 2026-10-08

**背景**：整屏 DOM 摘要全是 meta/link/通用 div 噪音（还会把浮层自身包进去），对模型无价值；
模型真正需要的是「这是哪个插件、文件在哪」。

### 变更
- **消息组装**（CreateModeOverlay）：上下文从 DOM 摘要改为插件标识——经应用注册表按当前路由
  解析出 app：`[截屏修改 · 插件 tetris（俄罗斯方块）· 文件根目录 plugins/tetris/ · 选区…]`；
  非插件界面给出明确提示（可写区仅 plugins/ 下应用插件）
- **气泡分层显示**（ChatView）：截屏修改消息解析为元信息行（10px mono 小字）+ 干净指令气泡，
  布局 = 截图 → 插件信息 → 指令；兼容剥离历史消息里的旧 DOM 摘要
- 删除 `summarizeRegion` 死代码（screenCapture.ts 只留截屏与裁剪）

## [M17.4] 后台任务指示条替代过程悬浮窗 · 2026-10-08

**背景**：M17.3 后对话页已有收纳式过程展示，AgentProcessPanel 悬浮窗与其冗余（且遮挡内容）。
拍板：删除悬浮窗，换 DeepSeek 同款**顶栏指示条**——跨页可见性保留，冗余去掉。

### 新增
- **BackgroundTaskIndicator**（`components/BackgroundTaskIndicator.vue`）：全局 fixed 顶部
  居中玻璃胶囊「N 个后台任务运行中」（spinner + 计数，safe-top 适配，z-[55] 低于创造模式浮层）；
  仅在**有活动 run 且不在对话页**时显示；点击展开气泡：每个 run 的标题、当前步骤一行
  （思考中…/正在运行命令 · cmd，取 steps 尾条）、耗时（展开态才驱动 1s 计时）、
  终止、打开对话（loadSession + push /chat）；外点收起

### 删除
- AgentProcessPanel.vue 悬浮窗（拖拽窗口 + 完整步骤流列表）

### 保留
- useChat run 订阅模型零改动：服务端常驻、断连不取消、断线重连续传、刷新重挂；
  对话页内过程展示（M17.3 ToolGroup 折叠摘要）不变

## [M17.3] 对话过程收纳（对齐 DeepSeek Harness 前端）· 2026-10-07

**背景**：工具调用的参数与全量结果逐条铺开，占满屏幕没法看。对齐 DeepSeek Harness：
**中间过程收纳一行摘要，最终回答正常气泡**。

### 新增
- **ToolGroup 组件**（`system/chat/ToolGroup.vue`）：连续工具块收纳为单行——
  进行中「正在运行命令 · npm run build」（spinner），完成后按出现顺序去重计数
  （「执行了命令，读取了 3 个文件，修改了 2 个文件」）；点击展开明细：
  每工具一行（动作 · 参数摘要），结果折叠进 max-h-32 滚动区并 2000 字截断
- `ChatView` 渲染改为分段：连续 tool 块归组 → ToolGroup，文本仍为气泡

## [M17.2] 创造模式 v2：dom-to-image 保真截屏 + 截图上框选 · 2026-10-07

**背景**：M17.1 的 getDisplayMedia 路线需要屏幕录制授权（不友好）且浮屏小窗形态被否；
M17 初版 html2canvas 截屏白屏（JS 自建渲染器丢弃 backdrop-filter、fixed 根容器定位错乱）。
拍板：恢复初版全屏浮层形态，截屏换成熟开源方案，附 DOM 结构摘要让模型拿到
「准确图片 + 结构上下文」。

### 新增
- **html-to-image 截屏**（`services/screenCapture.ts`，动态导入 17KB；dom-to-image 系列的
  活跃维护分叉）：计算样式全量内联 → SVG `<foreignObject>` → 浏览器原生排版引擎绘制，
  CSS 变量/渐变/暗色主题/图标全部保真，纯浏览器内零权限弹窗
- **截图上框选裁剪**：浮层内直接在截图上拖拽选区（品牌蓝虚线选框 + 清除按钮），
  选区按比例换算为页面 client 坐标（以 `<img>` 元素矩形为基准的往返恒等映射）；
  裁剪对已有 canvas 做 `drawImage` 子区域，零二次捕获；不框选默认整屏
- **DOM 结构摘要**：每条带图消息附带选区/整屏的元素结构摘要（tag.class+文本+尺寸，
  4000 字上限），摘要自动排除浮层自身

### 变更
- `useCreateMode` 状态机改为 off → capturing（进入即截屏）→ window（浮层）；
  进入手势不变（移动双指对角 / 桌面 Ctrl+点击左下角）
- 消息组装：`[截屏修改 · 当前界面 {route} · 选区(x,y,w×h)] {指令}` + DOM 摘要 + 图片，
  发送后关浮层跳对话页（恢复初版行为）

### 删除
- getDisplayMedia 像素捕获路线、浮屏小窗（CreateModeWindow）、独立框选层（SelectionLayer）、
  html2canvas 依赖

### 修复（截屏白边伪影根因 + 环境差异）
- **白边伪影**：该引擎家族序列化计算样式时丢失 border 宽度——Tailwind 预飞行的
  `border: 0 solid rgb(229,231,235)` 退化为 medium 灰边 → 全元素白色描边（图标也变方块）。
  捕获期注入归一化样式（禁用 border/outline/backdrop-filter，--line/--glass 替换为
  暗色底合成不透明色），截完即移除——桌面/移动双端实测零伪影
- **dev 模式截屏静默失败**：截屏库为动态 import，新装后未进 Vite 预构建缓存 →
  `504 Outdated Optimize Dep` 导入失败。`vite.config.ts` 加 `optimizeDeps.include`；
  失败原因不再吞进 console，toast 直接显示真实错误（环境差异可诊断）

## [M17] Run 常驻化 + 过程面板 + 截屏创造模式 + 安卓刷新拉伸修复 · 2026-10-07

**背景**：对齐一流代码 Agent（DeepSeek Harness / Pi durable harness）的前端交互与 loop 能力——
① 安卓真机刷新 PWA 界面被拉长、dock 图标被挤出屏幕；② 用户发消息后只见「…」，
看不到思考/执行过程，切走应用对话即中断；③ 需要「指着屏幕改界面」的创造模式。

### 新增
- **RunManager**（`server/app/run_manager.py`）：run 生命周期归服务端（借鉴 pi durable
  harness）——事件带 seq 缓冲、多订阅者分发、显式 cancel 令牌；完成的 run 保留 30 分钟供重放
- **`api/runs.py`**：`GET /api/runs`（活动 run 摘要，供刷新后重挂）、
  `GET /api/runs/{id}/stream?after=N`（SSE 先重放再续传，15s 心跳）、
  `POST /api/runs/{id}/stop`（唯一终止途径——**客户端断连不再取消**）
- **AgentProcessPanel**（全局悬浮小窗口，双壳挂载）：任何页面实时展示每个 run 的
  「思考 · 第 N 轮」与「工具执行」步骤流（耗时/结果/进度计数/经过时间），可打开对话、
  可终止；桌面端可拖拽，移动端 dock 上方胶囊点按展开
- **截屏创造模式**：移动端双指按住左下+右上对角、桌面端 Ctrl+点击左下角进入；
  html2canvas 截屏（动态导入不拖累壳层）→ 覆盖层输入修改指令 → 截图+指令以
  vision 消息发给 Agent（`ChatRequest.image`，OpenAI content 数组直通 TokenHub）
- `agent_loop.run` 新增 `image` 参数与 `status.thinking` 相位事件（过程面板数据源）

### 变更
- **`POST /api/chat` 契约变化**：不再返回 SSE，改为立即返回 `{run_id, session_id}`；
  worker 线程照旧执行，事件经 `run.emit` 缓冲广播
- **`useChat.ts` 重构为 run 订阅模型**：send → 启动 run → 订阅事件流；断线自动
  `after=游标` 重连续传；`restoreRuns()` 在 App 根挂载时重挂活动 run（自动回到进行中会话）；
  run 对象经 `reactive()` 代理（裸对象直改绕过响应式，气泡不实时更新的坑）；
  run 完成时现场气泡并入消息流（历史仍可从会话日志投影，无重复）
- **ChatView 移除「离开页面即终止」**：切应用/切路由/切后台/刷新均不中断执行

### 修复
- **安卓刷新拉伸（任务一）**：App 根 `h-dvh` → `fixed inset-0` 钉死视口，双壳根
  `h-dvh` → `h-full`，body `overflow:hidden` 禁掉文档流滚动（刷新滚动恢复无处生效），
  viewport 加 `interactive-widget=resizes-content`——页面在结构上不可能比屏幕长，
  dock 不可能被推出视口
- **消息「…」无进度**：过程面板逐步骤可见，气泡 token 级实时输出

## [M15] 对话 UI 真实化（多会话 · 多轮上下文 · 可终止）· 2026-10-04

**背景**：M13 接入真实模型后，对话 UI 仍是 Mock——初始消息、侧栏会话、失败兜底 `localEcho` 全是硬编码；且请求一旦卡住无法中止，UI 永久停在「…」。

### 新增
- **会话管理 API**（`api/sessions.py`）：`GET /api/sessions`（摘要列表，按最近更新倒序）、`GET /api/sessions/{id}`（UI 气泡历史）、`DELETE /api/sessions/{id}`；数据源即 session-log 的 append-only 日志
- **`session_log` 扩展**：`bind()/unbind()/new_session_id()`（chat worker 显式绑定会话）、`derive_messages()`（补上最终 assistant 回复，得到可续聊的 OpenAI 历史）、`session_messages()`（投影为 user/assistant+工具卡气泡）、`list_sessions()/delete_session()`
- **前端 `useChat.ts`**：模块级单例状态，ChatView 与两处 ChatSidebar 共享；真会话列表、切换/新建/删除、SSE 解析为有序 blocks（text/tool）、终止、错误呈现

### 变更
- **`agent_loop.run`**：新增 `history`（由会话日志投影的多轮上下文）与 `cancel`（`threading.Event`）；每 chunk 与每轮开头检查，置位即返回已产出文本并 emit `stopped`
- **`chat.py`**：接收 `session_id`（缺省新建）、绑定会话、投影 history；引入 `cancel` 事件，客户端断连（SSE 生成器关闭）时置位通知 worker 停下；首个 `session` 事件回传 session_id
- **`ChatView.vue`**：删除 4 条 Mock 消息与 `localEcho` 兜底；改真数据渲染（空态提示、工具卡、`whitespace-pre-wrap`）；发送中按钮切换为**终止**（`AbortController`）；卸载时中止在途请求
- **`ChatSidebar.vue`**：删除 3 条 Mock 会话；改真列表（标题/相对时间/悬停删除/当前高亮），移动端选中后自动收起抽屉
- **`smoke.py`**：新增会话投影、删除幂等、cancel 终止断言；`main()` 结束时清理本次冒烟新产生的会话（不再污染用户侧栏）；3b 改为不发真实网络请求的注册/解析校验

### 修复
- 每个请求都新建会话的缺陷（旧逻辑 `_is_continuation` + 无绑定）→ 显式 `bind` 后同一对话共用一份日志
- 「卡住没有结果」→ 前端可随时终止；后端 `cancel` 在下一 chunk 生效，不再永久转圈

## [M16] 画布多端实时同步（WebSocket + SQLite）· 2026-10-04

**背景**：项目要部署到服务器，quickdraw 画布插件要支持多端（多设备）状态同步；
拍板三条约束：**多客户端同时作画**（非单写者广播）、**一并支持持久化与回放**、**不做鉴权**。
实现基线复用 IDEA.md §3.11 的方案 A（通用内核能力），见下方目录结构。

### 新增
- **`sync-store` 插件**（`plugins/sync_store.py`）：SQLite 访问层。三张表 `sync_doc`（物化快照）/ `sync_log`（op-log，房间+文件内 `seq` 单调递增）/ `sync_index`（文件索引）。提供 `get_doc / save_doc / append_op / ops_since / max_seq / compact / get_index / save_index`。连接**按线程本地持有** + WAL + `busy_timeout`（内核跑在 worker 线程，SQLite 连接不可跨线程共享）
- **`sync-hub` 插件**（`plugins/sync_hub.py`）：Service 提供 `ctx.sync`。房间注册表 `{(app_id, room_id, file_id): set[ws]}`、`subscribe / unsubscribe / peers / publish / broadcast / snapshot / since / put_snapshot / compact`
- **`api/sync_api.py`**：WebSocket 端点 + 文件索引 REST（`GET/PUT /api/sync/index`）

### 变更
- `settings.py`：新增 `SYNC_DB`（`server/data/agentos.db`）、`SYNC_LOG_KEEP`、`SYNC_MAX_MSG`、`SYNC_MAX_POINTS`；`PLUGIN_CONFIG` 注册 `sync-store` / `sync-hub`
- `main.py`：挂载 `sync_api` 路由
- `web/vite.config.ts`：dev 代理补 `'/ws'` 且 `ws: true`（原配置只有 `/api`，WS upgrade 不会被代理）
- `plugins/quickdraw/apps/app/src/main.js`：新增 `sync.js`，把持久化目标从 localStorage 换成网络

### 协议

**C→S**：`hello{room,file,since}` · `doc{file,diff,client_id}` · `snapshot{file,snapshot}` · `index-get` · `ops-get{file,since}` · `ping`
**S→C**：`hello{room,file,rev,snapshot,peers}` · `doc{file,seq,client_id,diff}` · `ack{file,seq}` · `snapshot-ok{file,rev}` · `index{rev,payload,client_id}` · `index-ok{rev}` · `ops{file,ops}` · `pong` · `error{message}`

**回声抑制**：广播带发起者 `client_id`，发起者丢弃自己那条（其余客户端 `applyDiff(diff,'remote')`，不进本地 undo 栈）。

### 目录结构

```
server/app/
├── settings.py                     # [MODIFY] SYNC_DB / 日志阈值 / PLUGIN_CONFIG +2
├── main.py                         # [MODIFY] 挂载 sync_api
├── api/
│   └── sync_api.py                 # [NEW] WS 端点 + 文件索引 REST
└── plugins/
    ├── sync_store.py               # [NEW] SQLite 访问层（3 表 + 压缩）
    └── sync_hub.py                 # [NEW] Service（ctx.sync）房间/定序/广播

web/vite.config.ts                      # [MODIFY] proxy 补 /ws + ws:true
plugins/quickdraw/apps/app/src/
├── sync.js                         # [NEW] 同步客户端（发布/应用/重连）
└── main.js                         # [MODIFY] store.listen → sync
```

## [M13] TokenHub 真实模型接入（13 模型 · 凭据 seam）· 2026-10-04

**背景**：把 Fake LLM（Echo）升级为真实模型——腾讯云 TokenHub（Code Plan）的 OpenAI 兼容端点，13 个模型 ID 全走同一端点，架构上兑现「预留 LLM adapter 插座位」。

### 新增
- **`llm-tokenhub` 插件**（`server/app/plugins/llm_tokenhub.py`）：TokenHubAdapter 用 httpx 同步流式 POST，逐 chunk 解析 SSE（`delta.content`→`text_delta`、`delta.tool_calls`→`tool_call`），**不物化整条流**。13 个模型 ID 前缀注册进 `ctx.llm`，内核零改动
- **凭据 seam**（`settings_api.py` + `settings.py`）：`GET /api/settings` 只回脱敏 `sk-tp-***`（`masked_api_key`）；`POST` 只写不回读；Key 存独立 `server/data/credentials.json`（与 settings 分离）；adapter **每次请求解析 Key**（`get_api_key`：env 优先、文件兜底），轮换后下一请求即时生效
- **13 模型清单** `TOKENHUB_MODELS`（ID 全小写）：`tc-code-latest`（默认）/ `deepseek-v4-flash-202605` / `deepseek-v4-pro-202606` / `minimax-m2.7` / `minimax-m3` / `glm-5` / `glm-5.1` / `glm-5.2` / `glm-5.3` / `glm-5.3-flash` / `hy4-preview` / `kimi-k2.7-code` / `kimi-k3`；`DEFAULT_MODEL` 服务端持久（`settings.json`）

### 变更
- **`agent_loop.py`**：`run(..., model)` 透传；`ctx.tools.defs()` 取 OpenAI 工具定义传给 `stream(..., tools=...)`；assistant 消息（含 `tool_calls`）与 `tool` 消息（带 `tool_call_id`）回填；支持 system prompt
- **`tools_runtime.py`**：新增 `defs()` 返回 `[{type:'function', function:{name,description,parameters}}]`；`tool_bash.py` 补 `parameters` JSON Schema
- **`llm_logger.py`**：改惰性 `yield from next_fn()`，不再 `list(stream)` 破坏流式
- **前端**：ChatView 顶栏模型下拉（localStorage 即时 + `POST /api/settings` 服务端持久）；Settings 增「模型服务」分区（Key 脱敏输入 + 连通性测试）；`api.ts` 补 `settings/saveSettings/testConnection`

### 兜底
- 无 Key 时 `llm-tokenhub` 返回「未配置 API Key」提示；Echo 仍在——真实模型与回声双轨并存，配置即切

## [M14] Harness 自我插件开发（护栏 · 无重启 reload · 会话日志）· 2026-10-04

**背景**：参照 DeepSeek Harness 的 self-improvement 模式，让 Agent 在对话中开发/更新/验证/回滚自己的 app 插件——改动可验证、可回滚、风险隔离。

### 新增
- **`harness-tools` 插件**：`fs_list/fs_read/fs_write`（写前自动备份 `.plugin-backup/<id>/<ts>/`）、`plugin_scaffold`（脚手架生成 plugin.json + server/main.py + web/index.js）、`plugin_verify`、`plugin_install/uninstall/reload/list`。**`plugin_verify` 升级为隔离试载**：子进程 `import` + 一次性 `_Any` 上下文跑 `apply()` 冒烟，通过才允许 install，不污染主进程
- **`harness-guard` 插件**（`tools/pre-execute` 单调守卫）：拒绝 `plugins/` 之外路径、拒绝 `server/app/plugins/`（infra）与护栏/日志/审批源码、bash 危险命令黑名单——**一旦 denied 不可被后续放行**
- **`session-log` 插件**：append-only JSONL（`server/data/sessions/`），hook `llm/stream` 与 `tools/post-execute`，记录 user/assistant（内嵌完整流）/tool_call/tool_result；`derive_messages()` 从日志投影模型历史——「模型可见即已记录」的权威事件源

### 变更
- **无重启 reload**：`folder_loader.evict_module()` 模块驱逐 + `PluginManager.reload_plugin()` 备份→级联卸载→摘 meta/fiber→重载→失败回滚；`deps.kernel_rlock`（`threading.RLock`）跨线程串行化内核变更
- 可编辑边界显式化：可编辑区 = `plugins/`（app 插件）；不可编辑区 = 评估器/审批/日志/护栏/回归集（`server/app/`，Agent 经 fs_write 无法触及）

### 验证
- `scripts/smoke.py` 扩充至 10 个 infra 插件断言 + harness 工具全链路（scaffold→verify→install→reload→uninstall）+ 护栏越界拦截 + session-log 投影，全部通过

## [M12] 移动端壳 UI 全面优化（顶部空栏 / dock 重做）· 2026-10-04

**背景**：手机上打开 quickdraw 等 page 类应用，连出四个体验问题，顺带把 dock 整体重做。

### 修复（四连）
1. **顶部空白条**：`TopBar` 在 page 应用页是永久空白（无返回键、标题只在滚动后出现，而 iframe 页永不滚动）。修复：`AppMeta` 新增 `fullscreen` 标记（page 类注册时置真，首页空态同理）→ `MobileShell` 对 fullscreen 路由**不渲染 TopBar、不留任何顶部空位（含 safe-area）**，dock 之上整块区域完全归应用自己。
2. **iPad 与 Mac/Win 显示不一致**：iPad 竖屏（768px，含 mini 744px）原命中移动壳。修复：`useBreakpoint` 移动壳阈值改为 `max-width: 639px`（仅手机竖屏）→ **iPad 一律走桌面壳，与 Mac/Win 完全一致**，移动壳的 TopBar/模糊问题在 iPad 上不复存在。
3. **dock 不对齐 + 触发 iOS Home 白线手势**：旧 dock `h-[46px]` 定高里塞 `safe-bottom` 内边距（border-box 把内容挤到 ~12px），且 `bottom-2` 贴着 Home 指示条手势区。修复：dock 改为 64px 胶囊、**整体抬到 `safe-area-inset-bottom + 10px` 之上**。
4. **iOS 拖动 dock 导致整页变形**：`overflow-x-auto` 的 iOS 弹性滚动发生滚动链传导。修复：分页 + `scroll-snap` + `overscroll-behavior: contain` + `touch-action: pan-x` 三件套锁死。

### 追加（同日）
- **顶栏按需渲染**：dock 应用（对话/设置等，自带页头）与全屏页一律不渲染 TopBar、不留 `pt-14` 空位——只有非 dock 系统页（如插件管理，需要返回键）才出现顶栏
- **iOS「莫名出现浏览器栏」定性**：那不是页面触发的（全仓无 `navigator.share`/`window.open` 调用）——顶部 X+域名、底部分享/刷新工具栏是**宿主浏览器**（Safari / 各 App 内置浏览器）画的 UI，页面代码无法去除。两张截图的真实差异是**启动方式**：主屏图标启动 = standalone（无浏览器栏，对话那张）；通过链接在浏览器内打开 = 带栏（设置那张）。代码侧兜底：非 standalone 时 toast 提示一次正确打开方式（每会话一次）

### dock 重做（设计拍板）
- **三行同轴布局**：翻页点（顶轨）/ 图标（中行）/ 当前应用指示（底轨）。两条轨道与图标滚动区**同宽同轴**，指示点按槽位百分比定位、切换时平滑滑动——翻页进度与选中指示天然上下对齐
- **分页吸附**：每页 `maxVisible` 槽位（内核 `/api/config` 下发），横向 snap 翻页，圆点可点击跳页
- **全部应用 = dock 上滑拉伸展开**（拍板，取代独立抽屉）：从翻页点/图标区**手势上滑**，整个胶囊向上拉伸成**半屏**应用网格（含未进 dock 的系统页）；装不下时**上下翻页**，**左侧竖向进度点**指示/跳页。无标题、无 X、无九宫格按钮——手势即全部交互；把手下滑 / 点遮罩 / Esc / 打开应用均可收起
- **更大底部安全边距**：`safe-area-inset-bottom + 16px`，远离 iOS Home 白线手势区
- **应用专属色相**：page 类应用图标全是 package 蓝方块 → 按 id 哈希映射 HSL 色相，每个应用一枚专属渐变瓷贴；系统插件保留品牌渐变
- **桌面 dock 定稿（原版外观 + 三能力）**：58px 胶囊/瓷贴/tooltip/内容自适应宽度全部保持原样；每页图标数**完全按浏览器宽度测算**（`92% 视口宽`、1000px 兜底防超宽屏、槽位 42px、resize 实时重算）——上限只约束分页态宽度，应用数 ≤ 容量时胶囊始终按内容收紧，不会变长条；超容量时 58px 总高不变（py 微调挤出 7px 顶轨圆点）+ snap 整页 + **点胶囊左右 22% 空白翻页**；**点顶轨空白向上展开**全部应用（与移动端同款半屏面板，桌面 6 列）
- **桌面胶囊宽度塌缩 bug（playwright 实测确诊）**：重写后胶囊内容层全部 `absolute inset-0`（高度过渡交叉淡化），`width: max-content` 对全绝对定位子元素计算出 **2px**（只剩边框）→ 图标从页面中心点向右溢出渲染，即截图中的"错位"。修复：胶囊宽度显式计算——非分页折叠态 `42n+14px`（瓷贴+间距+内边距），分页/展开态 = 上限宽。实测 1440 视口：navWidth 460、navCenter 720 = 视口中线，分页 2 页 ✓
- **两段式布局（硬性要求）**：桌面/移动两壳都改为「上内容区 + 下 dock 专属条」——DesktopShell 去 `pb-[70px]` 与 absolute 悬浮、MobileShell 去 `pb-88` 与 fixed 悬浮；dock 视觉位置与旧版等价，但内容任何时刻不再滑到 dock 背后（桌面设置页卡片被压住的问题根治）
- **dock 三态：收起成 iOS 式白线**：移动端**下滑手势**（与上滑展开对称成对）或点底边触发区（桌面悬停浮现向下箭头提示）→ 胶囊下滑淡出、缩成一根 136px 白线（主题自适应色），dock 条高度 74/72 → 22px、**内容区自动变高**（沉浸式）；**点白线或 dock 区任意空白恢复**。白线延迟 80ms 淡入更顺滑，命中区 150×20px，悬停加宽提亮。桌面/移动同款
- **手势状态机单步性（bug 修复）**：一次触摸只允许一个状态迁移（`gestureDone` 消费标记）——此前下滑收起展开态的同一根手指会继续冒泡到 nav 级手势，"展开→dock→收纳线"一次滑动连锁两级跳。状态链严格为：dock ⇄ 上滑/下滑 ⇄ 展开应用/收纳线，收纳线支持上滑恢复。390×844 CDP 触摸回归：把手下滑后停在 72（不连锁）、收纳态 doc=视口零溢出、上滑恢复 ✓
- **壳层布局不变式（安卓真机溢出加固）**：两壳根加 `overflow-hidden`、`main` 显式 `min-h-0`——安卓真机曾报"收纳线态页面比屏幕长、图标沉到屏幕下"，但 390×844 实测各稳态布局全部正确（无法复现），属真机过渡时序类问题；加固后任何子元素异常只被裁剪，dock 在结构上不可能被推出视口

### 经验
- 移动壳的"空白/模糊"先怀疑**空 glass 面板**（backdrop-blur 会糊掉一切）
- iOS 上任何底部固定元素都要把 `safe-area-inset-bottom` 当**定位偏移**而不是**内边距**用，否则定高元素被挤变形
- iOS 弹性滚动链条：`overflow` 容器不戴 `overscroll-behavior: contain`，整页都会跟着 rubber-band

## [M11.1] excalidraw 接入踩坑实录（page 类插件三大坑）· 2026-10-01

**背景**：把 excalidraw 0.18.1 官方 dist（完整 React SPA 构建产物，含 monorepo 源码 35MB tarball）直接丢进 `plugins/excalidraw/`。无 `plugin.json` → M11 page 降级自动识别 OK，但从「能识别」到「PWA 里能用」连踩三坑。构建本身不慢（壳前端每次 ~1.8s），耗时全在逐层定位。

### 坑 1：构建产物绝对路径 vs 挂载前缀（白屏）
- **症状**：iframe 打开了，但全白。直接访问 `/plugins/excalidraw/dist/index.html` 也白。
- **根因**：excalidraw 构建时 `base="/"`，`index.html` 里写的是 `src="/assets/index-*.js"`。挂上 `/plugins/excalidraw/` 后浏览器去**站点根** `/assets/` 找——而站点根 `/assets` 已被主应用挂载（main.py），插件的 JS 拿到 404。
- **修复**：伺服 page 类插件的 `.html` 时**改写 HTML**——注入 `<base href="/plugins/<id>/<dir>/">` + 把 `src="/X" href="/X"` 改写为 `/plugins/<id>/<dir>/X`（跳过 `/plugins/`、`/api/`、`http(s)`）。
- **关键点**：**dev 和 prod 是两套伺服，要各修一遍**——prod 是 FastAPI（`main.py serve_plugin_html` 路由，先于 `mount('/plugins')` 匹配），dev 是 vite 中间件（`vite.config.ts serveAppPlugins`）。只修一边会出现「8000 能开、5173 白屏」或反之。

### 坑 2：iframe sandbox 同源下零收益还拦功能（白屏）
- **症状**：路径改写后直连 URL 能渲染，但 PWA 壳里 iframe 仍白。
- **根因**：`WebViewPage` 的 `sandbox="allow-scripts allow-same-origin allow-forms allow-downloads"` 拦掉了 excalidraw 启动需要的能力（SW 注册/剪贴板/弹窗等）。
- **认知**：iframe 与宿主**同源**（`/plugins/...` 同端口）时，`allow-scripts + allow-same-origin` 组合**安全收益为零**（里面脚本本就能摸 parent DOM），sandbox 只剩兼容性破坏。
- **修复**：`WebViewPage.vue` 去掉 `sandbox`。iframe 保留——对 excalidraw 这种完整第三方 SPA（自带路由/全局 CSS/挂载 `#root`/自带 SW），iframe 是必须隔离，不能「直接套进壳 DOM」（挂载点冲突、全局 CSS 污染壳、SW 抢 scope、无法卸载）。

### 坑 3：SW navigateFallback 截胡 iframe navigation（多层内嵌，最隐蔽）
- **症状**：点几次插件图标，页面变成壳套壳套壳（每层一个 dock）。
- **根因**：workbox `navigateFallback: '/index.html'` 生成的 `NavigationRoute` 在 sw.js 里**注册顺序排第一**且无 denylist。iframe 加载就是 navigation 请求（`mode: 'navigate'`）→ 请求 `/plugins/snake/dist/index.html` 被它截胡，返回**壳的 index.html** → 壳在 iframe 里递归启动 → 在嵌套壳里点 dock → iframe 导航 `/app/snake` → 再嵌一层。
- **修复**：`vite.config.ts` workbox 加 `navigateFallbackDenylist: [/^\/api\//, /^\/plugins\//, /^\/plugin-dist\//]`。
- **注意**：旧 SW 仍在用户浏览器里跑，`autoUpdate` 换装需刷新一次（必要时强刷）。

### 经验（page 类插件接入 checklist）
1. 第三方 dist 丢进 `plugins/` 后，先 curl 其 `index.html` 看资源路径是相对（`./x.js`，免改）还是绝对（`/x.js`，依赖我们的改写）
2. 验证必须**双态**：dev（5173，vite 中间件）+ prod（8000，FastAPI）
3. PWA 异常先怀疑 SW：iframe 白屏/嵌套/旧内容，多半是 `navigateFallback` 或旧 SW 缓存，不是插件本身
4. 同源 iframe 不要加 sandbox；跨源 iframe（trendshift 类）才用 sandbox 白名单（见 M10.8）

## [M11] 任意文件夹即应用（page 降级形态）· 2026-10-01

### 新增
- **plugins/ 下无 plugin.json 的目录自动成为应用**：`FolderScanner` 降级探测 `index.html` / `dist/index.html` / `web/index.html` → page 类 manifest（id=name=目录名、icon=package、route=`/app/<目录名>`、order=100）；三种入口都没有则忽略
- 内核通用组件 **`WebViewPage.vue`**：page 类应用无 `setup(uiCtx)`，`pluginHost` 按 `AppInfo.kind='page'` 直接注册 WebViewPage（同源 iframe + §8.7 sandbox 约定）指向静态入口
- **同源红利**：page 页面可直接 `fetch('/api/...')` 调内核能力（clock 样例实测：显示「内核在线 · 插件 11/11 运行中」）
- **不支持自动 npm build**（拍板）：要求自包含静态页或作者提交 dist；需要构建的项目作者自行 build 后放入
- 样例：`plugins/clock`（单文件时钟）、`plugins/snake/dist`（分离资源贪吃蛇，演示 dist 形态）

### 变更
- `AppInfo` 增加 `kind: 'app' | 'page'`；`plugin_manager` 的 bootstrap/install/uninstall/enable/disable 增加 page 分支（page 无 fiber/meta：无启停语义、卸载即移出 installed）
- prod 新增 `mount('/plugins')` 伺服插件目录静态文件——page 类 **dev/prod URL 一致**（`/plugins/<id>/...`），无需 `.plugin-dist`

### 修复
- vite 插件中间件 mime 表缺 `.html`（返回 octet-stream 导致 iframe 不渲染）→ 补 `.html/.htm/.webmanifest/.ico`

### 验证
- `/api/apps`：clock/snake `kind=page`、route=`/app/<name>`、entry=静态路径 ✅
- dev（vite）+ prod（8001 --prod，FastAPI mount）双态渲染 clock（实时时间 + 内核 API 状态）与 snake（canvas+CSS 分离资源）✅；dock 图标默认 package ✅
- 注意：生产验证若见双 dock/路由错乱，为测试 profile 的 SW 旧缓存污染（换新 profile 即正常），非代码问题

## [M10.8] trendshift 防跳出（iframe sandbox 白名单）· 2026-10-01

### 变更
- trendshift iframe 加 `sandbox="allow-scripts allow-same-origin allow-forms"`——不给 `allow-popups`（拦截 target=_blank / window.open 新开页）、不给 `allow-top-navigation`（顶层 PWA 窗口永不可被导航走）
- 保留 iframe 自导航：trendshift 站内详情（/repositories/xxx）作为「当前应用」在 iframe 内打开；需要外链时右键新标签或工具条「新窗口打开」

### 验证（playwright）
- 站点在 sandbox 下正常渲染（body 7.5KB）；GitHub 外链点击 NO_POPUP、顶层 URL 不变；站内详情 iframe 内打开且渲染 Repository Details 页 ✅
- 实测备注：trendshift.io 页面内嵌 Google Ads/recaptcha 子 frame（站点自身行为）

## [M10.7] baidu「纯净」默认模式（后端代理去热搜）· 2026-10-01

### 新增
- **baidu 插件补后端**（`server/main.py`，零依赖用 urllib）：请求预置 `Cookie: hide_hotsearch=1`（百度「关闭热搜」的服务端开关）→ 删全部 `<script>`（广告/弹层/统计靠 JS 渲染，搜索表单是纯 HTML 不受影响）→ 注入 `<base href>` + 兜底 CSS；首页缓存 10 分钟，经 `GET /api/apps/baidu/state` 下发
- **改抓 m.baidu.com（手机版，iPhone UA）**：尺寸天然适配手机视口（390=390 无溢出）；百度对匿名请求时 SSR 时 CSR 渲染 feed，兜底 CSS 两种都盖住（`#wise-index-feed`/`[class*="index-banner"]`/`#s-hotsearch-wrapper`）
- 前端按用户要求**删除全部工具条**，只剩满屏纯净搜索 iframe（后端不可用时显示提示与新窗口链接）
- plugin.json 从「无后端」变为挂 backend——同名重装需重启后端（符合既有语义）

### 验证
- 后端 snapshot：626KB、`<script>` 0 个、base/CSS 已注入
- 浏览器：默认纯净模式热搜 `display:none`、搜索框/导航/logo 正常；提交搜索后 iframe 成功跳转百度结果页（contentDocument 变 null 证明跨域导航）；控制台 0 报错

### 安全说明
- 删除 script 的另一个目的：srcdoc 与宿主同源，若保留百度 JS 会拿到宿主页面权限——删脚本既纯净又隔离

## [M10.6] trendshift 插件 + 百度简洁模式 · 2026-10-01

### 新增
- **trendshift 插件**（`plugins/trendshift/`，第 7 个 App）：iframe 内嵌 TrendShift——GitHub 趋势/热榜聚合站（Live trending repositories，Daily/Weekly/Monthly/Yearly），实测允许内嵌（无 XFO/frame-ancestors）
- **baidu 简洁模式**：加「简洁/完整」切换，简洁 = `m.baidu.com`（百度移动版，天然无热搜榜与大广告位，实测可嵌）

### 边界说明
- 跨域 iframe 受同源策略限制，**无法直接删除对方页面里的广告/热搜节点**；「简洁模式」是换用百度自己更干净的移动版。要逐条剔除需插件后端代理重写 HTML（后续增强，也正是插件后端的价值场景）

### 验证
- playwright：/trendshift 完整渲染趋势榜、/baidu 简洁模式渲染移动版首页，dock 7 个应用，控制台 0 报错

## [M10.5] baidu 插件（iframe 内嵌 · 无后端插件首例）· 2026-10-01

### 新增
- **baidu 插件**：iframe 内嵌百度搜索（实测百度未设 `X-Frame-Options`/`frame-ancestors`，可嵌；其破框 JS 被跨域策略拦住）；工具条含「返回首页」（key 重建 iframe）/「新窗口打开」；**无 backend 字段**——验证纯前端插件也能走完整安装链
- 内嵌可行性实测结论（真实浏览器 iframe 探针）：百度 ✅；小红书 ❌（空白/登录墙）；github.com 全部页面 ❌（`frame-ancestors 'none'`）；可嵌的 GitHub 趋势替代站：**hellogithub.com ✅**、trendshift.io ✅、github.org.cn ❌

### 验证
- playwright：/baidu 页 iframe 完整渲染百度首页（搜索框/热搜可用），dock 第 6 个图标 ✅

## [M10.4] 手机 dock 瘦身 + 可配置上限 · 2026-10-01

### 变更
- **dock 高度 56→46px，去标签改纯图标**（iOS 风格，图标 32px，激活指示点保留），内容区相应加高（`pb-28→pb-24`）
- **dock 数量上限可配置**：`server/app/settings.py` 新增 `SHELL_CONFIG.mobile_dock_max`（默认 5，环境变量 `MOBILE_DOCK_MAX` 覆盖），经新增 `GET /api/config` 下发；`DockBar` 启动时拉取
- 超上限实现：每个应用槽位 `flex: 1 0 ${100/max}%`——≤N 个时均匀铺满，>N 个时第 N+1 个起横向滑动（右侧渐隐提示）；桌面分支不受影响
- 内容区底部预留与 dock 对齐：`main` 底部预留改为 `pb-[calc(54px+env(safe-area-inset-bottom))]`，精确等于 dock 占位——内容直接贴合 dock（滚动时从玻璃 dock 下方划过，iOS 式），滚到底无废白
- **桌面壳 macOS 化**：主窗口改为占满整个区域，`DockBar` 绝对定位悬浮压在窗口下沿（overlap 66px），消除窗口与 dock 的 flex 间隙——与 macOS「dock 悬浮于应用之上」同构；窗口内容滚动预留 70px 保证滚到底全部可见

### 验证（playwright）
- 390×844：dock 高 46、6 应用槽宽 71px（=1/5）、`scrollable: true`、0 标签；横滑后末位应用完全可见 ✅
- 1024×800：桌面 58px 胶囊居中不回归 ✅
- `GET /api/config` → `{"mobile_dock_max": 5}` ✅

## [M10.3] 笔记页手机端改版 · 2026-10-01

### 变更（仅前端，`plugins/notes/web/index.js`）
- **手机卡片 → 紧凑行**（~70px）：标题 + 单行摘要 + 标签·时间，一屏 5 条以上（原来 2 条）；桌面保持卡片流
- **左滑操作**替代常驻 pin/delete 图标：行左滑露出「置顶(琥珀)/删除(红)」，轴向判定不干扰纵向滚动，松手半程吸附；桌面保留 hover 图标
- **删除撤销**代替确认弹窗：删除后底部浮出「已删除「xx」· 撤销」5 秒，撤销经 `add_note` 恢复内容（无后端改动）
- **筛选吸顶**：搜索框 + 标签 chips 滚动时吸附在 TopBar 下方（`sticky top-14` + 毛玻璃），不再滚丢
- 视觉：tag chip 缩小一号、占位笔记（未命名）标题弱化为 ink-2 斜体、手机列表间距收紧
- 手机/桌面双分支模板拆分（原先共享一个模板混着 `isMobile` 三元）

### 验证（playwright 390×844 与 1440×900）
- 手机：紧凑行渲染、吸顶生效、CDP 真实触摸输入左滑 → `translateX(-116px)` 操作键露出 ✅
- 桌面：卡片流不回归；删除 → 撤销条出现 → 点撤销 → 前后端均恢复 5 条 ✅
- 教训：合成 `TouchEvent` 派发不可靠，触摸手势须用 CDP `Input.dispatchTouchEvent` 验证

## [M10.2] 手机端 dock 定位修复 · 2026-09-30

### 修复
- **手机 dock 布局失效**：`DockBar` 静态类写了 `relative`，移动分支动态类又给 `fixed`——同优先级的 Tailwind 工具类按生成顺序 `relative` 恒胜 `fixed`，导致手机端 dock 退化为文档流元素（`inset-x-4` 变成右移 16px、全宽溢出、失去悬浮）。修复：`relative` 移入 desktop 分支
- 手机 dock 内容 `justify-around` 均匀分布（全宽胶囊内靠左难看）

### 验证
- 390×844：`position: fixed`、x=16、w=358、距底 10px；6 应用均匀分布、标签清晰、当前项高亮（playwright 截图）
- 1024×800（桌面/iPad 分支）：`relative` 保留、胶囊居中（268px 宽居中误差 <2px），tooltip 定位前提未破坏

## [M10.1] calculator 插件 + 通道健壮性 · 2026-09-30

### 新增
- **calculator 插件**（`plugins/calculator/`，第 4 个 App）：前端按键拼接表达式，「=」经 `callApp` 发后端求值；后端 `safe_eval` 用 **AST 白名单**求值（仅数字与 `+ - * / // % **` 括号，拒绝 `eval`/任意代码），保留最近 10 条历史（`snapshot`/`calc`/`clear`）；已加入默认安装集
- Tailwind `content` 纳入 `../plugins/**/*.{vue,ts,js}`——此前插件 UI 类不生成 CSS（按键网格塌成一行即此因）

### 修复（通用通道，惠及所有插件）
- `api/apps.py app_call`：插件抛出的 `ValueError` → **400 + detail.message**（此前 500）
- `api.ts request`：错误优先透出后端 `detail.message`（插件可显示「表达式语法错误」等业务提示）

### 途中发现并修复
- Calc.vue 模板内跨行三元 `:class` 的 `'='` 字符串提前闭合属性引号（Vue Tokenizer `U+0027` 报错）→ 改为 `keyClass(k)` 函数绑定
- `toPy` 原为按键级查表，误用于整串表达式（`7×8` 未转换）→ 改全局替换；插件后端补 `SyntaxError → ValueError`
- 注意：`uvicorn --reload` 只监视 `server/app/`，改 `plugins/*/server/main.py` 需手动重启后端

### 验证
- curl：`1+2*3=7`、`(2+8)/4=2.5`、`2**10=1024`、`__import__("os")` 被 AST 白名单拒绝（400）
- playwright：`7 × 8 =` 全链路 → 显示屏 56、历史 `7*8=56`、dock 第 6 个应用、控制台 0 报错

## [M9] 插件前端生产管线（安装时编译）· 2026-09-30

### 新增
- **安装时编译**：`plugin_builder.py` 调 `web/scripts/build-plugin.mjs`（vite 程序化构建，内部 esbuild）把插件 `web/`（.vue/.ts/.js）编译为单文件 ESM，缓存 `.plugin-dist/<id>/index.js`；FastAPI mount `/plugin-dist` 伺服；`install()` 触发构建，`bootstrap()` 补齐缺失产物，`uninstall()` 同步清理
- **单 Vue 实例保证**：宿主 `vite build` external vue + `web/shared/vue.ts` 构建为 `dist/shared/vue.js`（`build` 前置 `build-shared.mjs`，含 `process.env.NODE_ENV` 与特性开关 define）+ `index.html` import map `"vue": "/shared/vue.js"`——宿主与插件的裸 import 解析到同一模块
- `run_dev.py` 非 `--prod` 时置 `AGENTOS_DEV=1`：开发态 entry 保持源码 URL（vite 中间件即时编译 + HMR），不做安装时构建；生产态 entry 优先 `/plugin-dist/`
- workbox：`/plugin-dist/` NetworkFirst（不预缓存）；`/shared/vue.js` 随主构建预缓存

### 移除
- M8 的 `postbuild: copy-plugin-web.mjs`（源码拷贝方案，无法处理 .vue/.ts）——删除脚本

### 修复
- 共享 Vue 首版构建缺 `process.env.NODE_ENV` define，浏览器报 `process is not defined`——已补并重建

### 验证
- 生产形态（`run_dev.py --prod`，:8001）：bootstrap 自动构建 3 插件；`/api/apps` entries 全部指向 `/plugin-dist/`；demo bundle 含裸 `import ... from "vue"`；浏览器加载 `/demo` 渲染正常、控制台 0 报错（playwright）
- 开发形态（:5173）：entry 保持源码 URL，demo 经 vite 即时编译渲染正常、0 报错

## [M8.2] 插件前端技术栈升级（Vue SFC + TS）· 2026-09-30

### 变更
- 插件前端从「纯 JS + h()」升级为 **Vue SFC + TypeScript**：入口 `web/index.ts`，界面 `.vue`（`<script setup lang="ts">`）。demo 插件为首例，新增 `types.ts`（uiCtx 结构类型）与 `shims-vue.d.ts`
- vite 中间件修复：`transformRequest` 改用**绝对文件路径** + **保留 SFC 子块 query**（`?vue&type=…`），`.vue/.ts` 即时编译真正可用；新增 `resolve.alias.vue`（插件与内核共享同一 Vue 实例）与 `server.fs.allow`（放行项目根）
- `plugin.json` 的 `ui.entry` 指向 `.ts`（scanner 对 `.ts` 入口的存在性校验不变）

### 决策（拍板写入 IDEA.md §3.10）
- 生产态采用**安装时编译**：install hook esbuild 构建插件 `web/` → 缓存产物 + FastAPI mount `/plugins`；弃浏览器运行时编译与作者预编译 dist。排期 **M9**；GitHub URL 安装（clone + 复用 install）排期 **M10**

### 验证
- `GET /plugins/demo/web/index.ts` 与 `Demo.vue` 均即时编译 200（Demo.vue 产物 import 宿主 `node_modules/.vite/deps/vue.js`，单实例）；`/api/apps/demo/state` 数据通道正常

## [M8.1] 切页白屏根因修复 · 2026-09-30

### 修复
- **切页永久空白**：根因有二——① `ChatView`/`PluginsManagerView` 是 Fragment 根（布局 div + Teleport），`<Transition>` 无法动画；② `mode="out-in"` 在本项目「动态路由 + 跨模块 plain object 组件」组合下 enter 被永久卡住（leave 移除后只剩注释占位，复现脚本：首次 `router.push` 后 RouterView 恒空）
- 处理：两个组件包单一根 div；路由过渡统一为**默认模式**（进出同时进行），`.page-leave-active` 绝对定位防堆叠；两条规则写入 AGENT.md 红线 #8/#9
- dock 移除悬停放大特效，选中仅显示指示点（未选中透明占位）；tooltip 改纯 CSS hover
- dev 模式 `main.ts` 自动注销残留 SW 并清缓存（修 dev SW 导致的旧壳混搭）；生产包重新构建
- 验证：playwright 12 连切 + 真实 dock 点击 + 手机视口全部正常，控制台 0 报错

## [M8] 壳层精修与 PWA 修复 · 2026-09-30（已完成）

### 变更
- **移除主窗口标题条**：主界面 = 应用区 + dock 上下两部分；主窗口圆角 28px → 16px；「插件管理」入口移入「设置」应用
- **「设置」进 dock**（首位，像手机设置 App）；手机 TopBar 右侧齿轮移除（仅保留非 dock 页的返回）
- **dock 缩小**：图标 44→36px（桌面）/26→22px（手机），高度 74→58px / 64→56px，指示点缩小
- **PWA「切换应用加载失败」修复**：根因是 dev SW 缓存旧壳——`devOptions.enabled` 关闭（SW 仅生产构建启用），Workbox 增加 `cleanupOutdatedCaches`；manifest 增加 `display_override: [window-controls-overlay, standalone]`。**已安装的旧 PWA 请卸载后从 http://localhost:8000 重新安装**（生产构建）

### 新增
- **git 插件目录约定**：第三方插件（如 comfyui/deepseek-harness 系）以独立 git 仓库放入 `plugins/`，内含 `server/`（python）+ `web/`（vue/ts 源码）；开发态 vite 中间件对 `.vue/.ts` 即时编译（transformRequest），生产态要求插件自带构建产物（`web/index.js` 纯 ESM）；启动时按 `installed.json` 自动加载
- **设置项归处约定**：全局设置集中在 dock「设置」应用；插件设置推荐后续以声明式 schema 注册进设置应用的插件分区（iOS 风格），当前阶段插件设置放插件自己页面内

## [M7] macOS 风格壳层重构 · 2026-09-30（已完成）

### 变更（交互模型修订）
- **布局权完全下放**：内核壳层只保留「底部 macOS 风格 dock + 主窗口」，主界面内左右分栏或全屏由各 App 自绘（取代 M6 的「内核渲染 per-app 工作栏」）
- 删除内核 WorkDrawer（手机抽屉）与 `registerSidebar` API、registry.sidebars；App 需要面板时用 Teleport 自绘
- dock 全面 macOS 化：悬浮玻璃胶囊 + 渐变圆角方块图标 + 悬停波浪式放大（1.35/1.18/1.06）+ 运行/活动指示点 + 桌面 tooltip + 超 5 横滑渐隐
- 主窗口：大圆角玻璃容器 + 极简标题条（App 图标+名称+插件管理入口），标题条以下整块归 App

### 新增
- `uiCtx.layout: { isMobile, isWide }`（内核共享 matchMedia 注入，插件零依赖判断形态）
- `uiCtx.components.BasePanel`（App 自绘左栏的统一玻璃容器）
- 各 App 自绘布局：对话（左会话栏/手机内部面板按钮+Teleport 面板）、插件管理（左分类栏/手机 chips）、笔记（左标签栏/手机 chips）、探索（左类型栏/手机 chips）、设置（全屏）

### 移除
- `components/WorkDrawer.vue`、`registry.sidebarOf/addSidebar`、各插件对 `registerSidebar` 的调用

## [M6] App 插件模型重构 · 2026-09-30（已完成）

### 变更（决策修订）
- **推翻** M0 决策「不做本地插件文件动态安装」——升级为支持动态安装/卸载的 App 插件模型
- 插件形态：扁平后端 `.py` → `plugins/<name>/` 前后端一体文件夹（`plugin.json` + `server/` + `web/` + `assets/`）
- 主系统空壳化：系统插件仅 对话 / 插件管理 / 设置（`system: true`，不可卸载）；不装应用插件 → EmptyHome 空态页
- dock = 已安装的应用；手机 dock 最多显示 5 个，超出横向滑动
- 桌面左栏重新设计：静态四条目侧边栏废弃 → 当前 App 自己的工作栏（无声明则隐藏）
- 手机工作栏：TopBar 左侧按钮触发的左侧抽屉（可收纳）

### 新增
- 后端：`folder_scanner.py` / `folder_loader.py` / `server/data/installed.json`；PluginManager 增加 discover/install/uninstall；`GET /api/apps`、`GET /api/apps/{id}/state`、`POST /api/apps/{id}/call`、`POST /api/plugins/{name}/install|uninstall`
- 前端：uiCtx 插件契约（vue/components/api 依赖注入，插件零 npm 导入）、运行时注册表、pluginHost 动态 import、动态路由、WorkDrawer、EmptyHome
- 首批 App 插件：notes（笔记）、explore（探索）
- 热语义：首次安装即时生效；重装同名插件返回 `requires_restart`；前端卸载后刷新彻底干净
- 本 CHANGELOG

### 移除
- 静态四视图 tasks / network / workspace（M5 以 App 插件形态回归）与旧版 notes/explore 内核视图
- 静态 `useAppRegistry` 注册表与 `SideBar.vue`（逻辑并入壳层工作栏容器）

## [M1–M4] 双布局壳 + PWA + 插件内核 + 对话流式 · 2026-09-30

### 新增
- 前端：Vue 3 + Vite 5 + Tailwind 双壳（MobileShell/DesktopShell）、应用注册表、8 个视图、iOS 大标题导航、暗色玻璃拟态设计系统
- PWA：vite-plugin-pwa（manifest + Workbox + NetworkFirst /api）、AI 生成图标（192/512/maskable/apple-touch）、localhost 可安装、离线 App Shell
- 后端：cordis 内核 vendor 移植（`server/app/cordis/`，8 处补丁记录于 PATCHES.md）、6 个 infra 插件、PluginManager（启停 + 级联记录 + DISPOSED 重建）
- API：`/api/health`、`/api/plugins`（启停）、SSE `/api/chat`（worker 线程 + queue + to_thread 桥接）
- 验证：`scripts/smoke.py` 19 项断言；playwright 双视口截图；启停级联端到端点击验证

## [M0] 文档奠基 · 2026-09-30

### 新增
- IDEA.md（原始想法 + 四项已确认决策 + 补充想法）、PROJECT.md（范围与里程碑）、ARCHITECTURE.md（技术方案与移植要点）、AGENT.md（AI 工作守则）、README.md（依赖与启动）
- 关键决策：Fake LLM 优先、插件页查看+启停、FastAPI、MVP = 双布局壳 + PWA
- 已采纳扩展 IDEA（M5+）：调用链可视化、后台任务插件、对话→笔记联动；iOS 大标题导航并入 M1 设计规范
