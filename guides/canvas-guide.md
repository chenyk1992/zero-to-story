# 画布与视频生产指南

页面、MCP 和项目命令行共用本地画布服务。先按[共享规则](ai-system-prompt.md)明确授权和用途。[画布操作索引](../.agents/skills/canvas-workspace/references/operations.md)列出工具入口，[MCP 实现](../src/lfo/canvas/mcp_server.py)提供参数和请求体。

## 北极星默认生图

图片节点选择「北极星默认生图」`pi-imagegen`，使用北极星设置中的图像模型。生成图片无需连线，参考图片编辑连接 1 至 4 张图片。画幅为提示偏好。确认执行后，由已加载 `pi-desktop/imagegen` 且可调用 `GenerateImages` 的北极星会话领取，按[宿主回填流程](../.agents/skills/canvas-workspace/references/agent-result-handoff.md)逐张回填。编辑时按顺序将冻结参考图复制到会话临时目录并核对哈希。页面排队不会唤醒会话。模型未配置时在北极星设置中选择图像生成模型。

## 启动与宿主接入

新环境按 [Windows 使用指南](windows-setup.md)只读预检，按[安装指南](install-guide.md)准备项目依赖和前端。检查与启动不授权安装或迁移私有数据。

优先复用当前项目的数据目录和服务实例。查看数据目录 `server.json` 的 `url`、`pid` 并核实服务仍运行。不要固定端口或另起一个实例。找不到画布时先核对项目、数据目录、服务地址和所选画布 ID。

```powershell
./.venv/Scripts/python.exe -m lfo.canvas open
./.venv/Scripts/python.exe -m lfo.canvas --help
```

浏览器打开返回的地址。修改后端后重启服务，修改页面后重新构建。支持 MCP 的宿主在项目根使用项目解释器和参数 `-m lfo.canvas mcp`，具体连接配置仅存本机。没有 MCP 时用[同一服务的命令行](../.agents/skills/canvas-workspace/references/operations.md)。工具可用性、原生委派和空闲唤醒分别核实。

## 一次工作单元

1. 按当前版本精读目标节点及直接输入。批量编辑时合并同批操作，发生版本冲突先重读并合并，保留用户修改。
2. 核对授权和当前输入，复用同版本 `production` 中的就绪信息。保存后按新版本确认，服务重新预检并冻结。执行使用 `execution_snapshot`，运行中可以继续改草稿。查询或恢复使用原 `request_id`，不可换编号绕过未完成任务。
3. 脚本任务由服务执行。Agent 任务由具备工具的会话独占领取，提交一次。阶段变化时记录进度和真实提供方编号，回填实际文件。需要采用时检查内容。普通技术组件只记录技术结果。
4. 返回必要的版本、末态、未核实项和后续依赖。仅持续生产按[接续指南](canvas-continuation.md)登记范围、核对待办及唤醒条件。需要下一代理时须实际派发。

## 能力与并行

以 `canvas_capabilities` 返回的模型、模式、参数、端口和资源为准。`installed` 表示已安装，`available` 取决于本次宿主，`host_tools` 只填当前会话可用工具。浏览器可排队明确选定的已安装 Agent 能力，领取时重新校验。保留用户指定提供方，mmx 仅在明确选择时接手。

按用途查阅[Qwen 图片](qwen-image.md)、[H3 图片](h3-image.md)、[本地 H3 视频](h3-pika-flex.md)、[语音](canvas-tts.md)和[音乐](canvas-music.md)。实际输入由[能力目录](../src/lfo/canvas/capabilities.py)和[共享校验](../src/lfo/contracts/input_contract.py)核对。

