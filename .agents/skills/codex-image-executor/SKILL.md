---
name: codex-image-executor
description: 仅供 Canvas worker 执行或诊断本机 Codex CLI image_gen 生图与参考图编辑。
---

# 本地 Codex CLI 生图执行

[输入契约](capability.json) · [画布执行与恢复](../../../guides/ai-system-prompt.md#唯一执行入口)

编辑时核对原图及指定不变量。画幅偏好与实际交付像素分开，以输出 PNG 为准。超时无产物保留未知状态；明确报错时检查当前运行的标准输出和错误日志。
