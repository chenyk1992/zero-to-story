# 项目 Skill 目录与职责速览

> **文档定位（面向用户与维护者）**：本文供创作者与开发者快速了解仓库内全部 `.agents/skills/` 的功能分工与调用边界。支持 Agent Skills 的宿主在启动时已自动索引各 `SKILL.md` 的 `frontmatter`（`name` 与 `description`），**AI 在日常执行中直接按请求命中并按需读取对应 Skill，无需预读本文**。跨任务生产契约统一以[项目共享生产规则](ai-system-prompt.md)为准。

## 一、完整作品创作入口（持有全片主计划）

你可以直接描述想做的内容，不必预先指定风格或底层工具；主入口会结合内容推荐整体方向并统筹全流程，或在你只要求某一阶段时按范围交付。

| Skill | 适用作品 | 核心交付与边界 |
| --- | --- | --- |
| [zero-to-story](../.agents/skills/zero-to-story/SKILL.md) | 影视剧、叙事短片、小说/剧本影像化（支持短片轻量档与长篇蓝图档） | 剧本改编、整体风格与摄影布光设计、必要角色/场景资产、分镜及 Canvas 生产成片 |
| [short-drama-production](../.agents/skills/short-drama-production/SKILL.md) | 微短剧紧凑四阶段全流程 | 大纲与剧本、角色状态递进卡、空间 2×2 四视图与道具参考、防跳切分镜及单集成片 |
| [music-video-creator](../.agents/skills/music-video-creator/SKILL.md) | 歌词、歌曲、纯器乐、多人轮唱及独立 MV | 词曲创作与听审、音乐时间轴、卡点表演/空间歌词/复古拼贴 MV 方案与成片 |
| [advertising-creator](../.agents/skills/advertising-creator/SKILL.md) | 品牌广告、企业/活动宣传片、电商与数字产品片 | 概念文案、静态物料或视频成片；含数字产品生成通道 vs 真实界面/代码渲染通道预检与混合接力 |
| [news-explainer-video](../.agents/skills/news-explainer-video/SKILL.md) | 链接、文档或原视频驱动的资讯解说视频 | 正文与图表核验、原始媒体优先剪辑、18 套风格图解及配音成片 |
| [retro-collage-motion-film](../.agents/skills/retro-collage-motion-film/SKILL.md) | 复古实物拼贴代码动效短片 | 四步确认后以真实字体排版与 `@napi-rs/canvas` 渲染 MP4 及可编辑源码；可独立成片或承接广告段落 |
| [vibe-knowledge-film](../.agents/skills/vibe-knowledge-film/SKILL.md) | 一句话知识主题的代码可视化科普短片 | 确定性实验模拟、动态图表、`motion-kit` 连续转场渲染 MP4 与可编辑源码 |

## 二、编剧与文案

| Skill | 主要用途 | 交付边界 |
| --- | --- | --- |
| [short-drama-screenwriter](../.agents/skills/short-drama-screenwriter/SKILL.md) | 国内/出海连载微短剧与独立情景喜剧编剧 | 选题、人物、分集大纲、可拍剧本、台词诊断与创作交接；不直接执行媒体生成 |
| [narration-writer](../.agents/skills/narration-writer/SKILL.md) | 历史、科普、人物或知识解说旁白 | 事实依据、可讲稿与声画交接；纯写稿不启动制片 |
| [historical-story-film](../.agents/skills/historical-story-film/SKILL.md) | 真实历史故事选题、史料核验与素材包研发 | 全球查重、一手来源台账、史实边界与时代考据，生成新会话提示词交接 `zero-to-story` 拍片，支持事后史实复核 |
| [shuorenhua](../.agents/skills/shuorenhua/SKILL.md) | 中英文文本去 AI 味与自然化审校 | 清理模板腔，保留事实、术语、语域与责任主体 |

## 三、专项视觉、镜头、语音与平台操作

以下专能既可独立完成单项交付，也可接受三大主入口委托返回限定成果（不接管全片主计划）：

