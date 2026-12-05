# 画布与视频生产指南

图片节点可选本地 Qwen Image 2.1（`comfy-qwen-image`，见 [Qwen 图片指南](qwen-image.md)）、本地 MiniMax H3 Image（`comfy-h3-image`，支持文生图与 1～16 张参考，见 [H3 图片指南](h3-image.md)）、本机 AIStudio2API Nano Banana（`aistudio-image`）、本机 Codex CLI 生图（`codex-cli-image`）或已安装的宿主图片工具；本地脚本型图片由画布服务 worker 执行。

音频节点可选本地 Qwen3-TTS（预置音色、声音设计或授权音色克隆，见 [Canvas TTS 指南](canvas-tts.md)）、本地 MiniMax Music 3（歌曲或纯器乐，见 [Canvas Music 3](canvas-music.md)）、本地 YuE2 旋律翻唱（`comfy-yue2-music`）或本地 MelBandRoFormer 人声与伴奏分离（`comfy-singing`），均经画布确认后由 worker 执行并回填实际 FLAC。

画布是本地故事工作空间。页面、MCP 和 `python -m lfo.canvas` 画布命令操作同一个服务、数据库和媒体目录。保存只是编辑；页面确认或对话明确授权后，才固定输入并执行。共同分工见[项目协作规则](ai-system-prompt.md)，具体字段见[画布操作接口](../.agents/skills/canvas-workspace/references/operations.md)。

## 启动与宿主接入

Windows 新电脑先按 [Windows 使用指南](windows-setup.md)运行 `./scripts/check_environment.ps1`。预检与启动只检查和提醒，不下载安装；依赖由用户自行准备，或经明确授权后由 Agent 分析并安装。新电脑从空画布开始，不迁移用户私有数据。

首次准备项目依赖，在项目根运行：

```powershell
./scripts/bootstrap_dev.ps1
```

在 `web/canvas/` 运行 `npm install`、`npm run build`，然后回到项目根运行：

```powershell
./.venv/Scripts/python.exe -m lfo.canvas open
```

返回的本机地址可以用普通浏览器或宿主浏览器面板打开。默认地址为 `http://127.0.0.1:8765`；前台启动用 `serve`。项目级参数 `--project`、`--data-dir`、`--media-root`、`--port` 放在子命令前。修改后端后重启服务，修改页面后重新构建。重启不会重新提交生成。

**只保留一个画布服务实例。** `lfo.canvas` 的默认端口是 8765；开始工作前先读 `<数据目录>/server.json` 里的 `url` 与 `pid`，确认是否已有实例在跑：

- 已有实例在跑：直接用它返回的地址，不要再起第二个。不同端口的实例各自持有一份画布列表，页面按 `?canvas=<id>` 从**本端口自己的列表**里查，查不到就静默回退到列表第一个，看起来像是「画布不见了」。
- 没有实例在跑：用默认端口启动，即 `python -m lfo.canvas --project <项目根> serve`，不要额外传 `--port`。

访问地址一律从 `server.json` 解析，不要把端口写死在脚本或提示词里。

支持 MCP 的宿主可启动项目解释器，参数为 `-m lfo.canvas mcp`，工作目录为项目根。Codex 可在本机项目级 `.codex/config.toml` 中配置如下连接，将示例路径替换为当前电脑的实际项目路径；该文件包含机器相关路径，不随 Git 分发：

```toml
[mcp_servers.story_canvas]
command = 'C:\path\to\zero-to-story\.venv\Scripts\python.exe'
args = ["-m", "lfo.canvas", "mcp"]
cwd = 'C:\path\to\zero-to-story'
```

其他宿主使用自己的项目级连接格式，加载同一组 Skills；不复制画布数据库，也不修改项目的主会话/子代理分工。

没有 MCP 时仍可使用相同接口：

```powershell
./.venv/Scripts/python.exe -m lfo.canvas call GET /api/runs?summary=1
./.venv/Scripts/python.exe -m lfo.canvas call POST /api/runs/RUN_ID/claim --body-file REQUEST_JSON
```

`REQUEST_JSON` 是调用方在系统临时目录准备的 JSON 正文文件。模型选择、原生委派、继续执行和空闲唤醒由宿主负责；生产接口不包含语言模型名称或推理档位。MCP 接通不代表该宿主已经具备图片工具或后台唤醒能力。

## 一次工作单元

