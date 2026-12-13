# 音色与表演

来源：[Qwen3-TTS 官方 README](https://github.com/QwenLM/Qwen3-TTS#python-package-usage)、[官方 Design then Clone](https://github.com/QwenLM/Qwen3-TTS#voice-design-then-clone)；2026-09-17 对照本机 flybirdxx/ComfyUI-Qwen-TTS v1.0.7 的 `__init__.py`、`nodes.py` 和 `qwen_tts/inference/qwen3_tts_model.py`。本次服务离线，源码核实不等于实时 schema/生成验证。

## CustomVoice

音色标识以[能力声明](../../comfy-tts-executor/capability.json)为准。母语通常更适合，Eric 不覆盖所有四川口音。

| Comfy speaker | 官方描述摘要 | 母语/口音 |
| --- | --- | --- |
| Vivian | 明亮、稍有锐度的年轻女声 | 中文 |
| Serena | 温暖柔和的年轻女声 | 中文 |
| Uncle_fu | 低沉醇厚的成熟男声 | 中文；官方写作 Uncle_Fu |
| Dylan | 清楚自然的年轻北京男声 | 北京话 |
| Eric | 活泼、略沙哑而明亮的成都男声 | 四川成都 |
| Ryan | 节奏感较强的男声 | 英语 |
| Aiden | 明朗、清晰中音区的美国男声 | 英语 |
| Ono_anna | 轻盈活泼的日本女声 | 日语；官方写作 Ono_Anna |
| Sohee | 温暖、情绪丰富的女声 | 韩语 |

表演指令可写“压低声音，带一点犹豫”。括号中的文字也可能被读出。

## VoiceDesign

描述示例：“成年女性，中低音区，温暖略带沙哑，普通话清楚，像面对熟人交谈，情绪克制。”台词选含自然停顿的一句完整话。保存描述、参数和实际音频；重新运行同一描述不等于复用同一角色。

## Base 克隆

参考转写记录原声实际说的内容。仅提取音色可能降低质量；不要为缺少转写而自行切换。Base 的表演控制未经验证。便携配置复用音频与转写，不保存模型内部状态；拒绝来源不明的序列化声音文件。

参考授权记录说明来源及允许用途。优先使用本次合成且可用于复用的虚构角色声音；不要擅自选择真实人物录音。技术检测不能证明授权或听感质量。
