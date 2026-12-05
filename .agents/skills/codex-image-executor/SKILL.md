---
name: codex-image-executor
description: 由 Canvas worker 通过本机 codex exec 调用 Codex 内置 image_gen 工具完成文生图与参考图编辑，单次提交并回填校验后的无损 PNG；不从对话绕过画布重复提交。
---

# 本地 Codex CLI 生图执行

遵守[项目共享生产规则](../../../guides/ai-system-prompt.md)与[画布指南](../../../guides/canvas-guide.md)。本 Skill 只负责将冻结后的画布图片请求交由本机 `codex exec` 单次执行并回填校验后的 `image.png`；不编写提示词，不由对话 Agent 绕过画布另行启动。

## 能力与输入边界

- 提供方标识：`codex-cli-image`（`execution: "script"`，资源键 `codex-cli-image`，默认并发上限 `2`，不阻塞本地 Comfy 或 `aistudio-video` 队列）。
- 模型：`codex-image-gen`（调用本机 Codex 内置 `image_gen` 工具，不依赖 `OPENAI_API_KEY`）。
- 模式：
  - `create`：文生图。
  - `edit`：参考图编辑（连接 1～6 张静态参考图，由 Codex 先 `view_image` 后保留指定不变量完成编辑）。
- 画幅偏好：`aspect_ratio` 作为明确构图偏好写入执行指令；实际像素尺寸以 Codex 内置 `image_gen` 输出并经 `ffprobe` 校验的无损 `image.png` 为准。
- 失败与超时语义：执行超时且未返回产出时记 `status: "unknown"`；鉴权或工具执行明确报错时记 `status: "failed"` 并保留 `codex.stdout.log` / `codex.stderr.log` 供排障，不静默切换其他图片提供方。
