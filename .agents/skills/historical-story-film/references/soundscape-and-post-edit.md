# 声景设计与确定性后期

本参考用于**阶段 2（配音测时与纯器乐生成）与阶段 4（`lfo.media.story_edit` 合成及双检）**。

## 1. 先配音、再锁分镜时轴工作流

1. **生成中文配音母版**：
   - 读取[双轨朗读稿](archive-and-suspense-script.md) `voiceover_zh.txt`，使用稳定的成熟旁白音色（如 `mmx` `speech-2.8-hd` 或画布 `comfy-qwen-tts` 预置/设计音色）一次生成整片配音母版（推荐 `32–48 kHz` `.flac`）。
2. **测时生成 `audio/voiceover_zh_timing.json`**：
   - 计算母版文件精确 SHA-256 与各段 `D001..D00N` 的 `source_in_ms`、`source_out_ms`。
   - 对每段加上前呼吸空隙（约 `250–400 ms`）与尾留白（高潮镜头可预留 `1500–2000 ms` 无音乐呼吸区），**据此反向确定每个 Panel 的整数秒窗口与总片长**，并在视频生成前锁入分镜规格，做到「画面严丝合缝贴合真实语速」。

## 2. 三幕零人声纯器乐 + 高潮 2 秒留白

1. **Music 3 绝对去人声标签写法**：
   - 使用 `comfy-minimax-music` 生成第 1/2/3 幕配乐时，提示词显式要求 `pure instrumental, zero vocals, no singing, no choir, no humming`，歌词区只填入结构占位标签：
     ```text
     [Intro]

     [Verse]

     [Build]

     [Outro]
     ```
   - **必须直接实听**生成的 FLAC 文件片段确认全程无人声哼唱后才可标记 `ACCEPT`。
2. **情绪高潮 2 秒 BGM 抽空留白**：
   - 在全片核心反转或真容揭示点前设置一段约 `2000 ms` 的 BGM 空窗（即第一段 BGM 在高潮前一镜平滑淡出归零，第二幕新 BGM 留出 2 秒纯风声/水声/环境声空白后再缓入），制造极强戏眼张力。
3. **原生视频音频三级分层**：
   - `mute`：底层 R2V 生成带杂音或多余模糊人声的片段直接静音；
   - `-16 dB` ~ `-18 dB`：普通雨雾海浪、纸页翻动、木楼环境底噪保留铺底；
   - `-6 dB`：核心叙事动作声（如两长一短铜汽笛、高潮晨风帆响）适当抬高作为音画亮点。

## 3. 清单构建、渲染与强制双检闭环

1. **构建并校验 `story_edit.json`**：
   - 准备项目 `story_edit_spec.json` 并运行：
     ```powershell
     ./.venv/Scripts/python.exe .agents/skills/historical-story-film/scripts/build_historical_story_edit.py --spec <spec.json> --output <story_edit.json>
     ./.venv/Scripts/python.exe -m lfo.media.story_edit validate --edit <story_edit.json>
     ```
   - 构建脚本会强校验：全片视频与 BGM 均来自已 `ACCEPT` 的 Canvas Run（`output_sha256` 一致）、配音 SHA-256 一致、每行字幕加权全角宽度 `<= 10.5`、单条时长 `>= 600 ms` 且无重叠；默认启用 `-6 dB` 人声避让与 `-16.0 LUFS` 响度统一。
2. **输出四件套**：
   ```powershell
   ./.venv/Scripts/python.exe -m lfo.media.story_edit render `
     --edit <story_edit.json> `
     --output <final_zh.mp4> `
     --clean-output <final_clean.mp4> `
     --srt-output <final_zh.srt> `
     --receipt <render_receipt.json> `
     --canvas-id <canvas_id>
   ```
   （重复微调字幕或混音重渲时可传入上轮 `--cache-dir` 复用 100% 视觉片段编码缓存，新输出文件名换用 `_v2` 等后缀遵循不覆盖原则。）
3. **成片强制双检（缺一不宣布完成）**：
   - **技术校验**：`ffprobe` 核对宽高比/帧率/精确总帧数，`ffmpeg -v error -i <final_zh.mp4> -f null -` 确保零解码报错，按前/中/后段落跑 `volumedetect` 核实全片与高后置偏移轨道均有声不静音、峰值不削波；
   - **视觉 6 帧实看**：跨三幕抽取至少 6 张关键字幕出现时刻 PNG 至会话 `scratch/` 并用 `read_file` 亲眼查看，确认无左右边缘裁切、字体清晰、转场自然；
   - **音频 3 段实听**：抽取跨越第一幕过渡处、第二幕高潮留白处（必须听见 2 秒纯风声停顿后再响起二幕配乐）、第三幕结尾处的 3 段 MP3 至会话 `scratch/` 并用 `read_file` 直接听审。

## 4. 可选抖音分发交接要点

若用户要求发布至抖音：

1. 将已验收的 `final_zh.mp4` 交由 [douyin-publisher](../../douyin-publisher/SKILL.md) 主责；
2. 上传原片：直接用自动化选片把 `final_zh.mp4` 传入创作者中心，不预设文件大小上限、不压缩、不改画幅；仅在自动化选片真实报错时才请用户在同一个标签页手动选入原片，切勿新开上传标签页或替换 `final/` 原片；
3. 发布时默认在抖音简介带上 `#抖音精选app知识充电站 #抖音精选app征稿中`（发往微信视频号时去掉这两个抖音专属标签并勾选「声明原创」）；勾选/确认横竖双封面、「内容由AI生成」与「不允许他人保存视频」，经确认卡批准并点击发布后，严格完成「作品列表、作品合集、刷新后权限弹窗」三处核实及写入 `publish_record.md`。
4. 微信视频号助手发布：必勾「声明原创」，并在「视频标注」下拉选 `含AI生成内容`（真实历史改编不选「内容为虚构剧情」）；该页用 `<wujie-app>` Shadow DOM 承载文件框，`Browser(upload)` 与 CDP `DOM.setFileInputFiles` 均不可用，由用户在同一标签页手动选入一次原片，其余字段由对话侧填写并逐项核对，禁止刷新已填页面。
