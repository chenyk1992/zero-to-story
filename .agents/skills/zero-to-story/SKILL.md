---
name: zero-to-story
description: 影视剧、原创漫剧、叙事短片的导演入口。写一镜、局部改戏、剪辑分镜、跨镜人物一致性、为分镜选择 H3 模式与参考、影视验收判断均在此处理。按需从剧本推进到资产、提示词交接与成片。独立广告、歌曲和 MV 归各自入口。
---

# 故事到分镜与视频交接

遵守[共享规则](../../../guides/ai-system-prompt.md)。先写出人物做了什么、什么因此改变，再按交付范围设计镜头。

## 先判断当前任务

局部戏直接写画面与声音，沿用既有情绪曲线、场内变化与声场，不增加审批或固定快剪。保留人物与观众获知信息的先后，用当前景别能看清的动作表现反应及其起因。切点两侧对齐视线、持物和动作进度。连续跟拍保持轴线同侧，进出方向按画面坐标写，人物自身左右按机位换算。逐字对白随说话人落在镜头里。

指定 Google Flow 视频时，选型与定稿直接交 [omni-prompt-writing](../omni-prompt-writing/SKILL.md)，沿用导演分镜与素材，跳过 H3 格式。其他情况只问分镜模式或素材组合时，读[镜头选型](../../../guides/h3-mode-selection.md)。只问选型时说明选择、绑定与阻塞项即停。完整作品在明确每镜构图与衔接后做此判断，再按需准备资产。已定输入交提示词写作，尚未授权的制作不启动。

跨镜、反打和回忆按[跨镜状态](references/shot-continuity.md)继承造型、声音、位置、持物与动作。区分计划和采用末态，换机位重算画面左右，不重复已完成的动作。

## 创作与交付步骤

完整作品按[影视制作步骤](references/director-workflow.md)从当前进度接续。已有运行只跟进原任务。 声音优先保留同期声，按[场景听感与叙事目的](references/editing-rhythm.md#同期声与混音选择)决定局部处理。

1. 剧本与导演。按需读[改编](references/script-adaptation.md)、[调度](references/blocking-direction.md)、[动作](references/action-direction.md)或[表演](references/performance-direction.md)。题材风格、特殊拍法、参考研究和专业委托查[专项索引](references/director-routes.md)。

2. 分镜。按[剪辑节奏](references/editing-rhythm.md)先定情绪曲线、场内变化、快慢留白与动作省略，再拆镜头与剪辑入出点。简单原创至多 5 个 Panel 且无复杂跨场线索用[轻量档](assets/storyboard_lite.template.md)。超过 5 个、长篇、多集、跨场状态链或需完整账本时用[蓝图](references/creative-blueprint.md)，制作前做[预检](references/director-workflow.md#创作与交付步骤)。机位和局部改拍查[分镜设计](references/storyboard-production.md)。连续场景批量生成前先按该节奏文档预演。

3. 资产。按[人物与场景](references/creative-assets.md)维护稳定 ID、适用造型与必要参考。人物文字随镜头继承，不因登记就生图。

4. 交接。未指定平台且没有已定制作方案时直接写通用镜头描述，不假定 H3 或索要参数。明确为 H3 写改定稿才读[Panel 事实](references/panel-execution.md)并调用 [h3-prompt-writing](../h3-prompt-writing/SKILL.md)，已有定稿与当前输入一致时复用。保存、执行与依赖按[制作交接](references/director-workflow.md#创作与交付步骤)处理。输入齐全允许准备，是否提交由主会话按导演判断、实片反馈和本次授权决定。批量执行、原请求跟进和确定性后期可按需交给 `film-executor` 等有明确能力的影视执行者。
5. 实际结果按[视频验收](references/video-qc.md)连续视听、复查接缝，再按[连看诊断与局部重剪](references/video-qc.md#连看诊断与局部重剪)定位问题。生成素材与最终剪辑分开记录，成片剪辑走 `python -m lfo.media.story_edit`，优先在已有源素材内调入出点、J/L 与声场局部重剪；缺少必见动作或因果时才最小补拍。先判断结果是否改变后续拍法，再推进受影响依赖。仅有静帧或轨道信息时，声画同步保持未确定。最终采用、改戏、改剪和扩展授权由主会话负责。

## 返回结果

影视中的商品仍可作道具，品牌露出不自动转广告；现有作品局部改动保持原主责。参考[共同交接](../canvas-workspace/references/creative-handoff.md)协调源、文字/时间和采用版本。

按需交付故事板、蓝图、`character_assets.md` 或实际资产路径，注明未决依赖。归档遵守 [AGENTS.md](../../../AGENTS.md)。Canvas 保留原快照与媒体，替换片段复查受影响的[接缝](references/video-qc.md#替换片段后的接缝)。