1. 主会话确定故事、导演要求、准确对白和采用标准，交给用户配置的执行子代理。只交当前单元需要的来源、素材、授权范围和完成条件。
2. 子代理读取当前组件及直接输入，核实能力。必要素材齐全即可推进当前镜头；独立的后续素材可以另行准备。
3. 保存草稿，确认当前版本。服务冻结提示词、参考文件和参数。已存在同一 `request_id` 时返回原请求；不能换编号重发来绕过未完成任务。
4. 本地脚本任务由服务执行；`pending_agent` 任务由具备工具的代理独占领取。领取返回的 `execution_snapshot` 是实际输入，不能用后来编辑的草稿替换。
5. 提交一次。等待由执行进程或宿主工具处理；仅在阶段变化时记录进度和已有提供方任务号，不开监控代理。
6. 回填实际文件并检查技术结果。故事生产或明确有采用要求的任务，再记录实际内容的审片结论；普通组件不新增故事审片门槛。
7. 返回产物、必要证据、实际末态、未核实项和后续依赖。需要下一代理时使用宿主真实的启动/继续执行操作；普通消息送达不代表代理已开始工作。

页面显示最近一次任务的固定输入和当前草稿差异。运行中也可修改草稿，但会标明修改尚未执行。移动组件位置不改变生成输入。一个工作单元只由一个执行者回填；画布编辑发生版本冲突时重读合并，不覆盖用户修改。

持续生产还需登记当前主会话负责的接续范围，避免执行结果返回后无人处理。页面顶部显示只读接续状态，支持查看待处理结果、等待、阻塞、暂停和无进展情况。登记、主会话结束前检查以及宿主空闲接续的启用条件见[画布生产接续](canvas-continuation.md)；未登记时不会自动把历史镜头纳入生产。

## 能力与并行

能力目录区分 `installed` 与 `available`。调用 `canvas_capabilities(host_tools=[...])` 或领取任务时，只声明接手会话实际可调用的工具，例如 `image_gen`、`terminal`；这些声明只用于当次检查，不改变其他会话的能力。

| 工作 | 当前规则 |
|---|---|
| 本地 Comfy 视频与派生处理 | `queued` 脚本任务；服务内部 worker 启动项目执行 Skill（含 H3 视频、`comfy-upscale` 超分、`comfy-h3-face-refine` 局部修脸），经官方本地 Comfy MCP 上传、预检、单次提交、原任务查询及产物取回；串行等待 |
| 本地 Comfy 图片 | `queued` 脚本任务；支持 `comfy-qwen-image` 与 `comfy-h3-image`，与本地视频/音频共用 Comfy 资源和提交锁 |
| 本地 Qwen TTS | `queued` 脚本任务；音频节点支持预置音色、声音设计及授权克隆，与本地图片/视频共用 Comfy 资源和提交锁 |
| 本地音乐与分离 | `queued` 脚本任务；含 `comfy-minimax-music`（Music 3）、`comfy-yue2-music`（YuE2 旋律翻唱）与 `comfy-singing`（MelBandRoFormer 分离），回填实际 FLAC，共用 Comfy 资源和提交锁 |
| 本机 Codex CLI 生图 | `queued` 脚本任务（`codex-cli-image`）；由 worker 调用本机 `codex exec` 内置 `image_gen` 执行 `create`/`edit`，独立资源键，不阻塞本地 Comfy 队列 |
| 宿主图片工具 | 显式选择已安装的 `pending_agent` 能力后可排队；有该工具的会话才能领取 |
| mmx 视频 | 用户明确选择，且原有 mmx 能力可用时接手；失败不切换提供方 |
| 本地 AIStudio2API 生图/视频 | `queued` 脚本任务；经本机回环 `AIStudio2API` 单次调用 Nano Banana 生图（`aistudio-image`，独立图片并发）或 Gemini Omni 视频（`aistudio-video`，独立串行资源，不阻塞本机 Comfy GPU 队列；支持 `t2v`/`i2v`/`r2v`，不含尾帧 `fl2v`） |
| 独立图片 | 能力声明资源独立时，最多并发 2；`LFO_IMAGE_CONCURRENCY=1` 可收紧到 1 |
| 未知任务 | 继续占用相关资源；已证实独立的资源仍可推进 |
| 提示词、资料、审查、字幕 | 无依赖且资源允许时与生成重叠；依赖实际末态的内容等证据齐全后定稿 |

