---
name: google-flow-relay
description: 用户明确选择在 Google Flow 网页消耗订阅点数生成多镜视频时，沿用 zero-to-story 分镜与资产，按「提示词导出 → 连点并发提交 → 批量收片 → 一键纯字幕/配音成片」四阶段人机接力生产。不绕过 reCAPTCHA，不替代画布本地 Comfy/AIStudio 后端。
---

# Google Flow 人机接力批产与后期

遵守[项目共享生产规则](../../../guides/ai-system-prompt.md)与[内置浏览器规范](../control-in-app-browser/SKILL.md)。本 Skill 只在用户明确选用 **Google Flow 网页**消耗其订阅点数时使用；上游剧本、分镜、参考图和验收沿用 [zero-to-story](../zero-to-story/SKILL.md)，统一配音沿用 [qwen3-tts](../qwen3-tts/SKILL.md)。

## 安全与合规边界

- **严禁自动点击生成**：Agent 只负责切换参数、挂载参考图与填入提示词；每次 `开始生成` 必须由用户在真实浏览器页面手动点击，绝不尝试绕过或破解 `reCAPTCHA Enterprise`。
- **禁止非官方逆向通道**：不操作 `flow2api` 等逆向网关，不提取 Cookie/Token 或接第三方打码服务。
- **不覆盖原画布产物**：Flow 重制片段与成片保存到 `workspace/projects/<project_id>/<ep>/flow_remake/` 与 `final/`，保留原画布节点和 H3 成片不变。

## 四阶段「连点并发 + 批量收片」流程

### 阶段 1：导出紧凑提示词包与一次传图

1. 运行 [export_flow_prompts.py](scripts/export_flow_prompts.py)，从画布 JSON 自动提取目标 Panel 的顺序、时长、画幅、参考图依赖，并把 H3 提示词转为紧凑英文 Flow 提示词（默认单条 `<= 1350` 字符，防止长会话浏览器子代理上下文截断）：
   ```powershell
   ./.venv/Scripts/python.exe .agents/skills/google-flow-relay/scripts/export_flow_prompts.py --canvas-json <canvas.json> --out-dir <flow_remake_dir>
   ```
2. **复用同剧 Flow 项目库**：同系列后续集数复用同一个 Google Flow 项目，仅把本集新增且不在库里的参考图集中复制到 `<flow_remake_dir>/refs/`，由用户在 Flow 素材弹窗一次性全选上传。

### 阶段 2：连点并发提交（每批 4–6 镜，不等出片）

1. Agent 切换 Flow 设置为 `视频` / `素材`（或用户指定的 `帧`）/ 目标模型 / 目标画幅与时长 / **`x1`**，按顺序挂载当前镜所需参考图并填入 `flow_batch_plan.json` 对应提示词。
2. 告知用户当前镜编号与预计点数，请用户点击 `→`（开始生成）。
3. **用户点完后不等出片**，Agent 立即清空输入框并挂载/填写下一镜，直到整批 4–6 镜全部在 Flow 后台并发排队。

### 阶段 3：批量收片与抽帧核查

1. 整批在 Flow 生成完成后，Agent 逐个打开各镜 `更多选项` → `下载` → **`720p 原始尺寸`**（0 额外点数，不点付费 1080p/4K 重塑）。
2. 复制到 `<flow_remake_dir>/clips/P00k.mp4`，用 `ffprobe` 和 6 帧接触表做技术与关键动作核查，对显著穿帮镜单独补点重生成。

### 阶段 4：一键故事片后期成片（默认纯字幕，不加 HUD 框）

1. 若本集有统一音色旁白/独白，按 [qwen3-tts](../qwen3-tts/SKILL.md) 在画布生成或克隆各句 `speech.flac`。
2. 准备精简 JSON 清单并运行 [assemble_story_final.py](scripts/assemble_story_final.py)：
   ```powershell
   ./.venv/Scripts/python.exe .agents/skills/google-flow-relay/scripts/assemble_story_final.py --manifest <manifest.json>
   ```
   - 保持原生分辨率与 `24 fps` 零裁边拼接，每段边界 `40ms` 音频淡入淡出。
   - 按实测语音时长自动落入对应镜头安全窗（仅超窗时温和 `atempo <= 1.15`），以 `sidechaincompress` 柔和压低原片环境/拟音轨后混音限幅。
   - **默认只压制底部干净中文字幕与 `.srt`，不生成任何英文 HUD 或悬浮框**；仅当用户明确要求且给出精确坐标/文案时才在清单 `overlays` 中声明。
3. 交付后检查输出成片的 `ffprobe`、`volumedetect`、全帧解码 0 报错和字幕抽帧预览图，并标明音频听审待用户实听确认。
