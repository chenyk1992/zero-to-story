---
name: qwen3-tts
description: 准备 Qwen3-TTS 配音、声音设计、授权克隆、参考转写与听审。Eric 为成都预置男声。纯离线预置或设计快照用 scripts/tools/build_tts_snapshot.py。
---

# Qwen3-TTS 语音与角色音色

实际生成和试听遵守[共享规则](../../../guides/ai-system-prompt.md)和[画布操作](../../../guides/canvas-tts.md)。只装配预置或设计快照时直接使用[离线构建器](../../../scripts/tools/build_tts_snapshot.py)，不做生产预检。

## 模式选择

按[音色与表演](references/modes.md)选预置声音或设计原创角色。保留原台词，改写四川话时先展示改稿。声音描述与台词分开；已指定交付语速时，不在表演指令里重复加速。

克隆须听过已授权的参考音频，核实来源、用途和实际转写。仅用户明确选择 `x_vector_only` 时可省略转写，仍须听审。不得用目标台词或 ASR 代替核对。

## 准备与执行

生成前做[只读预检](scripts/preflight.py)，部署差异见[安装参考](references/setup.md)。通过画布确认一次，状态未知时核实原任务。

## 角色复用与验收

听实际交付文件，检查错漏字、发音、情绪、音色和句尾。未听审保留 INCONCLUSIVE。复用设计声音时，保存已采用的音频、转写、授权、来源和摘要，供 Base 引用；种子和描述无法固定角色声线。见[离线工具](references/tools.md)。
