---
name: comfy-yue2-executor
description: 仅供 Canvas worker 执行或诊断本地 YuE2 旋律翻唱和 SheetSage2 旋律提取。
---

# 本地 YuE2 旋律翻唱

[输入契约](capability.json) · [画布执行与恢复](../../../guides/ai-system-prompt.md#唯一执行入口)

按实际参考歌曲匹配歌词，不将角色名或编曲说明混入歌词。通过原任务 ABC 预览核对旋律。音色、伴奏另行处理；风格描述无法锁定歌手身份、人数、精确时长或逐词同步。听审前保持 INCONCLUSIVE，后续 MV 沿用实际采用音轨的时间轴。

[Comfy-Org YuE2 权重](https://huggingface.co/Comfy-Org/YuE2)采用 CC BY-NC 4.0，商用另核实许可。[多人轮唱](../music-video-creator/references/multi-singer-workflow.md)保留每份完整候选的真实 run，不拼接伪完整候选。来源乐句和最终混剪分别听审，沿用原曲伴奏。见[官方说明](https://github.com/multimodal-art-projection/YuE/blob/main/docs/covers.md)。
