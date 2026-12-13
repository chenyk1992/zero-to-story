# H3 采样选择

本地 H3 优先考虑 `pika_flex_int8`。需要比较量化效果且设备支持 NVFP4 时可试 `pika_flex_nvfp4`，需要原生采样对照时选 `native`。由制作方明确选定配置，不自动切换。

在 RTX 5080 16 GB、ComfyUI 0.47.2 上，1056×608、24 fps、5.167 秒的同种子对照中，INT8 样片的人脸与纹理较清晰。冷启动与热态耗时分开看；`provider_wait` 从提交返回计到观察到完成，可能包含排队、加载和轮询延迟，不能用来推算纯采样速度或显存峰值。

[采样约束](../.agents/skills/comfy-video-executor/capability.json) · [权重清单](install-guide.md) · [工作流约定](workflow-conventions.md)
