# 跨镜状态

只处理影响下一镜的事实。沿用主源中的角色 ID、阶段造型和声音来源，按[人物文字锚点](creative-assets.md#人物与场景文本锚点)保留稳定特征。镜头号、图槽编号、演员位置都不能代替身份。轻量档在现有分镜行交代变化和接点即可。

## 从上一状态进入本镜

1. 找到同一故事时间线中最后一次确立相关事实的镜头。插叙、平行剪辑和遮挡后按各自来源取值。画外、背影和暂未出现不意味着人物换装或道具消失。只继承已经确定的事实，未看清的关键项留待核实。

有选段时分别记录素材实际尾帧和成片出点前一帧。按观众看到的出点检查位置、视线、动作相位和余音。中途切走后再切回，写明画外时间里动作前进多少。若成片停在素材中段，禁止把完整素材尾帧误作接点。需要精确承接时核实已采用版本的目标帧及派生路径，无法绑定时标明依赖。

2. 区分固定身份与阶段造型。位置写场景参照物或人物相对关系，反打重新推导画面左右。记清动作已完成到哪一步、谁握着什么、下一镜从哪里接。换装、移交或跳时的变化在实际发生段写清依据。声音按说话人、采用音源与时间窗交接，画外音不强制人物入镜。
3. 有实际生成结果时，按[视频验收](video-qc.md)核实对应采用版本和末态。若与计划不同，先决定是否采用偏差，再更新受影响的状态、下游草稿与输入。保留历史版本。依赖真实首帧时按[共享规则](../../../../guides/ai-system-prompt.md#关键硬门)绑定已采用尾帧。没有结果时只记录计划。

## 蓝图字段

完整档沿用 `state_before` 和 `state_after`。状态键为平铺字符串，按需使用 `person.<角色ID>.look`、`.voice`、`.position`、`.action`，角色须在本场 cast。独占持有用 `prop.<物件ID>.holder`，值为本场一个角色 ID 或 `unheld`。短暂共同握持在动作内描述，边界确需多人共持时另用 `prop.<物件ID>.grip` 记录各自接触位置。地点、画外线索等可沿用自定义键。

跨场有依赖时在目标镜头声明 `carry_from`。每一项把当前进入状态的键指向较早镜头的同名结束状态。下例中造型来自 C001，持伞人来自 C004；插叙后接伞人已持伞，不重复交接。

~~~json
{
  "carry_from": {"person.lin.look": "C001", "prop.redUmbrella.holder": "C004"},
  "state_before": {"person.lin.look": "raincoat-v2", "prop.redUmbrella.holder": "he"},
  "state_after": {"person.lin.look": "raincoat-v2", "prop.redUmbrella.holder": "he"}
}
~~~

只声明未改变的键。没有跨镜依赖可省略或填空对象。同场连续镜头仍完整交接进出状态。校验器比对声明的键、人物、持有人及首末事件共有键，不能推断未声明的事实，也不代替画布实际采用记录。

## 采用版本

确认实际末态后，将少量跨镜事实按蓝图原键写入 Canvas 审片 end_state。在完整工程的 generation.accepted_states 中以来源 Panel 的最后一个 Shot ID 为键，值记录明确采用的 run_id 和 output_sha256。来源节点的 data.panel_id 或未填时的节点 ID 对应蓝图 Panel。只有实际确认的版本填入此表，未填仍是计划检查。新生成的候选不自动替换采用版。

交接前按[定稿预检](../../h3-prompt-writing/references/prompt-validation.md#跨阶段复核)检查受影响 Panel。只沿目标镜头的 carry_from 比对对应键。遇到 CONT-DRIFT，核实实际差异和采用决定，再更新来源计划、依赖它的镜头进入状态及关联事件，必要时更新提示词或重绑真实尾帧。若来源身份、版本、文件摘要或当前有效性不符，先解决 CONT-VERSION。采用记录未写清所需事实时保留 CONT-EVIDENCE。该检查只读，不改历史快照，不重提。

## Canvas 普通影视预检

普通影视可在 `graph.workspace.story_production` 开启只读连续性预检。蓝图仍是项目主源，Canvas 只绑定蓝图路径、SHA-256、节点到 Panel 的映射和预检模式，不复制完整蓝图或另建采用账本。

~~~json
{
  "workspace": {
    "story_production": {
      "schema_version": 1,
      "mode": "report",
      "blueprint": {
        "path": "workspace/projects/<project_id>/creative_blueprint.json",
        "sha256": "<blueprint sha256>"
      },
      "panels": {
        "<canvas node id>": {"panel_id": "P017"}
      }
    }
  }
}
~~~

`report` 模式返回覆盖情况和显式关系发现，不阻断未声明或仅计划的依赖。`block` 模式只阻断已声明并且已有采用依据的 `CONT-VERSION`、`CONT-DRIFT`、`CONT-EVIDENCE`、`CONT-TAIL` 或素材摘要错误。没有 `story_production` 的旧画布保持原行为。报告中的“仅计划”表示缺少实际采用依据，不能写成连续性通过。

该预检仍然不能识别花篮悬浮、动作惯性和观众是否理解。关键过程必须正常速度连看。剪辑完成后根据实际放映顺序和源入出点生成接缝窗口，只复核受影响切点。