Comfy 进程重启导致原任务历史不可查询时，先在画布把原 run 按有依据的结果核实为 `failed` 或 `cancelled`。操作员只有在实际确认原任务终态后，才可用 admission 的 `--operator-reconcile` 为匹配的 Canvas 请求编号和 Comfy 任务编号写审计并解除本机回执；历史缺失或空队列本身不能证明终态，该操作也不会修改 Canvas run 或重提生成。

资源忙时继续检查其他就绪任务。项目 Agent 的媒体生产统一经 Canvas，所有视频共用同一串行资源。用户在外部应用单独发起的生成不由项目调度。

本地 Comfy H3 的 R2V 可同时连接可选首帧与人物、视频、声音参考。首帧通过 `MiniMaxH3AddGuide(frame_idx=0)` 提供目标时间位置上的图像引导，参考素材仍保留原槽位；不将声音参考当作时间轴上的固定音轨。它不是像素级首帧复制，分辨率适配和 VAE 编解码也可能改变画面，仍须检查实际接缝。上游真实尾帧连线继续保留 `source_run_id` 与 `require_accept`，不要通过普通上传绕过采用来源。

新组件只在可用能力唯一时自动选择；多种能力时由用户或授权执行者选择。已安装但需要代理工具的选项显示“需 Agent 接手”。保留历史提供方，不因宿主变化静默换后端。

## 状态与异常核实

恢复领取令牌丢失时，先读取最新完整 run，再用 `canvas_handoff_recovery(run_id, reason, expected_updated_at)`（HTTP `POST /api/runs/{id}/handoff-recovery`）明确交接原因并原样提交 `updated_at`。仅当前可恢复、已有 recovery claim 且未解决的运行可交接；CAS 竞争只允许一次成功，返回 `{run_id, owner_token}`。新令牌用于原 `reconcile` 接口，旧恢复令牌立即失效。原领取原因和时间随 `recovery_handoff` 追加到 evidence，事件中不含令牌；原生成状态、媒体、远端编号及占用不变。它不会重新提交任务，也不放宽原恢复证据要求；`reconcile.evidence` 必须是对象，包含 `request_id`、`remote_status`、`source`、`reason`。未领取应使用 `claim-recovery`，已解决或不可恢复的终态不允许交接。

| 信息 | 字段与含义 |
|---|---|
| 执行结果 | `queued` / `pending_agent` / `running` / `succeeded` / `failed` / `unknown` / `cancelled` |
| 执行阶段 | `stage`：输入校验、上传、提交、生成、结果回收、媒体校验；阶段变化有时间记录 |
| 本地关注 | `attention_state`：`active`、`paused`、`abandoned`，另存原因；不表示远端取消 |
| 内容采用 | `review`：`ACCEPT`、`REJECT`、`INCONCLUSIVE`；绑定实际文件与摘要 |

取消待办只适用于未领取的请求。本地超时、停止等待或服务断线后，不能推断远端已停止。没有可查询任务号时明确保留未知，不伪造查询结果。服务重启将原运行中的任务标为未知，未启动的本地脚本请求停止，不自动重播。

用户明确“停止等待、不再跟进”时，调用 `canvas_attention(run_id, state="abandoned", reason=...)`；明确“暂停、稍后继续”时使用 `state="paused"`。返回记录中的字段是 `attention_state`。两种操作都不修改远端状态，也不要求重复确认同一指令。

核实原请求使用 `canvas_reconcile`。原执行者可复用令牌；接替者先用 `canvas_claim_recovery` 独占领取核实工作。成功补回必须提供同一请求的实际文件，并提交证据：

```json
{
  "request_id": "原请求编号",
  "remote_status": "succeeded",
  "source": "provider_history",
  "reason": "原任务历史记录与结果文件的核实依据"
}
```

`remote_status` 与核实结果一致，可为 `succeeded`、`failed`、`cancelled`；`source` 可为 `provider_history`、`provider_response`、`operator_confirmation`。不能用无依据的说明代替实际核实。保留原提供方编号和错误，不覆盖已完成任务。已证明提供方结束、但本地结果回收或媒体校验失败时，也可取回同一结果；核实从不生成新媒体。

Comfy 的 `VideoSubmissionGuard` 使用机器级串行互斥，覆盖该次提交和整个同步等待周期。持久回执位于应用数据目录 `zero-to-story/video/`，可通过 `LFO_VIDEO_STATE` 指定位置；执行进程丢失后，它继续阻塞未知任务，直到依据原任务证据核实结束。回执编号与对应 Canvas run 的 `request_id` 一致。诊断命令：