本地 Comfy 图片、音频、视频共用资源与提交锁。独立资源允许的图片任务可并行，`LFO_IMAGE_CONCURRENCY=1` 可收紧并发。未知任务继续占用关联资源。视频提交遵守[共享规则](ai-system-prompt.md#生成前当前输入可执行)。素材整理、提示词和字幕可先行，依赖实际末态的内容须等证据齐全。

本地 H3 R2V 的独立首帧引导不占普通图片参考槽。使用视频前缀时不要同时连接独立首帧。参考音频不自动成为时间轴固定原轨。首帧引导可能受分辨率适配和编解码影响，按实际接缝验收。

## 状态与异常核实

执行状态、执行阶段、本地关注和内容采用分别记录。未领取请求可取消。用户暂停跟进时用 `canvas_attention` 记录 `paused`，明确不再跟进时用 `abandoned` 并写原因。断线、停止等待、空队列或查不到历史时保留远端未知状态，不推断任务终止。

按[执行与恢复](../.agents/skills/canvas-workspace/references/operations.md#执行与恢复)选择原执行者、恢复领取或已丢失令牌的交接。需要移交时读取完整 run，原样提供最新 `expected_updated_at` 和具体原因，不在原因中记录令牌。冲突后重新读取。
恢复领取后只有当前恢复令牌能核实结果。证据中的 provider_task_id 如已提供，须与原运行及本次提交的任务编号一致。重复确认同一意图时沿用原 request_id。

`canvas_reconcile` 只核实原请求。提交原请求编号、匹配的远端终态、证据来源和理由，成功时补回同一请求的实际文件。已证实提供方结束但结果回收或本地校验失败时，只取回原结果。证据约束见[存储层](../src/lfo/canvas/store/handoff.py)及[恢复测试](../tests/canvas/test_production.py)。

Comfy 的机器级回执与画布状态分别核实。先查提交占用，再用原请求编号查询历史。

```powershell
./.venv/Scripts/python.exe -m lfo.comfy.admission
./.venv/Scripts/python.exe -m lfo.comfy.admission --reconcile REQUEST_ID
```

禁止手工删回执。进程重启导致历史缺失时，操作员须先实证终态并核实原画布请求，再按[准入实现](../src/lfo/comfy/admission.py)使用 `--operator-reconcile` 核对匹配的请求编号和 Comfy 任务编号。符合严格条件的本机纯图片参考 R2V 原视频可按[受控资源释放](local-windows.md#受控原视频资源释放)处理，保留 `unknown` 和审计证据，不登记成功或采用。

## 摘要与交接事件

日常使用 `canvas_run` 或 `canvas_runs` 摘要，排错时再取 `full=True`。`canvas_read` 默认分页定位，按 `page.next_offset` 和原 `expected_version` 翻页。用 `node_id` 或 `node_ids` 精读目标及直接输入，复用返回的 `production` 信息。需要整图时明确指定 `view="full"`。目录、局部响应和编辑回执都不能覆盖整图。

`canvas_events` 返回持久变更，处理前重读任务。同一消费者和筛选范围用 `canvas_event_cursor` 恢复位置，实际接手后才用 `canvas_ack_event` 保存断点。通知与空闲唤醒分开，宿主不支持唤醒时保留待接手状态。

## 创作流程交接

按[共同创作交接](../.agents/skills/canvas-workspace/references/creative-handoff.md)协调主源与画布。定稿写入媒体节点 `data.prompt`，实际素材连接执行端口。`document`、`content` 和 `related` 仅供查阅。画布不自动反写主源或核实广告语义。

## 实际媒体、连续镜头与后期

按[验收要求](ai-system-prompt.md#产出后一次必要验收)查看实际版本和相关声音。`metadata.review_materials` 中的抽样、无声候选或尾帧只辅助审查，准备失败不重提生成。画面、动作、身份、对白和声音分别按用途判断。

- 首次审片用 `canvas_claim_review` 和 `canvas_review` 登记实际文件、证据、末态与未核实项。关键证据不足时不采用。未完成的审片不得抢占，丢失令牌按[移交要求](../.agents/skills/canvas-workspace/references/operations.md#执行与恢复)处理。
- 使用独立的审片令牌，执行或恢复令牌不能兼用。证据和未核实项逐条填写非空文本。原片按回填 SHA-256 复核，后期文件另存，保留原片。
- 已完成的 `INCONCLUSIVE` 可带原因和最新版本重开。已拒绝视频经实际后期修复后，用 `canvas_review_derived` 登记原运行目录内路径和内容均不同的新版本，不覆盖源文件。详见[采用版本与后期](../.agents/skills/canvas-workspace/references/creative-handoff.md#采用版本与后期)和[派生版测试](../tests/canvas/test_derived_review.py)。
- 精确续演时记录人物位置、朝向、物品接触和已完成动作。用[真实尾帧绑定](../.agents/skills/canvas-workspace/references/operations.md#通用导入编辑与真实尾帧)固定采用版本。禁止原位覆盖采用媒体或用普通上传绕过来源检查。草稿绑定不提交生成。

导演方案逐项明确文字原文、载体和执行责任。普通字幕交后期，场景文字核对实际字形、遮挡与同步。语音保护剪辑按[编辑入口](../src/lfo/media/edit_cli.py)准备实际毫秒区间，先检查时间映射，再用 `--apply` 写出。仅删除已确认可剪的静音，保护对白和句尾余量，复查画面、声音和字幕。

```powershell
./.venv/Scripts/python.exe -m lfo.media.edit_cli EDIT_JSON
./.venv/Scripts/python.exe -m lfo.media.edit_cli EDIT_JSON --apply
./.venv/Scripts/python.exe -m lfo.media.story_edit --help
```

有声故事板预演和正式后期分别使用 `lfo.story.preview.v1` 与 `lfo.story.edit.v1`。将实际清单路径与摘要登记在 `graph.workspace.production_summary`。

## 数据与验证范围

`canvas_production_summary` 统计整张画布，接续提示只对应已登记范围。清单路径和摘要须与实际编辑文件一致。保留未知或部分可得状态，不推算 ETA。明确替代旧节点时按[采用与替代](../.agents/skills/canvas-workspace/references/operations.md#采用与替代)保留历史和下游绑定。

新 MV 按[生产检查](../.agents/skills/music-video-creator/references/production-checks.md)登记 `graph.workspace.mv_production`，只对明确登记的 Panel 检查歌曲版本、脚本和素材关联。

内部数据在配置的应用数据目录。导入文件和运行产物按[项目路径](../src/lfo/runtime/settings.py)归档。升级保留历史，不重建用户数据或追认历史成功输出。记录真实可得的阶段、资源和用量。验证用隔离目录，真实音画剪辑需要 FFmpeg 和 FFprobe，跨宿主接续须单独验证实际委派与唤醒。
