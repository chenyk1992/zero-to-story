# 部署与试听参考

## 来源与适用版本

准备参数依据 2026-09-14 读取的上游源码；运行时以安装版本和 MCP `nodes` / `validate_workflow` 的实时结果为准。

- [Qwen3-TTS 官方模型和音色说明](https://github.com/QwenLM/Qwen3-TTS)：Eric 为四川方言成都男声；1.7B CustomVoice 支持指令控制。
- [插件说明](https://github.com/flybirdxx/ComfyUI-Qwen-TTS)：安装、模型搜索和 attention 选项。
- [节点实现](https://github.com/flybirdxx/ComfyUI-Qwen-TTS/blob/main/nodes.py)及[节点注册](https://github.com/flybirdxx/ComfyUI-Qwen-TTS/blob/main/__init__.py)：核对真实字段与类名。

## 获准安装后的最小范围

1. 确认运行中 ComfyUI 对应的安装目录与 Python，记录依赖版本。项目 `.venv` 与 ComfyUI 的 Python 可能不同。
2. 仅添加 `ComfyUI-Qwen-TTS` 插件，记录取得的 commit。检查 requirements 与当前环境差异后再安装缺失依赖，不直接覆盖 Torch/CUDA。上游 README 指明 transformers 4.57.3 或具有其兼容补丁的 5.x；不能只依据 requirements 中较宽的下限认定兼容。
3. 按[预检](../scripts/preflight.py)核对所选模式的权重及独立 Tokenizer；先核实安装与下载授权。
4. 本次 v1.0.7 源码的加载器只遍历模型根的直接子目录，使用 `models/qwen-tts/<模型名>/`。README 中带 `Qwen/` 的嵌套示例不能直接套用；独立 Tokenizer 检查也使用不带该层的目录。各模型内的 `speech_tokenizer/` 与独立 Tokenizer 都须具备，不能互相替代。Canvas 执行前分别核实，CLI 配置须对应运行中的本地安装。
5. 确认现有任务状态，在可重启时重启 ComfyUI，然后重新检查节点；有目录但无节点时检查导入日志。

Python 兼容性和显存占用由实际导入、加载及短句生成验证。模型文件大小不等于显存需求。首次优先 sdpa，不为加速额外安装 Flash Attention。

## 最小验证

用[预置草稿](../assets/eric-smoke.json)核对本机实时节点。旧版 SaveAudio 迁移到 SaveAudioAdvanced 时核实动态 format 字段。工作流样例不授予提交权限。获授权后只通过 [Canvas TTS](../../../../guides/canvas-tts.md)试听，分别判断技术结果和口音。
