---
name: comfy-singing-executor
description: 由 Canvas worker 执行已确认的本地 MelBandRoFormer 人声与伴奏分离，回填实际 FLAC。用于分离执行适配和诊断；不编排歌曲，不从对话另行提交。
---

# 本地人声与伴奏分离

遵守[共享生产规则](../../../guides/ai-system-prompt.md)。`audio` 节点选择 `comfy-singing` / `melband-seedvc-44k` / `separate`，由画布 worker 启动 `scripts/execute.py`。使用官方本地 Comfy MCP、共享资源与机器锁，按冻结输入单次执行并回填真实人声、伴奏 FLAC；失败或未知不自动重提。

`melband-seedvc-44k` 是兼容已有分离节点的历史模型标识，当前只执行 MelBandRoFormer。一份实际歌曲接 `reference_audios`，描述写入 `prompt`；可选 `separator_model` 选择已安装分离权重，默认 `MelBandRoformer_fp16.safetensors`。adapter 预检模型，不下载或替换依赖。

按真实输出节点或提供方文件来源识别人声与伴奏，检查 FLAC 解码、有效时长与原曲的对应，保存哈希。内容状态保持 `INCONCLUSIVE`，待实际听审串音、音色和替换用途后判断。

当前仅支持 `separate` 分离模式，不支持的模式直接拒绝，不能静默改成分离。多人音乐由 [music-video-creator 的多人轮唱流程](../music-video-creator/references/multi-singer-workflow.md)规划，翻唱使用 [YuE2 执行器](../comfy-yue2-executor/SKILL.md)。
