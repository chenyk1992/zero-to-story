---
name: historical-story-film
description: 将世界各地的真实历史故事拍成 AI 漫剧。负责选题查重、史料核验、人物选择与悬念设计、合理艺术重现和历史验收，调用 zero-to-story 完成影视创作与制作。
---

# 世界历史故事漫剧

遵守[项目共享生产规则](../../../guides/ai-system-prompt.md)与[项目数据边界](../../../AGENTS.md)。按用户要求交付到选题、故事、剧本、分镜、资产或成片即停。生成、重提、更换提供方和对外发布均须有相应的明确授权。

## 选题

未定题时按[全球选题与查重](references/topic-ideation-and-global-lenses.md)推荐候选，等用户选定。已有题目或明确要求续篇、重做时直接沿用。

## 史料核验与故事设计

限定材料的摘写直接依据所给文本成稿。说法冲突时分别归给来源，材料沉默处留白，用户要的未知项另列。扩写为历史作品时按[历史改编](references/historical-dramatization.md)核验并复用已有成果。

1. 先建来源台账，记关键事实、出处、已核实细节与缺口。
2. 在创作源中区分原文、转述与拟写。允许合理设计现场对白、表演和叙事顺序，守住已核实的事实、人物立场与因果关系。
3. 围绕人物的具体选择组织因果与悬念，结尾落到对当下的现实启发。

## 交给影视导演

需要剧本或后续制作时，读取并调用 [zero-to-story](../zero-to-story/SKILL.md)。将已核验的故事作为改编原稿，随附来源、拟写边界、人物选择、揭示时机、用户规格、交付阶段与已有授权。从场景剧本开始，已有可拍剧本直接继承。不要重新选题或转写成解说稿。

- 以电影化漫画为系列基调，按所处时代和地域设计服饰、建筑、器物与光线，继承用户指定的画风。
- 由导演按剧情分配画面、表演、对白、旁白与现场声。让观众从动作和反应中看懂关键选择，允许无旁白段落或全片无旁白。
- **系列主旁白**。以旁白为主时，除非用户另有指定，固定使用 [Qwen3-TTS](../qwen3-tts/SKILL.md)「真诚青年·本地克隆 v1」，让老观众跨期听到熟悉的声音。将音色与档案路径写入 `user_constraints`。预演、正片和补录均用 `comfy-qwen-tts` 的 `clone` 模式，按 `workspace/assets/voices/cn_sincere_young_male_v1/profile.json` 配对使用原速 `voice_ref_d014_v2.flac` 和 `ref_text`。参考缺失或校验不符时暂停相关配音并报告，不自行换声。角色对白另行选声。
- 复用下游故事板、适用的蓝图及资产和制作流程，历史依据写回同一创作源。完整制作默认先做有声故事板预演，检查信息揭示与表演节奏。
- 媒体生成只经[节点画布](../canvas-workspace/SKILL.md)。正式画布成片用 `python -m lfo.media.story_edit render` 时传入 `--canvas-id <canvas_id>`，核对当前采用的素材。

## 验收与发布

改编中新增史实、出现质疑或证据冲突时，先做[史实局部复核](references/historical-dramatization.md#史实局部复核)。在下游[视频验收](../zero-to-story/references/video-qc.md)的同一次完整视听中完成[历史专项验收](references/historical-dramatization.md#历史专项验收)。成片不另加艺术重现声明或角标。

仅在用户明确要求发布时，将抖音、微信视频号或双平台发布交给 [douyin-publisher](../douyin-publisher/SKILL.md)。两边分别核对 AI 生成内容标注，视频号按[项目发布规则](../../../AGENTS.md)核对「声明原创」。
