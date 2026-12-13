---
name: comfy-video-executor
description: 仅供 Canvas worker 执行或诊断本地 Comfy H3 视频任务。提示词写作交 h3-prompt-writing。
---

# 本地 Comfy 视频执行

[输入契约](capability.json) · [画布执行与恢复](../../../guides/ai-system-prompt.md#唯一执行入口)

普通 R2V 的首帧独立于图片参考，音频参考不锁定成片原轨。仅按明确选择启用 `frame_zero_video_guide`：第一条视频参考变为带声前缀，结果含重叠段。不要为裁切擅自增加时长。裁切决定采用版时，首次审片前完成或走[派生与重开](../zero-to-story/references/video-qc.md#后期与采用状态)，不改绑已采用源与尾帧。

缺参或配置冲突时停止，不从模板补值。维护与诊断见[执行协议](references/execution.md)。等待时间包括排队和加载，未知指标留空。历史丢失但已保存纯图片参考 R2V 视频时，按[受控资源释放](../../../guides/local-windows.md#受控原视频资源释放)核验；资源释放不改变原任务未知状态。
