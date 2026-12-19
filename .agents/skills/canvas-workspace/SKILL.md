---
name: canvas-workspace
description: 画布任务查询、断线恢复、暂停与授权边界，节点编辑、确认执行和实际媒体回填。咨询只说明，查询只读原任务，执行须有对应授权。创作选型与提示词由上游负责。
---

# 节点画布操作

遵守[共享规则](../../../guides/ai-system-prompt.md)。咨询只说明可做、应停和恢复条件。独立任务可准备，执行逐项核对授权。用 `story_canvas`，未加载时按[操作接口](references/operations.md)访问同一服务。

## 保存与执行

1. **定位。** 复用创建回执。已有目标用 `canvas_read(canvas_id, node_ids=[...])` 查最多 20 个节点、直接输入、版本和 `production`。编号未知才翻目录，带 `expected_version`。核对选择，局部响应不可覆盖整图。
2. **草稿。** 合并变化调用 `canvas_edit`。每镜一个 `video`，定稿原样放 `data.prompt`，参数放配置。素材只登记一次，资料接 `related`，生成输入接真实端口。保留原片和快照，冲突重读并保留用户编辑。待审、只保存或缺授权时停止。
3. **确认。** 授权覆盖当前输入才用保存版本 `canvas_execute`，复用冻结摘要，排障才单查 readiness。独立就绪且同串行资源的视频可用 `canvas_execute_batch`，每节点独立 `request_id`，其余逐条等完成。已确认只跟进原请求。
4. **回填。** `queued` 由服务处理，不另启 worker。仅 `pending_agent` 由具备 `host_tools` 的会话独占 `canvas_claim`，按[宿主回填](references/agent-result-handoff.md)用冻结的 `execution_snapshot` 提交一次，逐项记录并 `canvas_complete`。缺能力保留待办，页面排队不唤醒宿主。
5. **跟进。** `canvas_events(canvas_id, after=cursor, wait_seconds=25)` 沿用返回游标，仅相关变化时查 `canvas_run`。仅[持续生产](../../../guides/canvas-continuation.md)登记范围用 `canvas_next(canvas_id, session_id)`，先处理动作，复用 review 的 run，仅等待加 `wait_seconds=25`。暂停不自动恢复。超时、失败或未知先[核实原请求](../../../guides/canvas-guide.md#状态与异常核实)，不重提或换提供方。接管后只用当前恢复令牌核实。
6. **交付。** 报实际路径、运行标识、状态和证据。主责视听实际版本后用独立审片令牌[登记采用](references/operations.md#采用与替代)。原片摘要变化时停用。依赖末态须前镜 `ACCEPT` 后再 `canvas_bind_accepted_tail`，查冻结输入用 `canvas_run(full=True)`。

## 按需查阅

- 章节用 `document`，区域用 `section`，现有素材用 `asset`。旧资料按[导入](references/story-workspace.md)保留来源，无运行不补造。源协调、跨段声音、局部修脸与派生版见[创作交接](references/creative-handoff.md)。
- 能力变化或首次选型查 `canvas_capabilities`。音乐按[音乐指南](../../../guides/canvas-music.md)，用户明确选择且已接入 mmx H3 时才走对应能力。
- 正式后期前核对当前 `review` 的 `ACCEPT`、`output_path`、`output_sha256` 与实际文件。成片放 `projects/<project_id>/final`，按[视频验收](../zero-to-story/references/video-qc.md)核对最终版本。MV 另见[后期交接](../music-video-creator/references/finishing-and-review.md)。
