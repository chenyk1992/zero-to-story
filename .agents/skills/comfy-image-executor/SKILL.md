---
name: comfy-image-executor
description: 仅供 Canvas worker 执行或诊断本地 Qwen Image 2.1 生图与参考图编辑。
---

# 本地 Qwen 图片执行

[输入契约](capability.json) · [画布执行与恢复](../../../guides/ai-system-prompt.md#唯一执行入口)

沿用冻结提示词。按实际输入顺序标注 <image1> 等；编辑以首图为目标。去背景须明确透明要求并启用 transparent 检查，不承诺未编辑区域逐像素不变。影视模板由 zero-to-story 选择，产品、服装、海报与网格由[视觉资产](../visual-design-creator/SKILL.md)选择。见[Qwen 指南](../../../guides/qwen-image.md)。
