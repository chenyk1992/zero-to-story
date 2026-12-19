# H3 定稿提示词检查

保存草稿后按需检查当前版本。调用方仍须核对[人物覆盖](../../zero-to-story/references/creative-assets.md#人物与场景文本锚点)、造型、动作、说话人与音轨归属；成片另做视听验收。

当前格式依据见[基础格式](base-en.txt)和[全参考格式](ref-en.txt)。检查项的外部问题清单参考来自 [chenyk1992/manju-laoli-skill](https://github.com/chenyk1992/manju-laoli-skill) 固定版本 [`079df685f7cf2f0de635362bd359c233db38f9fe`](https://github.com/chenyk1992/manju-laoli-skill/tree/079df685f7cf2f0de635362bd359c233db38f9fe)；脚本按本项目 Canvas 契约独立实现，未移植其代码。

## 调用时机与命令

用[只读检查器](../scripts/validate_prompt.py)的 `--help` 查看参数。传入当前画布、节点与刚读到的版本；有蓝图时同时指定蓝图和 Panel。检查不授权生成。

## 可选人物绑定

已确定本次人物和素材对应关系时，可在当前 `generation.panel_plans[]` 增加 `h3_bindings`。下例中独立首帧的 `first_frame_guide_source` 为 `open`，画布普通图片依次为 B、A，A 先发声。`paths` 用蓝图素材键索引快照中原样的 `path`，`characters` 用人物 ID 索引，发声时与 `dialogue[].speaker` 一致。只填已确定的项，纯文字发声可只填 `speaker`。

```json
{
  "h3_bindings": {
    "paths": {"open": "open.png", "a": "a.png", "b": "b.png", "mix": "mix.wav"},
    "characters": {
      "A": {"subject": 2, "speaker": "S1", "picture": "a", "audio": "mix"},
      "B": {"subject": 1, "speaker": "S2", "picture": "b", "audio": "mix"}
    }
  }
}
```

检查器按快照的实际图片、音频列表分别编号。独立首帧另查 `first_frame`，同图兼作普通参考时核对 `reference_keys`。上例中 `<Subject 2> is the singer in <Picture 2>.` 对应 A，`<Audio 1> is the mix for <Subject 2> (S1) and <Subject 1> (S2).` 声明共用音频。每个 Subject 和 S 编号只绑定一个人物。

按 Shot 内 `dialogue_ids` 顺序逐字比对 `<d>` 正文和标点，再核对该镜开始或上一句结束至本句之前的发声编号。已绑定的发声与唯一编号冲突、整镜缺少所需编号、要求的输入槽为空会报错。旧蓝图缺绑定、路径缺失或重复、定义归属不唯一、同镜多句共用编号且逐句归属不明、多声部和混音实际声源保留 `unverified`。不按文件名、人物外观或歌词内容猜测归属。

## 混合叙事与后期对白范围

仅为明确交后期发声的句子传入 `--post-dialogue-id`，保留主源原文。按实际音轨验收；不要把排除列表写入提示词或提供方选项。

## 结果解释

| 状态 | 退出码 | 含义与下一步 |
| --- | --- | --- |
| `passed` | 0 | 已覆盖的机械检查没有错误，也没有相关未知项；仍需按原流程确认当前输入和验收实际媒体。 |
| `needs_review` | 0 | 没有确定性错误，但有警告或 `unverified`；主会话核对相关事实，不自动增加用户审批。 |
| `failed` | 1 | 当前草稿存在明确的格式、时序、槽位或可比对计划错误；修正草稿后重新读取并检查。 |
| `unavailable` | 2 | 服务、readiness、版本、有效输入或 JSON 输入无法作为本次结论的可靠依据；先解决具体缺口，再从当前版本检查。 |

`unverified` 不是通过，也不等同错误。它表示现有结构没有足够依据去自动判断，例如 R2V 的第 0 帧视频引导、蓝图未记录的切点，或不能唯一归属的跨镜对白。检查通过只代表该版本的文本和当前可检查输入没有发现确定性错误；它不表示生成已提交、媒体已产生或结果已经 `ACCEPT`。

提示词、参数、运行时素材、相关蓝图或 Canvas 版本改变后，重新检查受影响的当前 Panel。输入没有变化时，不需要为了形式重复扫描整章。草稿阶段可以继续创作；生成前 Canvas readiness 报出的实际素材或能力缺口不能由本检查器覆盖。

## 跨阶段复核

提供蓝图和 Panel ID 时，命令在两次只读快照上复核[采用末态](../../zero-to-story/references/shot-continuity.md#采用版本)。若依赖实际尾帧，将当前 panel_plan.tail_from 指向对应来源 Shot ID，核对已采用的独立首帧来源与视频摘要。镜头之间只传事实时不绑定尾帧。

h3_bindings.characters 中的 look 和 voice 填已确认的造型、音色版本 ID，与该角色在镜头 state_before 中声明的同名状态核对。h3_bindings.sha256 按 paths 的同一资产键记录已核准文件的 SHA-256 小写十六进制值。仅核实当前快照实际接入且位于媒体目录内的文件。换图、换声或换版后，先确认新内容，更新受影响的绑定并重查，不从当前文件盲目重算来消除报错。角色槽号、发声人和逐字对白仍按上文核对。

若镜头进入状态已声明角色造型或音色，绑定该角色的 picture 或 audio 时须同时写明对应的 look 或 voice。使用 tail_from 时，除来源视频外还核对独立首帧文件与衍生素材 sha256，摘要缺失或内容变化均报告 CONT-TAIL。
