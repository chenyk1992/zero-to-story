# 静态资产生产交接

按[共同交接](../../canvas-workspace/references/creative-handoff.md)协调源/草稿/历史。独立任务保存asset_plan，受托引用主源/单元版本，不建视频计划。

创作侧按用途选模板：单角色用[唯一角色卡](../../zero-to-story/assets/character_card_prompt.template.md)，产品/服装/布局用本Skill模板。准备data.prompt、尺寸/透明度与真实参考，并按所选图片后端核对参考上限与图号标记：本地 Qwen 见[图片指南](../../../../guides/qwen-image.md)（create 零图，reference/edit 1～10 图，edit 首图为目标，`<imageN>` 不与 H3 混用），本地 H3 Image 见 [H3 图片指南](../../../../guides/h3-image.md)（1～16 图，使用 `<Picture N>`），`aistudio-image`、`codex-cli-image` 或宿主图片能力按各自 capability 执行。

Canvas最新版本保存image节点和参数，reference_image实际绑定，document/related不参与生成。保存不是授权；queued由worker，pending_agent由真实工具会话按冻结输入一次执行。无授权交方案，缺能力报告具体缺口，不静默替代。

宿主图片生成按[执行结果交接](../../canvas-workspace/references/agent-result-handoff.md)逐项持久回填；当前请求要求逐张时，上一张的结果已保存、回填并检查后才开始下一张。单项拒绝不传播为其他图片失败，回填中断不重新生图。

返回实际文件/key/版本、来源、用途证据/未知。视频用途需要动态信息时，另交当前镜头所需的可见状态、动态响应证据、裁切/保留边界与未知项；将它们交回既有作品主计划，不复制镜头表或建立第二套生产状态。广告镜头安排仍由广告主Skill负责。资产通过不证明视频动作/口型/功效。局部修订更新当前消费者，不覆盖采用文件/冻结历史。独立请求到所需资产结束。
