# zero-to-story

作者：**chenyakun** · [微信联系](#contact)

项目自有代码采用 [MIT](https://github.com/chenyk1992/zero-to-story/blob/main/LICENSE)，第三方内容见[许可说明](https://github.com/chenyk1992/zero-to-story/blob/main/THIRD_PARTY_NOTICES.md)。开发检查见[贡献指南](https://github.com/chenyk1992/zero-to-story/blob/main/CONTRIBUTING.md)，公开源码准备见[发布检查](open-source-release.md)。无本机素材依赖的画布示例见 [minimal-canvas.json](https://github.com/chenyk1992/zero-to-story/blob/main/examples/minimal-canvas.json)。

本站是项目的新手指引。Agent 使用的生产规则与操作契约位于仓库的 `guides/`，随代码分发；本地迭代计划、维护记录和复盘放在 `docs/`，不提交到 Git。

这是一个从小说、剧本走向影像作品的故事创作与导演工作台。你提供灵感、已有章节或剧本，AI 负责分析人物、冲突与叙事结构，提出改编范围、片长与拍摄设计建议，再通过节点画布组织角色参考、故事板、提示词和实际视频，推进到剪辑成片。故事决定表达方式和所需时长；单次生成能力的限制由生产分段解决。

项目有三个独立完整作品入口：影视剧/叙事短片用[zero-to-story](https://github.com/chenyk1992/zero-to-story/blob/main/.agents/skills/zero-to-story/SKILL.md)，歌词/歌曲/器乐及独立MV用[music-video-creator](https://github.com/chenyk1992/zero-to-story/blob/main/.agents/skills/music-video-creator/SKILL.md)，广告/品牌传播/电商宣传用[advertising-creator](https://github.com/chenyk1992/zero-to-story/blob/main/.agents/skills/advertising-creator/SKILL.md)。它们各自持有主计划，共用H3与节点画布执行链，不互相接管整片。

所有生产任务先遵守[项目共享生产规则](https://github.com/chenyk1992/zero-to-story/blob/main/guides/ai-system-prompt.md)；[Skill 路由](https://github.com/chenyk1992/zero-to-story/blob/main/guides/ai-skill-routing.md)只说明职责边界。

各主入口会依据你给的内容推荐整体风格方向（题材、媒介美术与气质），你可以直接描述内容而不用先挑 Skill；已有风格则直接沿用，不重开风格探索。

从项目根启动：

```powershell
./scripts/start_canvas.ps1
```

首次使用先安装项目依赖并构建页面，步骤、对话操作和已知接入边界见[画布使用指南](https://github.com/chenyk1992/zero-to-story/blob/main/guides/canvas-guide.md)。新增 Skill、能力描述和 MCP 配置都限定在当前项目。

本地 Comfy 视频走一条固定链路：页面确认后，画布服务冻结输入并创建 `queued` 运行；服务内部脚本 worker 启动 `comfy-video-executor` Python adapter；adapter 通过官方本地 Comfy MCP 上传、预检、提交一次、查询原任务并取回产物；实际视频经过媒体校验后回填画布。Comfy 不是 `pending_agent` 任务，页面确认也不会要求对话 Agent 再 claim 或再次提交。

画布使用 `VideoSubmissionGuard` 保证本机视频串行；机器级互斥覆盖一次提交和整个等待周期。若执行进程丢失，持久回执会继续阻塞未知任务，直到依据原任务证据核实结束。技术提交成功不等于内容接受；故事生产或明确要求内容验收的媒体任务，必须依据实际视频的实际末态和实际音频证据判断。

## 快速开始

Windows 新电脑先运行只读环境预检，按提示自行准备，或直接参考（或交给 AI 助手执行）[新环境安装与模型准备指南](https://github.com/chenyk1992/zero-to-story/blob/main/guides/install-guide.md)，逐步完成软件、依赖、MCP、ComfyUI 自定义节点与模型的安装和下载。项目不会在预检或启动时自动下载安装。干净仓库边界与功能对照见 [Windows 使用指南](https://github.com/chenyk1992/zero-to-story/blob/main/guides/windows-setup.md)，不迁移旧电脑的画布、小说、媒体或其他私有数据。

```powershell
./scripts/check_environment.ps1
```

以下安装步骤仅在用户主动选择安装后执行：

```powershell
./scripts/bootstrap_dev.ps1
cd web/canvas
npm ci
npm run build
cd ../..
./scripts/start_canvas.ps1
```

本地 ComfyUI 设置和检查见[本机环境](https://github.com/chenyk1992/zero-to-story/blob/main/guides/local-windows.md)，当前 H3 模板与绑定规则见[工作流约定](https://github.com/chenyk1992/zero-to-story/blob/main/guides/workflow-conventions.md)。

源码位于 `src/lfo/`，页面位于 `web/canvas/`，测试位于 `tests/`，用户视频与素材位于 `workspace/`。工作区中已有的项目产物与 `workspace/assets/sha256/` 历史资产不会因代码清理而删除、改名或搬迁。

## 新手第一步：在 Codex 中打开项目

从 Git 下载或克隆完整仓库，在 Codex 中将仓库根目录添加为本地项目，并在该项目下开始任务。首次制作建议直接使用这个本地项目目录，让画布、素材和当前任务使用同一工作区。

基本准备包括 Python 3.12、Node.js LTS（满足 20.19+ 或 22.12+）及 npm。本地 Comfy 媒体还需要隔离安装的官方 Comfy MCP、供 MCP 内部使用的官方 comfy-cli、ComfyUI、对应节点和模型；视频与后期还需 FFmpeg、FFprobe。宿主图片生成需要实际可用的图片工具。可以先让 Agent 检查：

```text
请检查当前项目在这台 Windows 电脑上的运行条件。
只做只读预检，列出缺少的依赖、影响的功能和建议准备步骤，先不要下载安装。
```

按前面的快速开始步骤准备依赖并打开画布，默认地址为 `http://127.0.0.1:8765`。修改页面后重新构建，修改服务代码后重启服务。

让 Agent 核实项目 Skills 已被发现、`story_canvas` MCP 已连接。连接示例见[画布指南的宿主接入](https://github.com/chenyk1992/zero-to-story/blob/main/guides/canvas-guide.md#启动与宿主接入)，应从项目根使用项目解释器；本机 `.codex/config.toml` 不随 Git 分发。没有 MCP 时仍可通过项目 Python CLI 操作同一个画布。宿主要求信任项目配置或 hooks 时，由用户在宿主界面审阅，配置文件存在不代表已加载。

普通浏览器中的画布用于编辑、确认和查看结果，不会自行承担编剧或导演工作。完成创作到成片需要保持具有相应工具的 Agent 会话可用。

## Skill 是什么，怎么用

Skill 是 Agent 按需读取的专业工作说明，可以包含模板、参考资料和脚本。项目 Skills 位于 [.agents/skills](https://github.com/chenyk1992/zero-to-story/tree/main/.agents/skills)，随仓库提供，无需复制到全局目录。它们不会因为出现在目录里就自动执行，也不会凭空提供图片工具或模型账户。

你可以直接用自然语言描述任务，让 Agent 选择匹配的 Skill；也可以明确写出 Skill 名称。支持的 Codex 界面允许用 `$skill-name` 显式引用，选择器入口以当前界面为准。如果列表中没有项目 Skill，让 Agent 检查工作目录和文件是否存在，必要时重新加载项目。官方说明见 [Build skills](https://learn.chatgpt.com/docs/build-skills)。

| 你想做什么 | 项目 Skill | 示例 |
|---|---|---|
| 写短剧、人物和分集 | `short-drama-screenwriter` | “写一集悬疑短剧，先交剧本。” |
| 写历史、科普或人物解说稿 | `narration-writer` | “把这份资料写成带事实依据的解说稿，只交文本。” |
| 广告、品牌传播或电商宣传 | `advertising-creator` | “根据这些产品资料设计12秒竖屏广告，无模特无音乐，先交方案不生成。” |
| 独立角色/IP、产品或静态版式资产 | `visual-design-creator` | “保留这个无衣动物IP，只做表情包，不做视频。” |
| 把小说或剧本变成镜头和视觉资产 | `zero-to-story` | “分析这部小说的开篇，提出改编范围、片长和导演方案，再做分镜。” |
| 设计慢动作、冻结与子弹时间 | 当前制作 Skill；故事使用 `zero-to-story` | “在已定分镜里安排冻结环绕，写清哪些物体不动、何时恢复，保持原时长。” |
| 设计影视片头、片名揭示与开场卡司 | `title-sequence-creator` | “给这集设计一个片头和片名揭示，先交文字与镜头方案，不生成媒体。” |
| 写歌词、创作歌曲或制作音乐 MV | `music-video-creator` | “以这首歌设计空间歌词 MV，先做整曲方案与结构预览。” |
| 写单段 H3 提示词 | `h3-prompt-writing` | “为已确定的第 1 段分镜写提示词，先不生成。” |
| 整理画布、导入素材和查看运行 | `canvas-workspace` | “把已定稿分镜保存为视频节点，先不确认运行。” |
| 制作数字人口播 | `virtual-presenter` | “按这段文案设计连续数字人口播。” |
| 制作 MG 产品讲解动画 | `mg-voiceover-animation-generator` | “根据产品内容和讲解重点，设计 MG 口播动画方案。” |
| 为讲稿安排 B-roll 副镜头 | `transcript-broll-planner` | “为这份逐字稿规划 B-roll，保留原有事实。” |
| 拆解参考视频 | `video-deconstruct-analyzer` | “分析这个视频的镜头、节奏和声音。” |
| 用 MiMo 理解音频与视频 | `mimo-video-understanding` | “用 MiMo Flash 分析这首歌的段落和结尾。”或“用 MiMo 分析视频中人物动作的时间顺序。” |
| 克隆已获授权的声音 | `voice-clone` | “我有权使用这段参考音频，请检查音色克隆条件。” |
| 生成中文语音或设计声音 | `qwen3-tts` | “用本地语音合成生成这段中文台词并试听。” |
| 改善文本表达 | `shuorenhua` | “清理这段口播稿的模板腔，保留事实。” |
| 制作复古实物拼贴代码动效短片 | `retro-collage-motion-film` | “用‘独立书店开业’主题做一支15秒复古拼贴动效短片，先对齐规格与配色。” |
| 制作黑金知识可视化与模拟实验短片 | `vibe-knowledge-film` | “把‘大数定律与硬币实验’做成代码生成的知识短片，先收齐规格并给创意方案。” |
| 把链接、文档或演示视频做成资讯解说片 | `news-explainer-video` | “把这篇技术文章和演示视频做成60秒资讯解说视频，提取事实并优先剪入原演示。” |
| 设计手机实拍感 vlog / 测评 / UGC 提示词 | `creator-pov` | “为这段居家做菜测评设计手机支架＋朋友手持特写的拍摄关系和视频提示词。” |
| 短剧四阶段制作（剧本、状态/四视图参考、分镜与成片） | `short-drama-production` | “按短剧四阶段流程规划这集悬疑短剧的大纲剧本、角色受伤状态参考和四视图场景卡。” |
| 世界历史故事短片全流程（含启发式选题共创、考据、配音锁时轴与绘本成片） | `historical-story-film` | “我还没定话题，先推荐几个世界各地对当下有启发的历史人物绝境破局选题，敲定后做成竖屏短片。” |
| 控制工作区内置浏览器读取或操作网页 | `control-in-app-browser` | “用内置浏览器查看当前打开页面的图集与交互元素，不执行未确认的提交。” |

例如可以发送 `$zero-to-story 请把下面这段小说做成分镜方案，先不生成媒体`，也可以写“请使用 zero-to-story Skill”。只要剧本就只交剧本，只要提示词就只写提示词。**保存画布草稿不等于生成媒体**；真正生产需要页面确认或对话中的明确授权。

`comfy-video-executor` 是服务内部执行 Skill：确认视频请求后，worker 自动调用它。用户不用手动运行，Agent 也不能另起一份脚本重复提交。MiMo、音色克隆等 API 需要对应密钥和账户；可选 mmx 需要另行接入 CLI、认证及外部 Skill。Seedance 当前尚未接入。

反转可用于影视、广告或叙事MV，不一定喜剧、也不是独立广告入口。慢动作/子弹时间同为可选拍法，不承诺精确逐帧控制。静态资产是专业能力而非第四个视频入口；独立MG/Presenter/B-roll仍可直接使用，受完整广告委托只返回所需范围。广告用歌曲仍由广告统筹，只要主题曲音频则到音乐结束；已有MV加赞助落版不重建广告。具体见[Skill路由](https://github.com/chenyk1992/zero-to-story/blob/main/guides/ai-skill-routing.md)。

## 影视：从灵感写小说或剧本

还没有原稿时，先在同一任务中把故事建立起来。说明你想表达的主题、题材、人物处境，以及已有的关键情节；没有决定的部分可以交给 AI 提出建议。这个阶段不必指定视频长度，也不必先学生成参数。

**写小说**可以直接交给 Agent。项目没有专门的长篇小说写作 Skill，普通小说创作无需强行套用微短剧的分集或付费点规则。例如：

```text
我想创作一部悬疑小说《归档者》。一名修复师在整理父亲留下的旧录音时，
发现一桩已结案的失踪案里出现了自己的声音，而案发时她尚未出生。
主题是记忆、亲情与真相的代价，人物选择要有可信的动机。

请先帮我建立故事核心、主要人物关系、真相与线索的因果链，以及章节大纲，
说明你最推荐的叙事视角和开篇方式。方案确定后，继续写第一章正文。
不要预设固定章节数，不要为了将来的视频时长压缩故事。
将采用的设定与正文保存在 .short-drama/归档者/ 下，方便后续改编。
本阶段只做文学创作，不生成媒体。
```

**写微短剧或分集剧本**时，使用 [short-drama-screenwriter](https://github.com/chenyk1992/zero-to-story/blob/main/.agents/skills/short-drama-screenwriter/SKILL.md)。它负责故事、角色、分集和可拍剧本。其他剧本形式可以直接提出具体格式，由 Agent 按形式创作，不把所有作品都改成微短剧。

```text
$short-drama-screenwriter
以《归档者》的故事设定创作一部悬疑微短剧。
请先分析主冲突、人物弧光和线索展开，推荐分集结构及各集的戏剧任务，
说明第一集应从哪里开始、在哪里结束。不要先套固定集数或每集时长。
方案采用后继续角色开发、分集目录和第一集完整剧本。
对白应能区分人物，关键线索通过可见动作、道具和声音呈现。
请保存创作产物；目前不启动视频生产。
```

编剧 Skill 支持“创作方案”“角色开发”“目录”“分集 N”“自检 N”“桥接 N”等阶段请求。可直接用中文提出；这些是 Skill 的工作阶段，不是必须记住的 Codex 系统命令。默认落盘位置是 `.short-drama/<剧名>/`。定稿后要求“桥接第一集”，会整理故事板概要、视觉角色信息与剪辑意图，供 `zero-to-story` 接手。

## 影视：把已有小说或剧本交给导演工作台

已有作品时，直接提供原文或明确的本地文件路径，并说明本次处理范围，例如“分析第一卷，推荐第一集改编范围”或“制作已经定稿的第三集”。画布项目的原稿与产物放在 `workspace/projects/<project_id>/`；私人小说和参考素材不提交到 Git。

调用 [zero-to-story](https://github.com/chenyk1992/zero-to-story/blob/main/.agents/skills/zero-to-story/SKILL.md)，让 AI 先完成视频创作：理解故事，再决定如何拍。下面的路径是示例，使用时换成实际文件：

```text
$zero-to-story
请读取 workspace/projects/归档者/ 下已采用的故事设定和第一章正文，
将它发展成具有完整戏剧推进的影像作品。按项目导演工作台流程完成视频创作。

先分析人物欲望与阻力、关键信息的揭示顺序、场景目的和情绪变化，
判断这一章适合独立成片，还是需要调整改编边界，并给出首选建议及理由。
我没有预设片长。请根据必要剧情、正常对白速度、表演与反应时间、
场面调度和剪辑节奏，推荐总片长区间，并给出用于制作的预计时长。
不要按原文字数直接换算，不要把故事塞进固定秒数或固定数量的生成片段。

在此基础上完成导演设计：叙事视点、人物表演、空间关系、机位与运镜、
光色、对白、环境声、音乐和场景转换。保留关键因果与已定稿的准确对白；
必要的改编取舍请说明。画幅和视觉风格也请根据故事提出建议。

整理故事板、角色与场景视觉锚点、必要资产计划及画布草稿。
本阶段不生成媒体。最后说明推荐的改编范围、片长依据和待确定的制作规格。
```

片长建议应能对应到场景：每场推进什么、对白和动作需要多久、观众在哪里理解和反应、在哪个情绪或事件完成点结束。用户有平台上限或预算时，AI 应说明取舍；用户没有规定时，就由故事分析给出首选方案。预计片长是制作依据，最终成片时长会随实际表演和剪辑调整。

导演方案落实为 `storyboard_brief.md`；完整生产还会形成 `creative_blueprint.json` 结构化索引。用户主要审阅故事表达和导演选择，Agent 负责模板、字段及静态预检。工作台依据见[故事板与导演工作台](https://github.com/chenyk1992/zero-to-story/blob/main/.agents/skills/zero-to-story/references/storyboard-production.md)。

## 从视频创作进入视频生产

先设计整场，再拆成后端可生成的 Panel。一个 Panel 是一次生成片段，既不代表一集，也不必等于一个摄影镜头。AI 应按动作完成点、对白自然停顿和反应划分，保护句尾及声音连续性；单次生成的时长上限不能成为整部作品的片长标准。

导演方案和必要制作规格确定后，Agent 将单 Panel 创作事实交给 `h3-prompt-writing`，再由 `canvas-workspace` 保存提示词、素材与参数。AI 应依据当前能力说明像素预算 `megapixels`、采样模式 `sampler_profile`、步数 `steps` 的有效选择与影响，给出建议，最迟在首次视频确认前补齐，并在后续沿用已采用规格。

可以在同一任务中授权执行：

```text
采用刚才推荐的改编范围、导演方案、预计片长和制作规格。
请用 zero-to-story 推进本集的完整视频生产，直至交付最终成片。
授权用已核实可用的宿主图片工具制作本集必要资产，
通过画布逐 Panel 使用本地 Comfy H3 生成视频。
在已采用的创作方案与规格内，由你完成具体提示词和素材绑定，
按已有授权确认精确输入，不必每段重复询问。
生成失败、状态未知或修复需要超出授权时说明问题，不自动重提。
逐段处理实际结果；依赖前段的镜头等待实际采用状态，保证表演、道具和声音承接。
完成剪辑、声音处理和合并，检查完整成片后交付。
不下载安装依赖，不调用未选择的付费后端。
```

授权可覆盖一次完整制作，也可以明确要求逐段审阅。已有授权继续有效；只有超出范围或真正缺少必要决定时才需要补充。只要求视频创作时，流程停在方案和草稿；要求生产及成片时，则继续到实际交付。

## 音乐：从想法或歌曲制作音乐 MV

使用 [music-video-creator](https://github.com/chenyk1992/zero-to-story/blob/main/.agents/skills/music-video-creator/SKILL.md)。可以只写歌词、只生成歌曲或器乐，也可以继续制作完整 MV。已有歌曲直接导入画布；原创歌曲先完成歌词、曲风、人声与编曲，再通过音频节点的本地 Music 3 生成并听审。Music 3 的最长时长是上限，MV 以实际采用音频及选定窗口为准，操作见 [Canvas Music 3](https://github.com/chenyk1992/zero-to-story/blob/main/guides/canvas-music.md)。

MV 有独立的创作计划和模板。它以音乐的段落、节奏、唱词和情绪组织镜头，同时复用项目的 H3 提示词与画布执行机制。入口包含 `music-video-subtitle-generator` 的空间歌词方法、`cool-music-video` 的复古拼贴与字层方法，以及人物与平面设计共演的拼贴表演路线；用户可以指定其中一种、融合使用，也可以选择叙事、纯意象或无字路线。

先在项目任务中说明歌曲来源、成片范围、画幅、视觉方向和图片后端。例如：

```text
$music-video-creator
我想做一首中文流行歌曲及其音乐 MV，主题是独处时的轻松与自在。
请先逐项询问我音乐方向、目标时长、画幅、视觉路线和图片提供方，
再完成歌词、Hook、人声与编曲设计，保存音乐创作稿和画布草稿。
MV 希望融合空间歌词与复古拼贴，让镜头、光影、表演和文字响应歌曲发展。
本阶段先做创作设计，不生成媒体。
```

已有歌曲时，把第一句换成“使用我提供的本地歌曲文件”，给出真实文件路径，并说明使用完整歌曲还是指定片段。只要歌词或音频时直接写明，流程会止于相应交付。

完整 MV 按以下步骤推进：

1. **采用歌曲**：生成或导入实际音频，听审后确定主音轨版本与使用范围。
2. **建立音乐时间轴**：标出实际段落、歌词位置、重要重拍、停顿与情绪变化；自动分析只是定位辅助。
3. **设计视觉与参考卡**：确定人物、环境、文字系统及逐项上屏原文。采用贴字或拼贴路线时制作相应用途的独立卡片，并落实具体歌词图片；一张片名图不能覆盖全片歌词。
4. **编排镜头并做整曲预览**：每个镜头关联歌曲时间段，已有视频、静态构图和明确标记的待生成占位共同组成粗剪，先判断全曲发展，再验证代表乐句并扩展视频。
5. **通过画布生产视频**：精确首帧已包含人物、环境与文字构图时优先 I2V；多类参考重组新画面时用普通 R2V；自由意象可用 T2V。真实连续动作才承接已接受视频的尾帧，普通换景不强加首帧锁定。
6. **围绕主音轨完成后期**：使用当前已采用素材剪辑画面、处理歌词和必要音效，完成一次全片视听检查，再交付最终 MP4。

方案和后端确定后，可以继续授权生产。下面明确选择本地 Qwen 图片与 H3；需要宿主 imagegen 时，请替换图片选择并先核实当前会话工具可用：

```text
采用刚才确认的音乐方向、歌词、MV方案和制作规格。
请使用 music-video-creator 继续完成歌曲与 MV，直至成片。
原创音乐通过画布内本地 Music 3 生成；图片使用已接入的本地 Qwen，
视频通过画布内本地 Comfy H3 生成。已有歌曲或有效采用素材直接复用。
歌曲生成后先提供试听，确认采用版本后按实际音频建立时间轴。
为选定的空间歌词准备准确文字图片，并核对它们进入实际视频输入。
先做整曲结构预览与代表乐句验证，再按已确认方案扩展镜头。
在此授权范围内完成各 Panel 的精确提示词与素材绑定，不必每段重复询问。
失败或状态未知时核实原请求，不自动重提；不安装依赖或增加其他付费后端。
完成围绕主歌曲的剪辑与后期，提供完整候选，检查最终音画和歌词对位后交付。
```

画布顶部的接续状态面板包含**制作进度**，区分运行请求、采用视频来源和成片片段。阶段时间来自实际事件；记录不足会显示部分或未知，历史未知请求显示待核实。正式后期支持分段缓存与损坏重建，重跑可复用有效片段。参考图绑定、技术渲染成功或占位预览，都不能代替实际字形、运动和音画同步验收。

所需环境仍按 [Windows 使用指南](https://github.com/chenyk1992/zero-to-story/blob/main/guides/windows-setup.md)准备。整曲预览与剪辑需要 FFmpeg/FFprobe，中文占位需要 ASS 滤镜与可用中文字体；所选图片、音乐和视频模型须实际可用。更详细的提交前检查、预览和缓存操作见 [MV 生产检查与结构预览](https://github.com/chenyk1992/zero-to-story/blob/main/.agents/skills/music-video-creator/references/production-checks.md)，文字与声音验收见 [MV 后期与成片验收](https://github.com/chenyk1992/zero-to-story/blob/main/.agents/skills/music-video-creator/references/finishing-and-review.md)。

## 广告：从产品资料到宣传物料或视频

用[advertising-creator](https://github.com/chenyk1992/zero-to-story/blob/main/.agents/skills/advertising-creator/SKILL.md)直接设计广告目标、事实/文案、表达与Panel；电商属于该入口。只要创意不建画布，只要静态广告止于图片，视频按实际能力拆Panel，不要求影视六Beat或完整MV流程。美妆、时装、剧情反转、IP/海报动效可按需组合，不固定模特/音乐/30秒。

```text
请使用 advertising-creator 根据这些已确认产品资料制作广告方案。
保持指定SKU、12秒、9:16、无人无音乐；不要补功效或价格。
先交可审阅的广告计划及素材/精确文字责任，不生成媒体。
```

广告使用唯一ad_plan.md主源，已有制作画布时存于配置媒体根的projects/<canvas_id>/ad_plan.md，Canvas文档为投影；明确新编辑先协调再同步受影响草稿。生成仍须画布确认；实际采用与最终成片按[广告后期验收](https://github.com/chenyk1992/zero-to-story/blob/main/.agents/skills/advertising-creator/references/finishing-and-review.md)。精确Logo跟踪、mask替换、任意分层缓动或不可切30秒单次生成需先核实能力，提示词不保证这些效果。

## 在 Codex 中用目标模式持续做到成片

在支持的 Codex 桌面端、CLI 或 IDE 中输入 `/goal`，然后填写目标；桌面端也可使用当前界面显示的 Goal 入口。目标写清**交付物、约束和完成标准**。如果还没决定做什么，先在普通对话中完成规划，再设生产目标。官方操作见 [Long-running work](https://learn.chatgpt.com/docs/long-running-work)。

可以把“从原稿到完成本集”设为一个目标，让 AI 先分析和建议，再在已确定的范围内持续生产。把下面的作品与路径换成自己的；有平台、预算或生成次数限制时一并说明：

```text
目标：将本任务提供的《归档者》第一集定稿剧本制作成完整影像作品，
交付具有完整剧情、有效对白和声音设计的最终 MP4。
使用 zero-to-story 的导演工作台分析并设计，不预设总片长和片段数量。
根据场景、正常对白与表演节奏推荐适合故事的片长，说明依据。
没有明确限制的导演选择由你分析后决定；涉及改写关键剧情或准确对白时先说明。

按 AGENTS.md 和项目共享生产规则工作，按需使用项目 Skills。
由你承担导演、提示词、素材准备、画布操作、视频生产、验收和后期交付。
允许将明确的独立创作或检查工作交给子代理，主会话负责衔接并处理实际结果。

授权范围：本片必要参考图使用当前已核实可用的宿主图片工具；
视频只用画布内本地 Comfy H3。已有制作规格直接沿用；缺少时根据当前能力
给出建议，在首次提交前补齐必要决定。确定后沿用画幅、像素预算、采样模式和步数，
由你在方案范围内完成各 Panel 的精确提示词和素材绑定，并确认一次运行。
不安装依赖，不增加未选择的付费服务，不自动重试失败或未知请求。
遇到缺失参数、工具、额度或超出授权的修改，说明具体缺口。

不要停在方案、画布草稿或单个片段完成。
实际结果返回后处理验收，并继续下一项已授权且输入齐全的工作。
后段需要真实尾帧时，先接受前段实际视频，再提取并绑定尾帧。
等待时遵守项目接续规则；无法维持接续时留下明确的待接手状态。

将已接受片段按故事顺序剪辑，统一尺寸、帧率和音频规格，
保护有效声音，处理必要接缝，输出到当前项目的 final 目录。
检查最终文件的画面、声音和接缝；工具无法验证某项时，保留未核实项。

完成标准：最终 MP4 实际存在且可播放，内容符合已确认方案，
完成必要后期和一次完整视听检查，并给出可点击的成片路径。
不能以提示词、生成成功状态或片段列表替代最终成片。
```

目标模式不会增加工具权限、代替生产授权或保证依赖永远在线。保持电脑、Codex 和 ComfyUI 可用；关闭应用或断网前先暂停。当前版本没有 `/goal` 时，可在普通任务中提交相同目标并继续同一会话，但不要把它描述成已启用原生目标模式。

工作中可在同一任务补充要求或问进度。暂停时明确发送“暂停本片后续生产并记录暂停状态”，同时暂停 Goal；恢复时要求核对原运行和授权后继续。暂停主会话不等于取消已经提交到 ComfyUI 的任务，不能为“恢复”重复提交。项目 hooks 与后台接续须按[接续指南](https://github.com/chenyk1992/zero-to-story/blob/main/guides/canvas-continuation.md)核实加载，不能仅因开启 Goal 就宣称可以关机后或无限期无人值守执行。

## 从片段到最终成片

正常路径是：**当前影视/MV/广告主计划 → 必要镜头事实与参考资产 → 单Panel提示词 → 画布确认 → 实际视频 → 片段验收 → 剪辑与声音处理 → 合并成片 → 最终视听检查**。

生成成功只表示技术上拿到了文件，Agent 仍应检查画面、声音和剧情要求。后期以实际采用片段为源，必要时使用 FFmpeg 统一规格、剪辑和合并。字幕、配音、音乐或片头片尾只有纳入本次要求且素材与授权可用时才添加。

已经有片段时，可以直接发送：

```text
请读取当前画布中本片已接受的视频，按已确认的故事顺序完成后期并合并成片。
不重新生成视频。检查尺寸、帧率、音轨和片段接缝，保留有效声音。
输出最终 MP4；顺序或采用版本不明确时，先指出缺口。
```

原始媒体和 Run 产物位于 `workspace/projects/<project_id>/outputs/<run_id>/`，最终交付放在 `workspace/projects/<project_id>/final/`。后期创建新版本，不覆盖源文件。只有最终文件完成所需检查，才把整片目标标为完成。

## 常见问题与仓库边界

| 情况 | 下一步 |
|---|---|
| 页面提示需要构建 | 经用户选择安装依赖后，在 `web/canvas` 运行 `npm ci` 和 `npm run build` |
| 图片任务显示“需 Agent 接手” | 在具有真实图片工具的会话中接手，画布本身不附带图片模型 |
| 视频失败或状态未知 | 核查原运行和 Comfy 历史，不换编号重提或删除占用回执 |
| Agent 只交方案或片段 | 检查生产授权、缺失依赖，以及目标是否明确包含最终 MP4 和最终验收 |
| 换电脑后画布为空 | 干净部署从空画布开始，旧电脑私有数据不会随 Git 搬迁 |

代码、项目 Skills、宿主配置、`guides/`、测试和公开示例随 Git 分发。`docs/` 只存本地迭代记录，不作为运行依赖；`workspace/`、`.short-drama/`、应用数据、凭据和本机依赖环境不迁移、不提交。

README 帮助用户上手；`guides/` 中的共享规则和详细契约供 Agent 按需读取。不要把这些必需规则与迭代记录一起排除，否则新克隆的仓库无法按约定执行。

## 作者与联系 {: #contact }

作者：**chenyakun**。欢迎交流项目使用、视频创作与合作。

使用微信扫描下方二维码添加好友，添加时请备注 `zero-to-story`。

<img src="assets/chenyakun-wechat.png" alt="chenyakun 的微信联系二维码" width="320" />

项目自有代码采用 [MIT 许可证](https://github.com/chenyk1992/zero-to-story/blob/main/LICENSE)，使用和再分发时请保留许可证中的版权声明。
