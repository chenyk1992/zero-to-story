# 画布操作接口

优先使用 `story_canvas`。宿主未加载工具时，按[宿主接入](../../../../guides/canvas-guide.md#启动与宿主接入)配置或用项目解释器访问同一服务。本机连接配置不随仓库分发。临时 JSON 放系统临时目录。

```powershell
./.venv/Scripts/python.exe -m lfo.canvas open
./.venv/Scripts/python.exe -m lfo.canvas call GET /api/canvases
./.venv/Scripts/python.exe -m lfo.canvas call GET "/api/runs/<run_id>?summary=1"
./.venv/Scripts/python.exe -m lfo.canvas call METHOD /api/... --body-file <请求.json>
```

未加载 MCP 时，从项目根目录用 `CanvasClient(CanvasSettings.resolve())` 访问同一服务。按需查 [客户端](../../../../src/lfo/runtime/client.py) 与 [MCP 请求体](../../../../src/lfo/canvas/mcp_server.py)。只输出需要的字段，不复制整图或重写轮询脚本。

- 精读 `GET /api/canvases/{id}?node_ids=P1&node_ids=P2`。保存用 `client.edit(id, version, operations, compact=True)`，一次合并同批变化。
- 已授权确认 `POST /api/canvases/{id}/runs?summary=1` 或 `runs/batch?summary=1`。单项传 `version, node_id, request_id`，批量传 `version, items`，每项含后两者。返回摘要已含原请求编号，按需用 `GET /api/runs/{run_id}` 核实冻结输入。
- 用 `GET /api/events?canvas_id={id}&after={cursor}&wait_seconds=25` 等待。无游标从 0 开始，按运行编号过滤历史，沿用返回的游标。已登记接续按[接续指南](../../../../guides/canvas-continuation.md)取下一批。

| 用途 | 工具 |
|---|---|
| 定位、精读与新建 | `canvas_read`、`canvas_create`、`canvas_run`、`canvas_runs` |
| 草稿与素材 | `canvas_edit`、`canvas_import_media`、`canvas_bind_accepted_tail` |
| 执行前核对 | `canvas_capabilities`、`canvas_readiness` |
| 已授权执行 | `canvas_execute`、`canvas_execute_batch`、`canvas_cancel_pending` |
| Agent 领取和回填 | `canvas_claim`、`canvas_progress`、`canvas_complete`、`canvas_attention` |
| 原任务核实 | `canvas_claim_recovery`、`canvas_handoff_recovery`、`canvas_reconcile` |
| 内容审片 | `canvas_claim_review`、`canvas_review`、`canvas_reopen_review`、`canvas_review_derived` |
| 持续生产 | `canvas_next`、`canvas_continuation_*`，状态与派发依据见[接续指南](../../../../guides/canvas-continuation.md) |

## 通用导入、编辑与真实尾帧

导入旧资料按[工作空间导入](story-workspace.md)先用 `--dry-run` 核实新图与素材。用 `update_node` 改草稿，保留用户编辑，由调用方按[当前版本协调](creative-handoff.md#当前版本协调)同步创作源与蓝图，改编决策留在简报。

替换参考用同批 `disconnect`、`connect`，保留无关连线、视口、选择与历史。按实际输入顺序核对提示词标签，尤其注意替换后顺序变化。一条连线可能提供多个素材。`related` 仅关联资料。专属参数放 `data.options[provider]`，按当前能力核对模式与必填项。端口与素材解析见[画布图实现](../../../../src/lfo/canvas/graph.py)。

本地 H3 按已定模式绑定。T2VA 无媒体，I2VA 接 `first_frame`，FL2VA 再接 `last_frame`，R2V 按用途接整板或有序参考。R2V 独立首帧引导不占参考槽，见[蓝图规则](../../zero-to-story/references/creative-blueprint.md)。真实接力核实冻结的首帧、来源与角色槽位。

后镜需要前镜真实末态时，优先用 `canvas_bind_accepted_tail` 在当前版本绑定已采用视频的尾帧。该操作会替换目标的旧首帧边，保留其余连线，不启动生成。

手动处理时，运行 `./.venv/Scripts/python.exe scripts/tools/accepted_tail.py <run_id>`。将返回项追加到源视频节点 `data.derived_outputs`，用 `sourceHandle: "output:<返回的 id>"` 连到目标 `first_frame`，绑定 `source_run_id` 和 `require_accept: true`。保留原有派生项，禁止用普通上传边绕过采用检查。

## 执行与恢复

只确认已有授权且输入齐全的节点。独立节点可批量确认，任一项预检失败则整批不落库。同一次请求重发沿用 `request_id`，明确新生成才换编号。领取时提供本会话的真实 `host_tools`，使用冻结的 `execution_snapshot`。保存草稿、就绪缓存和接续登记都不授予生成权限。

- 未知结果先核实原请求。原执行者失联时领取恢复令牌，凭原任务证据 `reconcile`，不得重提。仅原恢复令牌丢失时使用 `canvas_handoff_recovery`。
- 未完成审片默认不抢占。操作员核实令牌丢失且获得授权后，重读当前运行，用 `canvas_handoff_review_claim` 提交最新 `expected_updated_at`、原因和 `owner_lost_confirmed=true`。旧令牌失效，原因中勿写令牌。此确认不提供多用户身份认证。

## 采用与替代

优先使用当前节点或接续动作中的运行摘要，核对冻结输入或原始证据时再读完整运行。`metadata.review_materials` 只记录[审片材料](../../../../src/lfo/canvas/review_materials.py)准备结果。准备失败保留原生成结果，不重提。连续动作须看实际视频。

按[采用版本与后期](creative-handoff.md#采用版本与后期)区分 `INCONCLUSIVE` 重开、成功运行中 `REJECT` 视频的派生版审片和不可替换的 `ACCEPT`。明确替代时，旧节点可记 `data.superseded_by`。仅范围内同类型新节点已采用且无执行单元阻塞时，旧的已成功但拒绝或待核实的候选可退出阻塞。保留历史及原有下游绑定，逐项核对实际采用文件，不跳过运行中或结果未知的请求。