| Skill | 主要用途 | 交付边界 |
| --- | --- | --- |
| [visual-design-creator](../.agents/skills/visual-design-creator/SKILL.md) | 角色/IP 设定、产品/服装资产、海报与网格静态设计 | 交付静态设计方案或实际图片资产及用途说明 |
| [title-sequence-creator](../.agents/skills/title-sequence-creator/SKILL.md) | 影视片头、片名揭示与开场卡司序列 | 限定片头母题、文字事件、镜头声音方案及 H3/Canvas 交接 |
| [mg-voiceover-animation-generator](../.agents/skills/mg-voiceover-animation-generator/SKILL.md) | 产品、功能或抽象主题的 H3 MG 口播动画 | 口播视觉系统、动效时间线及单 Panel H3/Canvas 交接（支持无口播网格动效分支） |
| [virtual-presenter](../.agents/skills/virtual-presenter/SKILL.md) | 数字人或虚拟实拍连续口播 | L0/L1/L2 表演规划、同镜真实尾帧续接与 Canvas 交接 |
| [transcript-broll-planner](../.agents/skills/transcript-broll-planner/SKILL.md) | 逐字稿/讲稿驱动的 B-roll 副镜头规划 | 语义拆分、证据/生成分类与获授权后的 Panel 交接 |
| [creator-pov](../.agents/skills/creator-pov/SKILL.md) | vlog、日常口播、街访、测评与真人 UGC 实拍设计 | 确定手持/支架/跟拍关系、人物真实感与手机实拍感提示词 |
| [video-deconstruct-analyzer](../.agents/skills/video-deconstruct-analyzer/SKILL.md) | 参考视频拉片拆解、受控复刻与元素替换边界分析 | 关键帧与视听证据链、变更计划及指定路线提示词交接 |
| [mimo-video-understanding](../.agents/skills/mimo-video-understanding/SKILL.md) | 使用 MiMo 2.6 Pro/Flash 观察本地或 URL 音视频 | 提取声音段落、动作与时序观察证据；模型描述不等同人工验收结论 |
| [h3-prompt-writing](../.agents/skills/h3-prompt-writing/SKILL.md) | 单 Panel MiniMax H3 英文视频提示词定稿 | 按 T2VA/I2VA/FL2VA/R2V 严格输出完整提示词，附静帧防崩与定稿 lint 工具 |
| [qwen3-tts](../.agents/skills/qwen3-tts/SKILL.md) | 本地 Qwen3-TTS 预置多语配音、声音设计与音色克隆准备 | 台词、转写与授权准备，经 Canvas 音频节点生成与听审 |
| [voice-clone](../.agents/skills/voice-clone/SKILL.md) | MiniMax 授权参考音频转 `voice_id` | 仅在用户明确需要 MiniMax 音色克隆时调用 |
| [canvas-workspace](../.agents/skills/canvas-workspace/SKILL.md) | 项目节点画布编辑、运行确认、结果回填与生产接续 | 唯一生产入口操作层；保存草稿不自动触发生成 |
| [omni-prompt-writing](../.agents/skills/omni-prompt-writing/SKILL.md) | Google Flow 视频选型、提示词写改 | Gemini Omni 1.2 Flash 六种输入与操作，只写稿不执行 |
| [google-flow-relay](../.agents/skills/google-flow-relay/SKILL.md) | Google Flow 订阅积分生成薄规则层 | 通过 gflow-cli（北极星本地插件 MCP `gflow_*` 或终端 CLI）生成、下载、收片审片，后期统一走 `lfo.media.story_edit` |
| [control-in-app-browser](../.agents/skills/control-in-app-browser/SKILL.md) | 控制工作区内置 Chromium 浏览器标签页 | 页面快照、UID 交互、登录接管与不可逆副作用确认；只约束浏览器工具面 |
| [douyin-publisher](../.agents/skills/douyin-publisher/SKILL.md) | 抖音、微信视频号单发或双平台发布 | 文案、上传、封面、视频号声明原创、AI 标注、立即或定时发表、分平台恢复与核验 |

## 四、画布内部 Worker 执行器（服务自动调用，仅维护与排障查阅）

以下 `*-executor` 均由 Canvas 服务内部 worker 在请求确认冻结后单次自动执行，用户与对话 Agent 无需手动运行：

| 提供方标识 | 执行器 Skill | 负责能力 |
| --- | --- | --- |
| `comfy` | [comfy-video-executor](../.agents/skills/comfy-video-executor/SKILL.md) | 本地 Comfy MiniMax H3 视频（T2VA / I2VA / FL2VA / R2V） |
| `comfy-upscale` | [comfy-upscale-executor](../.agents/skills/comfy-upscale-executor/SKILL.md) | 本地 RelayVSR INT8 视频超分（×2/×4 原生倍率，整段单次采样） |
| `comfy-h3-face-refine` | [comfy-h3-face-refine-executor](../.agents/skills/comfy-h3-face-refine-executor/SKILL.md) | 本地 H3 FaceRefine 单人/双人小脸局部精修与同镜回贴 |
| `comfy-qwen-image` | [comfy-image-executor](../.agents/skills/comfy-image-executor/SKILL.md) | 本地 Qwen Image 2.1 文生图、1～10 张参考图生成与编辑 |
| `comfy-h3-image` | [comfy-h3-image-executor](../.agents/skills/comfy-h3-image-executor/SKILL.md) | 本地 MiniMax H3 Image 文生图、1～16 张参考图生成与编辑 |
| `comfy-qwen-tts` | [comfy-tts-executor](../.agents/skills/comfy-tts-executor/SKILL.md) | 本地 Qwen3-TTS 语音合成（预置、声音设计、Base 克隆） |
| `comfy-minimax-music` | [comfy-music-executor](../.agents/skills/comfy-music-executor/SKILL.md) | 本地 MiniMax Music 3 歌曲与纯器乐生成 |
| `comfy-yue2-music` | [comfy-yue2-executor](../.agents/skills/comfy-yue2-executor/SKILL.md) | 本地 SheetSage2 + YuE2 参考旋律翻唱 |
| `comfy-singing` | [comfy-singing-executor](../.agents/skills/comfy-singing-executor/SKILL.md) | 本地 MelBandRoFormer 人声与伴奏分离 |
| `aistudio-image` | [aistudio-image-executor](../.agents/skills/aistudio-image-executor/SKILL.md) | 本机 AIStudio2API Nano Banana 生图与多图编辑（最多 14 张参考） |
| `aistudio-video` | [aistudio-video-executor](../.agents/skills/aistudio-video-executor/SKILL.md) | 本机 AIStudio2API Gemini Omni 文生、首帧与多参考视频（3～15 秒） |
