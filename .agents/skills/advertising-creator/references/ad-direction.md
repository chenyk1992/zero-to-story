# 广告导演与表达

先确定观众看完后要理解、感受或采取什么行动，以及现有资料支持哪些产品事实；据此选择品牌感受、使用演示、卖点证据、场景剧情或口播说明作为主导关系。创意落到具体受众处境与品牌用途；当品牌记忆是目标时，既可沿用既有识别资产，也可在已定品牌方向内设计新的声画记忆点。可用“换成竞品后，哪些部分失去理由”启发差异，但不作硬性筛选；品类氛围等目标也可采用更普遍的表达。品牌事实、性能与标准字仍按可靠资料执行。

涉及使用条件的产品主张，在可拍稿里让条件跟效果一起可见或可听。例如先看见杯盖锁紧，再展示倒置；片尾可读文字和声音可补足条件。活动或招募片使用往期素材时，在可拍稿确定哪些画面是回顾，哪句旁白或哪张落版交代本次日期和参与方式。

围绕主导关系设计观众能看见、听见的事件。它可以来自产品使用、材料变化、人物选择、信息揭示，也可以是偏感受或陈列的视觉段落。镜头记录观众获得的新信息、主动作、起止状态、文字与声音；商品露出时机和阅读窗口按本次策略与信息量安排。

| 需求 | 按需方法，不转主责 |
| --- | --- |
| 产品主角、材质/结构与品牌视觉 | [产品展示](product-showcase-direction.md)，先选一个可见事件，再发展摄影、图形和声音；具体机位视场与商业布光可查[摄影与布光参考](../../zero-to-story/references/camera-and-lighting-direction.md) |
| 剧情中卖点直接造成一次可见状态倒置 | [反转广告创意](twist-ad-ideation.md)负责创意搜索与自筛；反转机制与商品因果仍在[通用反转](../../short-drama-screenwriter/references/reversal-design.md)与[产品因果](product-causality.md) |
| 动态字体、主体与图形共演 | [构图与字体](../../mg-voiceover-animation-generator/references/composition-and-typography.md)，广告保留文案、主张与全片计划 |
| 字形/排字或包装材料仍不具体 | [字形选型](../../visual-design-creator/references/type-and-layout-choices.md)、[包装风格](../../visual-design-creator/references/packaging-style-directions.md)，在已定整体方向内形成设计；不重写品牌标准字或已定文案 |
| 材料声音、留白或声画先后关系 | [声音互动](../../music-video-creator/references/sound-image-interaction.md)，已有歌曲/原声和产品事实优先，结论回当前广告声音栏 |
| 宣发中的片头/卡司/片名序列 | 委托[标题序列](../../title-sequence-creator/SKILL.md)的限定成果，不将完整广告转成片头流程 |
| 游戏宣传中的电影化动作与HUD | [游戏导演](../../zero-to-story/references/game-cinematic-direction.md)，广告持有产品事实与全片主源，HUD不冒充真实引擎操作证据 |
| 叙事反转/喜剧 | [反转](../../short-drama-screenwriter/references/reversal-design.md)、[喜剧](../../short-drama-screenwriter/references/sitcom-writing.md)与[空间拍法](../../zero-to-story/references/sitcom-direction.md) |
| 克制反应 | [表演](../../zero-to-story/references/performance-direction.md)，正常速度/情绪极性/对白保留 |
| 慢动作/冻结/环绕 | [时间效果](../../zero-to-story/references/time-effects-direction.md)，动作、声音、恢复窗不冲突 |
| 对称复古童话 | [空间风格](../../zero-to-story/references/symmetric-storybook-style.md)，用户颜色/媒介/画幅优先 |
| 海报/IP网格 | [静态版式](../../visual-design-creator/references/poster-grid-layout.md)与[八类动效](../../visual-design-creator/references/layout-motion-handoff.md) |
| 参考广告/替换 | [分析变更](../../video-deconstruct-analyzer/references/recreation-change-plan.md)，只改授权项 |
| 软件/网页/App 真实界面演示或混合产品片 | 按下方[产出通道预检](#产出通道预检生成画面与真实界面代码渲染)划分生成段与真实界面/代码渲染段，精确界面文字与操作按[共同文字交接](../../canvas-workspace/references/creative-handoff.md#逐项文字与时间)处理 |

## 产出通道预检：生成画面与真实界面/代码渲染

商业短片进入详细分镜前，当需求涉及数字产品、SaaS/网页/移动端界面、数据看板或高精度版式时，先按以下五项事实判断产出通道（普通纯真人剧情或实物 TVC 直接走生成通道，无需额外询问）：

1. **画面主角**：真人表演、实景环境、物理材质光影主导 → 倾向 **视频生成通道**（H3 + Canvas）；真实软件界面、交互流程、数据图表或精确排版主导 → 倾向 **真实界面录屏 / 确定性代码渲染通道**。
2. **保真精度**：界面文案、数字指标、UI 控件与品牌版式要求分毫不差 → 不能交由视频生成模型重绘（生成画面内小字与精确 UI 易漂移），须使用真实界面素材或代码逐帧渲染。
3. **素材前提**：真实界面/代码复刻必须已有可截图或可录屏的真实页面/产品状态（公开数据核准后使用，客户/内部/密钥等敏感数据在采集前脱敏冻结，视觉字体/色板/圆角沿用产品自身设计规范）；若产品尚无真实界面、仅有概念想法，说明限制后退回概念示意生成或 MG 图形隐喻（[mg-voiceover-animation-generator](../../mg-voiceover-animation-generator/SKILL.md)），不冒充实机演示。
4. **帧级卡点与可编辑源码要求**：要求逐帧确定性卡点、可复现源码交付时，核对当前项目已接入的代码渲染能力范围（如复古实物拼贴走 [retro-collage-motion-film](../../retro-collage-motion-film/SKILL.md)，实验与数据可视化走 [vibe-knowledge-film](../../vibe-knowledge-film/SKILL.md)）；超出既有工具能力的复杂 2.5D UI 工程如实说明缺口与实机录屏后期替代方案，不虚构未接入渲染器。
5. **投放用途决定开场形态**：官网首屏注重静音自明与前 3 秒出产品核心画面；应用商店预览优先展示真实核心操作；发布会大屏留出阅读与呼吸余量；社媒信息流强化开场钩子与清晰字幕。

**双通道混合接力**：同一支产品宣传片可组合两条通道——真人使用场景、品牌情绪与概念空间走 H3 生成通道，屏幕内的精确操作与数据面板走真实录屏/代码渲染后期通道，在 `ad_plan` 镜头表中逐镜标明通道归属并在最终时间线合成。定形态时先简报倾向与边界，核完可用界面素材后再锁定分镜落点。

## 开放式构思

表达路线或场景未定时，给少量差异明确的创意，每项写观众目标、产品作用、一个具体事件及适合形式。已有脚本直接深化其拍法；整体方向未定时按[风格推荐](../../zero-to-story/references/style-selection.md)补媒介、美术与气质，参考只约束它实际选定的部分。自主创作授权内选定方向并继续，生成授权另按共享规则处理。

主源只维护当前广告事实，专业稿只承接限定范围。宣传叙事不冒充真实测评；夸张按已建世界规则，性能主张仍有独立依据。缺关键证据可交概念/未知，不把未证实镜头列可生产。
