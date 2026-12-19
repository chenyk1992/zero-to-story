---
name: comfy-upscale-executor
description: 仅供 Canvas worker 执行或诊断本地 RelayVSR 视频超分和帧范围校验。
---

# 本地 RelayVSR 视频超分执行

[输入契约](capability.json) · [画布执行与恢复](../../../guides/ai-system-prompt.md#唯一执行入口)

按原生倍率放大：`factor` 取 4（默认）或 2，`detail` 默认 0.7、范围 0～1，`seed` 固定 42。`start_frame` 与 `frame_count` 指定单次选区，选区时长不超过 15 秒；超出时在画布内裁短，不在提交前拆素材。放大沿用源片比例，不裁剪、不补边、不缩放，精确交付尺寸留到最终剪辑处理。

执行端整段只采样一次，按原生相邻关键帧区间解码，相邻区间共用的帧只写一次，输出 H264 增量编码并保持原倍率。显存、时间戳或接缝诊断见[有界工作流](references/bounded-workflow.md)。

内存错误先核实原任务终态和日志；修正原因后，按当前授权冻结新输入。检查实际音轨、接缝、人物细节和清晰度。
