# MV 生产检查与结构预览

衔接[生产交接](production-handoff.md)和[后期验收](finishing-and-review.md)。检查只读，后期使用已有媒体。用绝对路径，输出到项目中的新文件。

## 当前 Panel 的提交前检查

新 MV 在 `graph.workspace.mv_production` 登记需要检查的 Panel。字段与示例见 [v1 预检结构](../../../../src/lfo/canvas/mv_preflight.py)。普通视频和未登记的旧镜头沿用原流程。

- 用 `script_excerpt` 绑定当前镜头的脚本原文。`song` 指向生成歌曲的当前采用版本，或用 `imported_selection` 记录导入歌曲的来源、选定版本与听审依据。`song_window_ms` 使用原歌毫秒位置。
- 可见演唱或说唱标 `visible_singing: true`。按[参考用途](production-handoff.md#参考用途到真实输入)接入实际音频。用裁片时在 `song_reference` 登记主音轨 `song_sha256`、裁片 `sha256` 及裁取时的 `song_window_ms`。直接使用完整采用音轨且窗口覆盖全曲时可省略该对象。非演唱镜头可单独登记歌曲节拍参考，其他声音参考不触发演唱检查。
- `input_bindings` 只列实际图片输入，无图填 `[]`。`text_events` 区分 H3 生成原文和后期文字，前者用 `visual_check` 记录实际可读性。只为真实连续动作登记 `continuity`，硬切无需承接尾帧。
- 首次试片可标 `representative: true`。同类扩展标 `requires_representative: true`，把已采用样片的实际检查范围写入 `representative_evidence.scope`。`sample_window_ms` 可取样片内已检查的部分。新歌词、构图或动作能否沿用证据由主责判断。

`readiness` 定位当前缺口，`confirm` 再核对文件与时长并冻结 `production_context`。确认前核对裁片实际取自哪一版、哪一段，确认后对照冻结输入。预检核对声明、摘要和时长，无法从等长裁片推断原歌起点，也不判断谁在演唱。实际字形、运动、遮挡和同步按后期验收核实。

```powershell
./.venv/Scripts/python.exe .agents/skills/music-video-creator/scripts/music_tools.py preflight --canvas-id CANVAS_ID --node-id PANEL_ID --output NEW_CHECK_JSON
```

## 先做整曲结构预览

完整 MV 锁定歌曲和时间轴后，在批量生成前用已有视频、静态构图和待生成占位覆盖采用窗口，检查段落发展、镜头停留、高潮与留白。

按[预览清单](../../../../src/lfo/media/mv_preview.py)使用 `lfo.mv.preview.v1`，填写 `music_timeline`、`width/height/fps`、连续排列的 `segments` 和可选 `text_events`。每段填写 `timeline_start_ms`、`duration_ms`，`media` 从以下示例选一种。

```json
{"type":"video","path":"ABSOLUTE_VIDEO","sha256":"FILE_SHA256","source_in_ms":0,"source_out_ms":4000}
{"type":"image","path":"ABSOLUTE_IMAGE","sha256":"FILE_SHA256"}
{"type":"placeholder","label":"副歌：街头全景，尚未生成"}
```

占位标注需要 FFmpeg 的 ASS 滤镜和中文字体。沿用主歌曲，不拉伸或循环。粗剪标明预览，占位不计入已生成或采用数量。字形与运动看实际素材。

```powershell
./.venv/Scripts/python.exe .agents/skills/music-video-creator/scripts/music_tools.py preview --edit PREVIEW_JSON --output NEW_PREVIEW_MP4 --receipt NEW_RECEIPT_JSON
```

## 可恢复的分段后期

按[正式后期字段](postproduction-manifest.md)编写 `lfo.mv.edit.v1`。对白避让、Logo、静态图片段和歌曲后片尾交给正式 `render`。变帧率源片先核实时间戳或制作可追溯的恒定帧率派生版，名义帧率换算可能偏离实际切点。

```powershell
./.venv/Scripts/python.exe .agents/skills/music-video-creator/scripts/music_tools.py render --edit EDIT_JSON --output NEW_VIDEO --canvas-id CANVAS_ID --receipt NEW_RECEIPT_JSON
```

`--canvas-id` 核对生成视频、图片段和 Logo 的采用版本。导入或拍摄素材保留来源、选定版本和用途依据。调用方核对主歌曲、音效、导入素材及最终版本的视听采用，修改后重查受影响的接缝。中断后可复用分段缓存，按需用 `--cache-dir` 指定独立目录，与源媒体、清单、回执和输出分开。缓存与回执按[素材就绪形态](../../../../guides/ai-system-prompt.md#素材就绪形态按真实状态不按节点存在)解释。

## 有证据的进度与交付

在 `graph.workspace.production_summary` 登记当前项目媒体目录内的 `edit_manifest_path` 和 `edit_manifest_sha256`，清单上限 4 MiB。通过画布制作进度或 `canvas_production_summary` 查看全画布统计，区分运行、采用来源和成片段数，见[来源边界](postproduction-manifest.md#来源采用与输出)。接续提示只取最近更新的计划，其他计划查接续面板。

耗时区分墙钟跨度与累计任务时间。证据不全时保留 `partial` 或 `unknown`。审片领取至登记的跨度只描述观察区间，避免据此推算模型耗时或完成时间。

```powershell
./.venv/Scripts/python.exe .agents/skills/music-video-creator/scripts/music_tools.py production --canvas-id CANVAS_ID --output NEW_STATS_JSON
```

正式交付时核对最终文件和摘要对应的全片视听反馈、画布交付节点及可访问的计划、歌词方案、编辑清单与回执。接续范围已结束或有明确等待项。只清理已核实无引用的临时文件，保留采用源片、真实尾帧与用户资产。
