---
name: google-flow-relay
description: 用户明确选用 Google Flow 网页订阅积分生成多镜视频时，沿用 zero-to-story 分镜与素材，优先调用独立部署的外部 google-flow-mcp，未安装时退回通用浏览器流程；按一次文字授权提交、收片审片，后期统一收口至项目核心剪辑链路。
---

# Google Flow 接力薄规则层

遵守[项目共享生产规则](../../../guides/ai-system-prompt.md)。本 Skill 只作为**薄规则层**，在用户明确选用 **Google Flow 网页订阅积分**生成视频时启用；剧本、分镜、参考素材、审片采用与后期成片均留在主项目，不内嵌 Flow 页面 DOM 逻辑或重复剪辑脚本。

## 三层边界

1. **主项目层（`zero-to-story` / `canvas-workspace` / `lfo.media.story_edit`）**：通过 [zero-to-story](../zero-to-story/SKILL.md) 与 [canvas-workspace](../canvas-workspace/SKILL.md) 管理分镜、提示词、参考素材、审片采用与最终剪辑，不维护独立提示词导出或拼接脚本。
2. **独立外部 MCP 层（优先）与浏览器退回**：执行前先检查当前宿主是否已挂载独立外部 `google-flow-mcp`（Playwright + CDP 连接用户已登录 Chrome）。可用时优先调用其专用工具；未安装或未连接时平滑退回 [control-in-app-browser](../control-in-app-browser/SKILL.md) 通用网页流程。
3. **本薄规则层**：只约束批次文字授权、安全边界、四步接力流程与回填口径。

## 批次授权与执行边界

- **一次文字授权**：首次提交前，向用户列明 Flow 账号与项目、镜头或批次范围、模型、每镜生成次数（默认 `x1`）及可得的积分预估，取得明确文字授权后再提交。同范围、同输入继续沿用该授权；新增镜头、变更规格或超出原次数时，只确认超出部分。遇到超时或状态未知，先在原项目队列核对生成记录，确认前不重发。
- **严禁逆向与凭证触碰**：不提取 Cookie/Token、不操作 `flow2api` 等逆向网关、不绕过或破解 `reCAPTCHA Enterprise`；遇登录墙、生成前确认阻断或人机验证时，立即暂停并请用户在官方页面完成，随后核对原请求状态再继续。
- **保留原画布产物**：下载的 Flow 成片作为外部合法素材登记，保留原有画布运行记录与本地产物。

## 四步精简工作流

1. **准备分镜与素材**：直接通过 `canvas_read` 读取已保存的镜头规格、提示词与绑定参考素材，剥离 H3 专属标签（如 `<Subject N>`、`<Picture N>`、`retention_analysis`）并保持当前作品自身画风（严禁强加固定跨作品风格前缀）。
2. **授权提交与尾帧接力**：取得一次文字授权后，优先通过独立外部 `google-flow-mcp`（或退回浏览器流程）在官方 Flow 提交已就绪镜头。同镜需要连续接力时，优先使用 Flow 内置 Extend；需跨镜首帧接力时，等上游成片审片采用并提取真实尾帧后，以「帧」模式绑定首帧再提交下游镜头。
3. **批量收片、审片与归档**：统一下载 **`720p 原始尺寸`**（0 额外积分，不点付费重塑）至 `workspace/projects/<project_id>/flow_remake/clips/`。用 `ffprobe` 核对规格并按[故事视频验收](../zero-to-story/references/video-qc.md)做实际视听检查与采用记录；按[项目共享生产规则](../../../guides/ai-system-prompt.md)通过标准画布能力（如 `canvas_import_media` 或记录到节点 `derived_outputs`，不伪造 run）登记外部合法素材。
4. **后期成片**：统一配音沿用 [qwen3-tts](../qwen3-tts/SKILL.md)；剪辑拼接、混音与纯字幕压制统一使用项目核心 `python -m lfo.media.story_edit`（不另写独立剪辑脚本）。
