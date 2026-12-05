# H3 Pika Flex 6 步加速指南

`comfy-h3` 默认推荐使用 **`pika_flex_int8`**（6 步 Pika Flex LoRA + INT8 ConvRot 权重与视频 VAE），并保留 **`pika_flex_nvfp4`** 作为 6 步备用方案与 **`native`**（≥ 8 步）原生路径。

## 采样配置总览

| `sampler_profile` | 固定/允许步数 | 扩散模型 | 视频 VAE | LoRA 加载节点 | 适用场景 |
|---|---|---|---|---|---|
| `pika_flex_int8`（推荐） | `6` 步 | `minimax_h3_*_pruned_int8_convrot.safetensors` | `minimax_h3_video_vae_int8_convrot.safetensors` | `LoraLoaderModelOnly` | 默认主力：画面与面部锐度更稳、显存开销显著低于原 8 步方案 |
| `pika_flex_nvfp4`（备用） | `6` 步 | `MiniMax_H3_*_pruned_nvfp4.safetensors` | `minimax_h3_video_vae_int8_convrot.safetensors` | `LoraLoaderBypassModelOnly` | 备用 4-bit 量化方案（部分高纹理/面部细节略柔和） |
| `native` | `>= 8` 步 | `minimax_h3_*_pruned_int8_convrot.safetensors` | `minimax_h3_video_vae_fp16.safetensors` | 无 | 原生未蒸馏采样对照与高步数精调 |

## Pika Flex 6 步工作流结构

Pika Flex 模板均仅使用 ComfyUI 内置节点，无需额外自定义节点：

- 调度器与采样器：`ManualSigmas`（7 点：`1.0, 0.972973, 0.923077, 0.8, 0.571429, 0.333333, 0.0`）+ `KSamplerSelect`（`lcm`）+ `SamplerCustomAdvanced`。
- 引导器：`BasicGuider`。
- 加速 LoRA：
  - FL2VA（`t2v` / `i2v` / `fl2v`）：`pika_h3_flex_fl2va_v1_bf16.safetensors`（`strength_model = 1.0`）
  - R2V（`r2v`）：`pika_h3_flex_ref2va_v1_bf16.safetensors`（`strength_model = 1.0`）
- 可选解码选项：`video_decode=tiled` 时替换视频 `VAEDecode` 为 `VAEDecodeTiled`，音频解码与音视频合并连线保持不变。

## 实测对比记录（本机 RTX 5080 16GB + 32GB RAM）

测试规格：`1056×608`、`24fps`、`5.167s`、ComfyUI `0.47.2`、同种子同提示词对照：

| 模式 | `sampler_profile` | 种子 `seed` | `provider_wait`（纯 Comfy 执行） | `total`（含前置） | 观察结论 |
|---|---|---|---|---|---|
| `t2v` | `pika_flex_int8` | `20261205` | `133.73s` | `215.31s`（含 74.36s 冷启动） | 人物肤质与边缘锐度更好 |
| `t2v` | `pika_flex_nvfp4` | `20261205` | `113.03s` | `122.15s`（热态） | 略快但面部细节轻微柔化 |
| `r2v` | `pika_flex_int8` | `20261206` | `119.37s` | `130.57s` | 主体一致性与皮肤清晰度更优 |
| `r2v` | `pika_flex_nvfp4` | `20261206` | `123.09s` | `133.71s` | 人物纹理相对偏软 |

相关规范与操作参数见[工作流约定](workflow-conventions.md)与[执行协议](../.agents/skills/comfy-video-executor/references/execution.md)。