```powershell
./.venv/Scripts/python.exe -m lfo.comfy.admission
./.venv/Scripts/python.exe -m lfo.comfy.admission --reconcile REQUEST_ID
```

第二条只查询原 Comfy 历史，证实结束后释放提交占用；它不修改画布采用结论。空队列、本地放弃、缺失任务号都不能证明原任务结束。画布状态与机器级占用各自核实，不能手工删回执绕过未知任务。

对于符合严格条件的本机纯图片参考 R2V 原视频，另可使用[受控原视频资源释放](local-windows.md#受控原视频资源释放)。画布记录 `resource_released` 和审计证据，原 run 仍为 `unknown`、无成功输出，未经过内容验收。这个字段不是任意暂停或绕过未知任务的开关。

## 摘要与交接事件

日常查询使用 `canvas_run(run_id)` 或 `canvas_runs` 的摘要；排错才用 `canvas_run(run_id, full=True)` 读取完整快照和证据。`canvas_read(..., node_id=...)` 只返回目标组件及直接上游。

Agent 的 `canvas_read(canvas_id)` 默认是目录概览，每页 50 个节点，最多 100 个；不返回长提示词、正文、历史和完整工作空间配置。`page.next_offset` 非空时继续分页并带 `expected_version`，版本变化会返回冲突。`node_ids=[...]` 一次精读最多 20 个目标及直接输入，内容不截断，共享输入去重；`view="full"` 可显式读全图。页面的普通完整 GET 保持不变。目录响应标明 `partial` 和省略项，不能用目录替换完整画布。

`canvas_edit` 默认返回新版本、受影响节点编号和计数；断开连线或删除节点时也包含受影响的相邻节点。保存多镜头时合并同批 operations。超过 20 个受影响节点只返回前 20 个编号并标明截断，实际修改全部保存；`full=True` 可返回全图。画布 HTTP 编辑/保存仍保持原完整返回。需要输入定稿和执行时仍核对最新精读版本，回执不创建生成请求。

`canvas_events(after, canvas_id, wait_seconds)` 最多等待 25 秒，只返回持久变更事件。处理前重读任务状态；用同一消费者标识读取 `canvas_event_cursor`，在工作已被实际接手后用 `canvas_ack_event` 保存断点。消费者标识与画布筛选范围保持一致，不能跨不同范围共用断点。重复事件不会使同一任务被重复领取。通知断点恢复不重放媒体生成。

事件保存不等于后台唤醒。当前活跃会话可用宿主的真实继续执行操作触发下一步；未接入空闲唤醒的宿主保留待交接任务，下一次活跃时接手，不能宣称无人值守执行。

## 创作流程交接

完整影视、独立音乐/MV、广告分别由 zero-to-story、music-video-creator、advertising-creator 主责。资产和专业任务仅交受托单元。主源与草稿、文字与时间、采用版本如何进入节点见[共同创作交接](../.agents/skills/canvas-workspace/references/creative-handoff.md)；document/content/related 只是资料，定稿必须保存到媒体 data.prompt，真实素材连接实际端口。画布不自动反写主文件或检查广告语义。

## 实际媒体、连续镜头与后期

故事审查分开视觉和音频证据。关键剧情遗漏、身份/物理关系错误、对白缺失和主体遮挡需要修复；不影响剧情和连续性的自然动作差异可说明后采用。看不清、听不清或 ASR 有歧义时记为 `INCONCLUSIVE` 并局部复核，不把分析器说明当作台词。

有采用要求时，完成必要后期后，通过 `canvas_claim_review` 取得审片令牌，再用 `canvas_review` 记录结论、实际文件、证据、实际末态及 `unverified`。`ACCEPT` 不能带关键未核实项。文件摘要由服务计算。不要把生成成功直接视为采用。

已完成的 `INCONCLUSIVE` 可用 `canvas_reopen_review(run_id, reason, expected_updated_at)`（HTTP `POST /api/runs/{id}/reopen-review`）显式重开：先读取最新 run，把 `updated_at` 原样传入并写明具体复核原因。服务以 CAS 检查版本，竞争只允许一次成功；返回新的独占 `owner_token`，旧令牌失效。完整旧 review、原 reviewed_at、重开原因和时间保存在 run 的 `review_history` 中，新轮当前 review 清空。未完成的审查占用默认不抢占，`ACCEPT`/`REJECT` 不允许重开。仅操作员明确核实原审查 owner/令牌已丢失且取得本次授权时，可读取最新 run，调用 `canvas_handoff_review_claim(run_id, reason, expected_updated_at, owner_lost_confirmed=True)`（HTTP `POST /api/runs/{id}/handoff-review-claim`，正文同名字段）移交已成功且 review 和 reviewed_at 均为空的现有 claim。原因不得含令牌；CAS 和持久事件记录原因及旧 claim 失效，返回新令牌。该确认是防误用，并非多用户安全边界；不自动抢占或扩大授权。新轮可绑定本 run 输出目录内已核验的实际派生文件，继续由服务计算 SHA-256；原媒体和生成记录保留，不重生成。

已完成 `REJECT` 的视频若有实际后期修复，用 `canvas_review_derived`（HTTP `POST /api/runs/{id}/review-derived`）一次登记新派生的最终审片。正文为 `reason`、最新 `expected_updated_at`、`decision`（仅 `ACCEPT` 或 `REJECT`）、`output_path`、非空 `evidence`，可附 `end_state`、`unverified`；`ACCEPT` 仍不允许关键未核实项。此入口不需要 claim 或令牌，只允许 `succeeded` 且当前完整 `REJECT`，不抢占未完成审查，也不修改原审片入口的终态规则。

派生必须位于原 run 输出目录，路径及 SHA-256 均不同于历次被拒绝文件，也不能覆盖原生成输出；改名但同内容不算新派生。服务验证被拒绝源文件仍完整，校验派生元数据并完整解码视频及音轨，确认文件在检查期间未变化后，在确认锁和事务 CAS 内将旧 review、原审片时间、具体原因及新文件绑定写入已有 `review_history`，原子登记新 review。当前 review 绑定新文件，旧媒体、生成 snapshot、outputs 和 provider ID 均保留；不会新建生成请求、重新生成或自动替换画布草稿。旧版本并发请求失败后须重新读取，不能无依据反复提交。

需要连续性时，在连线上指定 `source_run_id` 和 `require_accept: true`，绑定已采用的具体运行。实际末态记录人物位置、朝向、姿态、物品、接触和已完成动作，只写可观察事实。需要精确尾帧时，接受后优先使用单步原子操作 `canvas_bind_accepted_tail`（HTTP `POST /api/canvases/{id}/bind-accepted-tail`）提取/复用尾帧、写入 `derived_outputs` 并连线到下一镜 `first_frame`（只改草稿、不自动提交）；手动分步也可从采用版本提取并存入 `derived_outputs`。已在工作区中的文件会原位引用。普通连线仍可读取最近成功结果；多个独立就绪节点在明确授权内可用 `canvas_execute_batch`（HTTP `POST /api/canvases/{id}/runs/batch`）做全量预检和原子批量确认。

`canvas_readiness` 检查当前镜头的输入与采用条件，不冻结输入、不提交生成。采用文件或其来源发生变化会阻止后续确认；已确认请求继续使用原固定文件。不要原地覆盖已采用媒体。

导演方案应明确准确汉字、字幕、题签和说明插页的原文与执行责任。普通字幕或说明插页交后期或独立静态卡片；已选的生成式空间文字、拼贴等路线按相应 Skill 准备字图和 H3 输入，并检查实际字形、遮挡与同步。生成画面的多余文字遮挡主体时按采用标准处理，不能把加强提示词当作保证。

已有视频可使用通用语音保护剪辑入口。所有时间均为实际源文件的毫秒值；例子仅说明格式，不是当前素材的剪辑依据：

```json
{
  "source_path": "original.mp4",
  "output_path": "edited.mp4",
  "confirmed_silent_intervals": [{"start_ms": 0, "end_ms": 300}],
  "protected_speech_intervals": [{"start_ms": 500, "end_ms": 5710, "tail_margin_ms": 400}],
  "subtitle_cues": [{"start_ms": 500, "end_ms": 5710, "text": "已核实的对白"}]
}
```

```powershell
./.venv/Scripts/python.exe -m lfo.media.edit_cli EDIT_JSON
./.venv/Scripts/python.exe -m lfo.media.edit_cli EDIT_JSON --apply
```

默认只探测实际时长并返回时间映射；`--apply` 使用同一映射剪切音画并写出对应字幕。执行者需先核实可删除区间，保护对白及句尾余量；不依据 VAD 或 ASR 自动删音，不改变人声速度。`--apply` 是写出开关，不增加新的用户审批。后期结果仍需检查实际音画和字幕。

整集影视、短剧和广告可使用统一的叙事后期与有声故事板粗剪入口 `python -m lfo.media.story_edit`：支持 `lfo.story.preview.v1`（Animatic，用静态图/参考卡、TTS 试音与占位字幕先预演整集节奏）及 `lfo.story.edit.v1`（复用分段渲染缓存、核验 `ACCEPT` 源 SHA-256、提供原声接缝过渡 `seam_fade_ms`、J/L-cut 音画错位、音乐避让 `music_ducking`、响度对齐 `loudness` 与净版/字幕双输出），并将清单路径与摘要写入 `graph.workspace.production_summary` 供 `production_summary` 纳管。

## 数据与验证范围

制作进度使用只读 `GET /api/canvases/{id}/production` 或 `canvas_production_summary`：统计覆盖当前整张画布，运行数与接受数来自当前 run，阶段观察跨度来自持久事件；缺少边界保留 unknown，部分可得保留 partial，不推测 ETA。接续提示明确来自最近更新计划，不代表整张画布状态。成片片段和采用来源数仅从当前项目目录内、不超过 4 MiB 的明确编辑清单及匹配 review 推导，清单引用存于 `graph.workspace.production_summary`，必填 `edit_manifest_path` 和 `edit_manifest_sha256`，对同一字节校验再解析；不可核实时页面显示原因。

精读节点会在 `production[node_id]` 附带当前 `readiness` 和 `latest_run`；接续的 review 动作包含 `run` 摘要。优先复用同次读取的结果，只有输入/版本变化或需要原始冻结证据时再读取，不另外维护人工运行状态副本。只读文件哈希按文件身份和修改信息复用，确认冻结及实际执行仍重新核实字节与采用绑定。

视频结果回收后自动准备无声候选、全片抽样图、末3帧连拍条和精确末帧候选，并完整技术解码一次；材料在原运行目录，原片不变。`outputs[].metadata.review_materials` 提供状态、清单、摘要、实测解码帧数和准备耗时，页面显示材料入口。相同原片及材料摘要可复用，材料损坏时保留旧文件并准备新版本；若已接受原片与未篡改的 `tail_frame` 摘要一致，提取真实尾帧时直接复用该候选，免除二次完整解码。准备失败单独记录，生成结果与 review 不改写；技术检查、抽样及末帧候选均不代表内容 ACCEPT，未 ACCEPT 前不可绑定下游。此阶段耗时属于结果处理，不等于模型生成时间。

当前接续范围保留旧方案时，可显式在旧节点填写 `data.superseded_by` 指向同类型替代节点。只有替代节点也在范围内且已 ACCEPT，旧成功运行的 REJECT/INCONCLUSIVE 才作为已处理历史完成；原 review 与文件保留，仍在执行/unknown 或有显式单元阻塞时继续阻塞。该标记不重绑下游采用来源、不生成或授予授权。

新 MV 可在 `graph.workspace.mv_production` 登记逐视频节点生产关联，readiness 和 confirm 检查歌曲采用版本、相关脚本片段、模式与真实素材绑定。检查只适用于明确登记的 Panel，不升级普通视频或旧画布要求；缺口阻止当前请求创建，不自动生成或重试。结构及预览操作见[MV 生产检查](../.agents/skills/music-video-creator/references/production-checks.md)。

内部 SQLite、快照、事件和临时输入位于配置的应用数据目录；媒体位于 `workspace/assets/uploads/` 与 `workspace/projects/<canvas_id>/outputs/<run_id>/`。数据库通过增量迁移保留历史请求、媒体路径和状态；旧成功记录不自动变成 `ACCEPT`。不整理或重建用户数据来完成升级。

事件记录阶段和接手时间，固定快照记录后端、参数与引用，Comfy 成品保存探测到的时长和尺寸。资源状态、模型用量只记录实际取得的数据；普通等待秒数不能换算成 token，单次成功不能证明性能原因。

后端测试使用隔离数据和模拟提供方；前端运行 `npm test`、`npm run build`。跨宿主协议测试不能替代另一产品的原生委派与唤醒实测；真实音画剪辑需要本机 FFmpeg/FFprobe。测试与文档整理不触发图片、视频或付费分析请求。
