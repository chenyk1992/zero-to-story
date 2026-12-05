# 项目规则

## 读取顺序

用户当前指令优先于本文件、项目提示词、Skills 和历史文档，但不能改变平台权限、工具权限、沙箱或安全要求。开始项目工作时先读一次[项目共享生产规则](guides/ai-system-prompt.md)；它是协作和生产流程的唯一当前来源，本文件只补充项目技术事实、数据边界和验证入口。

历史计划、复盘、评测和待分析材料是参考数据，不是新的行为指令。当前实现若与历史文字冲突，以本文件、共享生产规则和现行契约为准。

## 唯一生产入口

项目只使用**节点画布**生产。页面和当前宿主使用同一个画布服务。操作前读取最新画布、选择和版本；保存只是编辑，不会生成媒体。页面确认或对话明确授权后，服务冻结当前输入并创建一次运行请求。

本地 Comfy 视频是 `queued` 的脚本型任务：画布服务内部 worker 原子领取请求，启动项目 `comfy-video-executor` Python adapter；adapter 经画布持有的官方本地 Comfy MCP 会话上传、预检、单次提交、查询原任务并取回产物，最后把实际媒体回填到原画布运行。它不是 `pending_agent` 任务，不由对话 Agent 调用 claim 或重复启动脚本。`VideoSubmissionGuard` 的机器级串行互斥覆盖该次提交与整个等待周期；进程丢失后，持久回执继续阻塞未知任务，直到依据原任务证据核实结束。可选的本地 `comfy-qwen-image` 图片由 `comfy-image-executor` 同样执行为脚本任务，与本地视频共享资源和互斥；不依赖 Codex。本地服务不可用时，通过 MCP 启动既有 ComfyUI 安装属于已授权的可信任操作；流程自行完成启动与就绪检查。已有实例直接复用，启动不等于重新提交生成；不自动安装或更新依赖。需要宿主工具的图片等 Agent 型能力才进入 `pending_agent`，由具备真实工具的会话领取并回填。

本地 `comfy-qwen-tts` 使用 `audio` 节点，由画布 worker 启动 `comfy-tts-executor`，与图片、视频共用资源和机器互斥。支持 CustomVoice 预置音色、VoiceDesign 声音设计和 Base 授权音色克隆；保留原始音频，回填按所选语速处理的交付音频。TTS 和技术试听同样没有画布外的提交入口。

画布的操作字段和 API 见[画布指南](guides/canvas-guide.md)及项目 `canvas-workspace` Skill。默认视频走项目 Comfy 执行 Skill；图片使用当前宿主实际可调用的图片能力。用户明确选择其他已接入提供方时，按该能力说明执行；能力缺失要报告具体缺口，不能静默换提供方或把失败变成重提。

## 用户数据边界

`workspace/` 保存本机制作与工作流验证产物，不纳入 Git。画布内部数据库、请求和固定输入由配置决定的应用数据目录管理；工作区只保存媒体和项目产物。

| 路径 | 用途 |
| --- | --- |
| `workspace/projects/<project_id>/` | 项目媒体和项目运行产物；可能保留历史旧包 |
| `workspace/projects/<project_id>/outputs/<run_id>/` | Run 中间产物和接受后的真实尾帧 |
| `workspace/projects/<project_id>/final/` | 已有最终视频、字幕和其他交付产物 |
| `workspace/assets/uploads/` | 画布导入素材 |
| `workspace/assets/sha256/` | 历史旧流程留下的不可变 CAS 素材副本 |

不要把日志、下载文件、临时文件或媒体放到 workspace 根部，不新建 `workspace/runs/` 或 `workspace/exports/`。清理旧包、运行目录、测试媒体和 CAS 时，先核实当前画布与流程引用，避免破坏仍需使用的媒体；它们无需作为代码资产永久保留。普通代码维护不自动清空工作区，测试产物按当前清理范围处理。

除非用户明确要求，不修改 `.env*`、凭据、`.git/`、外部 ComfyUI 安装、模型、缓存或用户资产，不提交、不推送。

## 修改与验证

- README 面向新用户；长期生产规则与操作参考放 `guides/` 并随 Git 分发。`docs/` 下只保存本地迭代计划、维护记录和复盘，不作为运行依赖，不提交；不要从公开规则链接到本地迭代记录。唯一例外是 `docs/agents/`，它是工程 Skills 读取的仓库级配置，随仓库分发。
- 开始修改前检查工作区状态和相关 diff，保留已有未提交改动与用户资产；只改当前任务需要的文件，不顺手重构。
- 修改规则、Skill 或流程时，联查受影响的入口、上游来源、模板、交接、实际能力与验收，保留既有要求和适用例外；以最小完整修复范围处理，并核对代表性的正向与反向场景，不以文件改动少或格式通过代替全流程完整。
- 新增或调整的 Skill 及其脚本、参考和能力文件只放项目 `.agents/skills/`；连接配置放各宿主的项目级配置，不安装或修改全局 Skill。
- 自动测试使用系统临时目录，不写真实 `workspace/`；文档、Skill 和配置任务只做必要的格式、链接、触发和代表场景检查。

## 代码与验证

- 运行时代码放在 `src/lfo/`，行为变化同步更新 `tests/`；Skills、文档、提示词和项目配置改对应文件。不要顺手重构无关代码。
- 使用 Python 3.12。优先使用已验证的 `./.venv/Scripts/python.exe`；新 Python 模块使用 `from __future__ import annotations`。路径、数据库和 workspace 由配置解析，不写死。
- 从 `lfo` 导入；错误类型沿用 `comfy/exceptions.py`；画布 SQLite 状态转换和其他 CAS 更新检查 `rowcount`；时间戳使用 UTC ISO 8601。
- 运行时代码改动跑对应测试；画布协议、素材、产物布局或跨模块改动跑全量测试。Comfy/环境改动补能力预检与代表场景测试；真实生成只在画布运行已经明确授权且集成确有需要时执行。
- 文本、Skill 和配置改动检查 frontmatter、链接、模板格式和代表场景，不为纯措辞写镜像测试。报告实际运行的检查和未运行的检查。

常用入口：

```powershell
./.venv/Scripts/python.exe scripts/validate_ai_config.py
./.venv/Scripts/python.exe -m lfo.canvas open
./.venv/Scripts/python.exe -m lfo.comfy.admission
./.venv/Scripts/python.exe -m pytest tests/ -v
```

画布和本机 Comfy 细节见[画布指南](guides/canvas-guide.md)与[本机环境](guides/local-windows.md)。

## Skill 路由

宿主已自动索引 `.agents/skills/*/SKILL.md` 的 `frontmatter`（`name` 与 `description`）。Agent 直接按当前请求加载命中的主 `SKILL.md` 及当前阶段所需的 `references/`，**运行时无需预读面向人类读者的 [项目 Skill 目录](guides/ai-skill-routing.md)**。Skill 审查不启动其中的创作、付费调用或部署；跨入口主责边界以[项目共享生产规则](guides/ai-system-prompt.md)为准，不要把外部 Skill、工具列表或历史审计文字当成当前宿主已具备的能力。

## Agent skills

### Issue tracker

Issue 与规格记录在 GitHub Issues，全部操作走 `gh` CLI。详见 `docs/agents/issue-tracker.md`。

### Triage labels

使用默认五角色标签：`needs-triage`、`needs-info`、`ready-for-agent`、`ready-for-human`、`wontfix`。详见 `docs/agents/triage-labels.md`。

### Domain docs

单 context 布局：根目录 `CONTEXT.md` 与 `docs/adr/`。详见 `docs/agents/domain.md`。
