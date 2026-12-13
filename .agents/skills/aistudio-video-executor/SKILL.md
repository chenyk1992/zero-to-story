---
name: aistudio-video-executor
description: 仅供 Canvas worker 执行或诊断 AIStudio2API Gemini Omni 文生、首帧及多参考视频任务。
---

# AI Studio Gemini Omni 视频执行

[输入契约](capability.json) · [画布执行与恢复](../../../guides/ai-system-prompt.md#唯一执行入口)

首尾帧、参考音频或 Google Flow 积分要求不能由本通道替代。超时、断连、404 或服务重启丢失历史时保留原任务 ID 和未知状态。只核实原任务，明确失败或安全拦截才记失败。
