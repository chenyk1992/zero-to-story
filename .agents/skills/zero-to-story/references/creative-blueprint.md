# 创作蓝图与低成本预检

按[故事制作入口](../SKILL.md)选择档位。完整工程档把当前 `storyboard_brief.md` 编译为[蓝图 v2](../assets/creative_blueprint.v2.template.json)，在准备资产或视频前预检。简短或局部交付沿用原范围。用户已修改草稿时先做[版本协调](storyboard-brief.md#当前版本协调)，保留人工源中的原作出处、改编决定和导演判断。

## 编译顺序

1. 小说或梗概先形成[场景剧本](script-adaptation.md#从故事到场景剧本)，已有剧本用采用稿。解决影响本次制作的人物、道具、版本和结尾冲突。在人工源写好[人物辨识信息](creative-assets.md#人物与场景文本锚点)，包括跨镜配角和旁观者。场景记录有关人物，镜头只列必须辨认或承担关键动作的人物。
2. 为观众必须获得的信息写原文出处、可见证据和前后状态。按因果关系安排场景、Panel 和机位，明确相邻 Panel 的过渡由哪一段承担。六个节拍可以共用一个机位，节拍和语言要求留在人工源。
3. 按采用稿顺序逐字放入对白。按实际切点编排机位，保留同镜内相互影响的动作、并行反应与静观。仅在超出本片限额或出现实际控制冲突时回到[导演设计](storyboard-production.md#先做导演决定)处理受影响部分。无人物、无对白时，`cast`、`critical_characters` 和 `dialogue` 可为空数组。自然片可记录环境或注意力，末场写明如何收束。
4. 按真实首尾帧和参考需求[选择控制方式](storyboard-production.md#选择控制方式)，再决定资产策略。将规划材料与本次实际输入分开。
5. 用项目解释器运行[预检脚本](../scripts/validate_creative_blueprint.py)，命令见[故事制作入口](../SKILL.md)。`FAIL` 先修复受影响的输入，`NEEDS_REVIEW` 由主责核实提示，`PASS` 表示静态检查无发现。只有硬错误使退出码非零。修正后复核，输入未变时不重复检查。预检不授予生成权限。

跨场、插叙返回或隔镜继承时按[跨镜状态](shot-continuity.md)在目标 Shot 的 `carry_from` 写状态键与来源 Shot ID。只链接必须延续的事实。事件首末和镜头进出写了同一键时值须相符。

## 逐项文字分工

按[共同交接](../../canvas-workspace/references/creative-handoff.md#逐项文字与时间)在人工源逐项记录稳定 ID、Panel、机位、载体、精确文字、出现与变化窗口、生成或后期责任。对白字幕单独沿用逐字台词与后期分工。

Shot 的 `text_strategy` 只概括场景文字。无文字用 `none`，全部由生成承担用 `prompt`，含后期项用 `post` 并关联 `post_asset`。例如同镜有生成招牌 T01 和后期品牌落版 T02，摘要用 `post`，后期组只列 T02，H3 仍须写入 T01 及其窗口。不要为了填写摘要拆镜。

## 最小预检范围

结构、限额、状态衔接、对白归属和引用组合由[校验器](../scripts/validate_creative_blueprint.py)检查。[正反例](../../../../tests/skills/test_creative_blueprint.py)涵盖模板填写、模式组合、分镜板和首帧例外。替换模板中的列表项、状态键和值。`generation.limits` 是本作品的规划限额，具体能力另查当前画布。

镜头的 `scene_id` 与所属 Panel 一致，全片按 `order` 排列的镜头依次归入各 Panel。倒叙、交叉剪辑按成片播放顺序编号，故事发生的时间关系留在场景与桥接中。

- 汉字密度按整个 Panel 粗估。核实实际发声窗口、说唱方式和音轨，勿把中文提示套到其他语言或用来裁定短镜头容量。
- 说话人未列入场景时，核实旁白、画外来源或人物 ID。相邻机位的关键人物变化不直接推导入场或离场。交接时逐人核对文字描述、参考身份与站位，纯文字控制无需补图。

## `generation.panel_plans`

每个 Panel 记录一个执行计划。没有媒体控制要求的场景可用 T2V 和空引用。连续动作确需前段末态时，使用已采用的真实尾帧，规划中的路径不能替代实际素材。

- 使用 `storyboard_board` 时先确定网格和各格用途，再[一次生成或复用整板](creative-assets.md#r2v-自包含可变网格分镜板)。同一张板按一个图片参考处理，各机位复用同一 key。制板素材和板内单格不会自动传给 H3。
- 使用 `reference_assets` 时，按实际类型和用途绑定图片、视频、音频。不要把视频内音轨列作独立音频文件。仅在另有必要用途时追加参考。
- 本地 R2V 的独立首帧用 `first_frame_guide_source`。`runtime_input_keys` 先列引导，再列各机位普通参考的有序并集，重复素材只列一次。`reference_keys` 仅列普通参考。仅作引导的图片不占参考槽，也不用 `<Picture N>` 标签。同图另作普通参考时才分配标签。整张分镜板不能充当首帧。
- 交接 H3 时，可在当前计划的 [`h3_bindings`](../../h3-prompt-writing/references/prompt-validation.md#可选人物绑定) 中按人物 ID 记录已定的 Subject、发声编号和素材键，并将素材键对应到画布实际输入路径。旧蓝图可省略，定稿检查器只核对有依据的绑定。

## 接力与 Canvas 交接

规划可先于生成参数确定。制作前按[规格依据](../../../../guides/ai-system-prompt.md#制作规格与判断依据)补齐 `user_constraints` 中的像素预算、采样配置和步数，与故事板及当前能力核对。区分用户指定、作品沿用和主责推断。

按[Panel 交接](panel-execution.md)准备 H3 和画布草稿，授权、依赖和实际视听验收遵循[共享规则](../../../../guides/ai-system-prompt.md)。运行记录、采用结论与恢复状态留在画布。

## 历史叙事预检

历史完整工程在现有蓝图根部加入 `historical_story`。用本片实际问题和覆盖矩阵的事件 ID 替换下例。三个字段指叙事功能，可共享事件，允许倒叙，无固定镜数或时长。回应可以是人物代价、关系变化或证据仍有分歧。

```json
{"historical_story":{"question":"为什么他选择隐去恩人的姓名？","setup":"EV001","turn":"EV004","payoff":"EV006"}}
```

运行 `./.venv/Scripts/python.exe .agents/skills/zero-to-story/scripts/validate_creative_blueprint.py --history <蓝图路径>`。缺少该对象、问题或引用，引用不存在或指向 optional，均为错误。引用的事件复用 `source_refs`、`visible_proof`、状态与镜头校验。对象存在时普通命令同样检查。通用蓝图无此对象且未启用历史模式时保持原行为。

预检只查结构。证据能否支持因果、实际表演是否兑现转折，按[历史叙事指南](../../../../guides/historical-storytelling.md)复核。
