# H3 采样选择

本地 H3 优先考虑 `pika_flex_int8`。需要比较量化效果且设备支持 NVFP4 时可试 `pika_flex_nvfp4`，需要原生采样对照时选 `native`。由制作方明确选定配置，不自动切换。

`pika_flex_int8` 的四种视频模式默认在 LoRA 后接入 `BlockSparseAttention`，使用 `spark-attn`，保留比例 20%。序列短于 12,288 个 token 时节点使用常规注意力。`pika_flex_nvfp4` 和 `native` 保持原路径。

在视频节点的高级设置中，将「视频注意力」改为「常规注意力」即可单独关闭 Spark（`data.options.comfy.attention = "dense"`）。选回「按采样配置」或省略该字段时使用 `auto`。旧草稿下次执行时也遵循此规则。缺少 Spark 支持时可手动选择常规注意力。

`execution-report.json` 的 `attention` 记录提交的配置。核实实际加速时查看 ComfyUI 日志中的 `BlockSparseAttention` 和 `key-grouped`。在 RTX 5080 16 GB、32 GB 内存和 ComfyUI 0.49.0 上，1184×672、243 帧、四张参考图的单次热态对照中，6 步采样从约 165 秒降到 126 秒，画布总耗时从 232.05 秒降到 215.55 秒。

在 RTX 5080 16 GB、ComfyUI 0.47.2 上，1056×608、24 fps、5.167 秒的同种子对照中，INT8 样片的人脸与纹理较清晰。冷启动与热态耗时分开看；`provider_wait` 从提交返回计到观察到完成，可能包含排队、加载和轮询延迟，不能用来推算纯采样速度或显存峰值。

[采样约束](../.agents/skills/comfy-video-executor/capability.json) · [权重清单](install-guide.md) · [工作流约定](workflow-conventions.md)
