---
name: google-flow-relay
description: 用户明确选用 Google Flow 网页订阅积分生成图片或视频时，沿用 zero-to-story 分镜与素材，通过 gflow-cli（北极星本地插件 MCP 工具或终端 CLI）生成、下载并归档；按一次文字授权提交、收片审片，后期统一收口至项目核心剪辑链路。
---

# Google Flow（gflow-cli）薄规则层

遵守[项目共享生产规则](../../../guides/ai-system-prompt.md)。本 Skill 只作为**薄规则层**，在用户明确选用 **Google Flow 订阅积分**生成图片或视频时启用；剧本、分镜、参考素材、审片采用与后期成片均留在主项目，不内嵌 Flow 页面逻辑或重复剪辑脚本。

## 调用方式

- **北极星内**：调用本地插件 `local.gflow-flow` 暴露的 MCP 工具（按需工具目录中的 `gflow_*`，如 `gflow_generate_image`、`gflow_generate_video`、`gflow_download_media`、`gflow_get_credits`、`gflow_list_models`、`gflow_extend_video`、`gflow_edit_video`）。
- **终端 / 脚本**：`gflow` CLI（如 `gflow image t2i`、`gflow video t2v`、`gflow download <media_id>`）。
- **账号与代理**：默认 profile `chenyakun1992`（`chenyakun1992@gmail.com`）；浏览器代理由 `<GFLOW_CLI_HOME>/.env` 的 `GFLOW_CLI_BROWSER_PROXY` 配置，输出目录默认 `C:\Users\Administrator\Downloads\gflow-cli`（`GFLOW_CLI_OUTPUT_DIR`）。
- **异步视频**：北极星单次 MCP 调用约 100s 超时，视频生成调用 `gflow_generate_video` 必须用 `wait: false` 返回 `task_id`，随后轮询输出目录中 `out_file` 指定的产物或调用 `gflow_reconcile_task` 结算状态。

## 批次授权与执行边界

- **一次文字授权**：首次提交前，向用户列明 Flow 账号与项目、镜头或批次范围、模型、每镜生成次数（默认 `x1`）及可得的积分预估，取得明确文字授权后再提交。同范围、同输入继续沿用该授权；新增镜头、变更规格或超出原次数时，只确认超出部分。遇到超时或状态未知，先用 `gflow_reconcile_task` 或在原项目核对生成记录，确认前不重发。
- **保留原画布产物**：下载的 Flow 成片作为外部合法素材登记，保留原有画布运行记录与本地产物。

## 四步精简工作流

1. **准备分镜与素材**：已有画布时通过 `canvas_read` 读取已保存的镜头规格、提示词与绑定参考素材，保持当前作品自身画风。视频按 [Omni 写作](../omni-prompt-writing/SKILL.md)从镜头事实直接定稿，已符合的原稿复用。`gflow_generate_video` 显式指定 `model: omni_1_2_flash`，核对模式、时长与绑定，首尾帧最长 10 秒。编辑与续写分别核对对应工具的模型支持，不可用时报告缺口，不自动换模型。图片沿用原有图像流程。
2. **授权提交与尾帧接力**：取得一次文字授权后，用 `gflow_generate_image` / `gflow_generate_video`（或 CLI）提交已就绪镜头，指定 `out_file` 写到项目目标目录。同镜需要连续接力时用 `gflow_extend_video` 或 `gflow_edit_video`；需跨镜首帧接力时，等上游成片审片采用并提取真实尾帧后，以 `mode: i2v` 绑定首帧再提交下游镜头。
3. **批量收片、审片与归档**：按 `gflow_get_credits` 记录余额变化；产物落到 `workspace/projects/<project_id>/flow_remake/clips/`。用 `ffprobe` 核对规格并按[故事视频验收](../zero-to-story/references/video-qc.md)做实际视听检查与采用记录；按[项目共享生产规则](../../../guides/ai-system-prompt.md)通过标准画布能力（如 `canvas_import_media` 或记录到节点 `derived_outputs`，不伪造 run）登记外部合法素材。
4. **后期成片**：统一配音沿用 [qwen3-tts](../qwen3-tts/SKILL.md)；剪辑拼接、混音与纯字幕压制统一使用项目核心 `python -m lfo.media.story_edit`（不另写独立剪辑脚本）。
