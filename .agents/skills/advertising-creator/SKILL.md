---
name: advertising-creator
description: 创作广告、品牌/企业/活动宣传片和电商物料，结合用户想法与品牌目的推荐或继承整体风格，按需交付概念、文案、静态物料或视频成片。广告自己统筹剧情、音乐与动效表达；独立影视和歌曲/MV分别走原入口，局部专业任务保留原主责。
---

# 广告创作

遵守[共享规则](../../../guides/ai-system-prompt.md)。从受众需要和品牌目的出发，用有依据的产品细节形成记忆点。

## 当前范围与完成条件

| 请求 | 做什么、何时停止 |
| --- | --- |
| 概念、口号、文案 | 直接交稿。用措辞和节奏表现已知事实，不添功效或承诺 |
| 静态宣传/品牌物料 | 广告持有目标与文字，委托资产专能设计，检查所需实际图片即结束，不扩成视频 |
| 视频方案、脚本 | 让一个可见变化自然引出品牌。按时长写清画面和声音，给落版留足阅读时间，避免重复列规格 |
| 视频制作 | 生成前核对当前 Panel 的实际输入。完整成片首次交付按[协作说明](references/ad-collaboration.md)独立盲审 |
| 独立广告主题曲、只要音频 | music-video-creator主责，广告资料是输入，止于音频 |
| 现有影视/MV的局部品牌修改 | 保持原作品主责，只处理授权范围；独立电影宣发广告为新广告交付 |
| 中立产品说明/已定单Panel提示词 | 明确专业MG/Presenter/B-roll/H3请求按原范围，不因有产品机械广告化 |

歌曲广告选曲、音色或工具前按[音乐广告交接](references/production-handoff.md#音乐广告)核对商业许可，由广告主责整合实际音频。

## 视频广告入口的制作规格

进入视频制作时按[制作规格与判断依据](../../../guides/ai-system-prompt.md#制作规格与判断依据)在 `ad_plan` 记录用途、规格、声音、交付要求与依据，供下游继承。产品、投放和授权缺口如实列明。

## 创作与按需路由

1. 复用简报中的产品、受众、传播目的、投放场景、规格和露出要求。区分事实、条件与未知，照片不证明功效、折扣、价格或活动。展示软件、网页、App 或数据面板时按[产出通道预检](references/ad-direction.md#产出通道预检生成画面与真实界面代码渲染)说明生成画面与真实界面或代码渲染的边界。
2. 按[整体风格](../zero-to-story/references/style-selection.md)结合品牌目的、产品事实与用户想法推荐方向，已有风格直接深化；授权直接完成时选择并说明依据。用[广告导演](references/ad-direction.md)发展脚本与分镜；参考研究读[来源方法](../zero-to-story/references/reference-research.md)，地域对白读[语言适配](../short-drama-screenwriter/references/overseas-dialogue.md)。产品推动剧情读[产品因果](references/product-causality.md)，需要反转时读[通用反转](../short-drama-screenwriter/references/reversal-design.md)或[反转广告创意](references/twist-ad-ideation.md)，喜剧读[喜剧写作](../short-drama-screenwriter/references/sitcom-writing.md)。
3. 唇妆读[美妆](references/beauty-product-direction.md)，服装读[时装](references/fashion-direction.md)，身份/IP/产品/版式委托[静态资产](../visual-design-creator/SKILL.md)。人物含跨镜配角按[固定文字](../zero-to-story/references/creative-assets.md#人物与场景文本锚点)记录在 ad_plan；已决定制作完整角色图时使用[统一模板](../zero-to-story/assets/character_card_prompt.template.md)，保留单角色 16:9 三视图与 1–2 张半身变化。其他导演方法返回当前广告事实。
4. 以采用稿为主源，保存时用[ad_plan 模板](assets/ad_plan.template.md)记录事件、文字、声音和实际素材版本。已有画布按[当前版本协调](../canvas-workspace/references/creative-handoff.md#当前版本协调)合并用户编辑，只更新受影响的 Panel。
5. 制作或保存项目查[生产交接](references/production-handoff.md)，交付查[后期验收](references/finishing-and-review.md)。仅局部改片时复查改动和接缝，完整视听新版，不自动重开盲审。

产品或材料展示查[产品展示导演](references/product-showcase-direction.md)，动态字体查[构图与字体](../mg-voiceover-animation-generator/references/composition-and-typography.md)，方法依据见[来源说明](references/source-notes.md)。
