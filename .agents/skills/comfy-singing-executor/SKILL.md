---
name: comfy-singing-executor
description: 仅供 Canvas worker 执行或诊断本地 MelBandRoFormer 人声与伴奏分离。
---

# 本地人声与伴奏分离

[输入契约](capability.json) · [画布执行与恢复](../../../guides/ai-system-prompt.md#唯一执行入口)

历史模型标识 `melband-seedvc-44k` 对应 MelBandRoFormer 分离。按输出节点或提供方来源区分人声与伴奏。听审串音、音色与替换用途前保持 INCONCLUSIVE。翻唱另用 [YuE2](../comfy-yue2-executor/SKILL.md)，编排见[多人轮唱](../music-video-creator/references/multi-singer-workflow.md)。
