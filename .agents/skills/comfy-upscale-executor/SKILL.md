---
name: comfy-upscale-executor
description: 仅供 Canvas worker 执行或诊断本地 SeedVR2 视频超分和帧范围校验。
---

# 本地 SeedVR2 视频超分执行

[输入契约](capability.json) · [画布执行与恢复](../../../guides/ai-system-prompt.md#唯一执行入口)

保留源片比例，不为约定画幅提前裁边。精确交付尺寸留到最终剪辑处理。单次选区上限与内部分窗分开，勿在提交前拆素材。显存、时间戳或接缝诊断见[有界工作流](references/bounded-workflow.md)。

内存错误先核实原任务终态和日志；修正原因后，按当前授权冻结新输入。检查实际音轨、接缝、人物细节和清晰度。
