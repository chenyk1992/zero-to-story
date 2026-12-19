# 新环境安装与模型准备指南

本指南面向 Windows 11 / PowerShell 用户和获明确授权的 AI 助手。新电脑先按 [Windows 使用指南](windows-setup.md)预检，不迁移旧电脑的私有数据。制作与故障恢复分别见[共享规则](ai-system-prompt.md)、[画布使用指南](canvas-guide.md)与[本机环境](local-windows.md)。

## 一、给 AI 助手的执行入口与边界

可按实际需要修改以下委托示例。

```text
请阅读 guides/install-guide.md，帮我准备当前项目的运行环境。
我计划启用 L1、L2、L3 和 L4 中的 H3 视频与 Qwen 图片，未列出的先不装。
请先做只读预检，列出缺少的软件、依赖、自定义节点、模型文件、目标路径和预计磁盘占用。未核实项单列。
待我确认后再按步骤下载、安装并逐项验证。不要触发真实生成或修改 Git 跟踪文件。
```

- 先运行 `./scripts/check_environment.ps1`，再按选定能力核对节点与文件。报告缺口和空间需求，取得明确安装授权后再下载或安装。启动、创作和检查授权均不包含安装。
- 保留已有 `.venv` 与系统 `PATH`，变更前确认范围。不改外部 ComfyUI 核心代码，不安装全局 Skill。不要提交 `.lfo/comfy-mcp.json`、`.codex/config.toml`、`.env*`、模型权重或 `workspace/`。
- 不擅自改名或替换量化版本。安装验收期间不提交图片、视频或音频生成任务。

## 二、分层选装总览

| 层级 | 适用场景 | 准备内容 |
|---|---|---|
| L1 基础画布 | 启动画布、编辑和保存项目 | Git、Python、项目 `.venv`、用 Node.js 和 npm 构建前端 |
| L2 剪辑与宿主 MCP | 探测与处理媒体、让 AI 读写画布 | FFmpeg / FFprobe、可选 `audio` 扩展与 `story_canvas` |
| L3 本地 ComfyUI | 本地 Comfy 媒体能力 | ComfyUI、官方 `comfy-cli`、隔离安装的 `comfy-mcp` 与本机配置 |
| L4 节点与模型 | 按[能力总览](#能力总览)选装 | 依赖 L3，按能力准备 L2 媒体工具、节点和模型 |
| L5 外部服务与工具 | MiMo、在线音色克隆、宿主工具等 | 仅为选定服务配置凭据与工具 |

## 三、L1 基础环境与画布

### 1. 基础软件要求

| 软件 | 版本要求 | 验证命令 | 安装方式 |
|---|---|---|---|
| Git | 近期版本 | `git --version` | 官网安装包或 `winget install Git.Git` |
| Python | 3.12+，含 `venv` 与 `ensurepip` | `python --version` | 官网安装包或 `winget install Python.Python.3.12` |
| Node.js 与 npm | 建议 LTS，支持 20.x ≥ 20.19、22.x ≥ 22.12 或更高主版本 | `node -v` / `npm -v` | 官网安装包或 `winget install OpenJS.NodeJS.LTS` |

### 2. 获取代码并执行只读预检

已有仓库时直接从仓库根目录执行最后一条命令。首次克隆时将引号内的占位符换成真实仓库地址。

```powershell
git clone '<仓库地址>' zero-to-story
Set-Location zero-to-story
./scripts/check_environment.ps1
```

`[MISSING]` 表示启动所需的项目 Python、`lfo` 或前端构建缺失，影响退出码。`[NOTICE]` 提示按所选功能处理的缺口。`[MANUAL]` 提示另行核实宿主、服务、节点或模型。脚本只检查工具发现与密钥是否存在，未测试服务连通性、认证或额度。

### 3. 创建项目 Python 隔离环境

开发和配置校验用 [bootstrap_dev.ps1](../scripts/bootstrap_dev.ps1) 安装 `.[dev,canvas]`。新建环境时可用 `-Python` 指定解释器，以下两条命令任选其一。脚本会复用已有项目环境并安装依赖，不会替换旧解释器。

```powershell
./scripts/bootstrap_dev.ps1
./scripts/bootstrap_dev.ps1 -Python "C:\Path\To\Python312\python.exe"
```

仅需运行画布和宿主 MCP 时，可在没有 `.venv` 的新仓库中手工安装 `.[canvas]`。不要从旧电脑复制 `.venv`。

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -e ".[canvas]"
```

### 4. 构建画布前端页面

```powershell
Set-Location web/canvas
npm ci
npm run build
Set-Location ../..
```

构建后画布使用 `web/canvas/dist/`，日常无需运行 Node 开发服务器。

### 5. 启动画布验证 L1 就绪

只读检查启动条件用 `./scripts/check_environment.ps1 -StartupOnly`。需要实际启动时运行 `./scripts/start_canvas.ps1`，脚本会先执行同一检查，再打开本机画布，默认地址为 `http://127.0.0.1:8765`。

## 四、L2 视听剪辑与宿主 MCP 接入

### 1. 安装 FFmpeg 与 FFprobe

媒体探测、尾帧提取、TTS 变速、字幕压制与成片合并需要相应媒体工具。当前本地 Comfy 能力均要求 FFprobe，除 H3 视频外还要求 FFmpeg，详见各能力声明中的 `requires_executables`。

可下载 Windows 静态构建版并经同意把 `bin` 加入 `PATH`，或经授权运行 `winget install Gyan.FFmpeg`。项目支持用 `LFO_FFMPEG`、`LFO_FFPROBE` 指定绝对路径，在线音色克隆仍从 `PATH` 查找 `ffprobe`。按实际路径检查可执行性。

```powershell
if ($env:LFO_FFMPEG) { & $env:LFO_FFMPEG -version } else { ffmpeg -version }
if ($env:LFO_FFPROBE) { & $env:LFO_FFPROBE -version } else { ffprobe -version }
```

### 2. 可选音频分析增强包

需要更精细的音乐节拍与能量分析时，在项目环境中追加 `audio` 扩展，包含 `librosa` 与 `numpy`。

```powershell
./.venv/Scripts/python.exe -m pip install -e ".[audio]"
```

### 3. 在 AI 宿主中接入画布 MCP（`story_canvas`）

在支持项目级 Skill 的宿主打开仓库根目录，核实 `.agents/skills/` 已加载。以本机 `.codex/config.toml` 为例，将解释器与工作目录改为当前项目的绝对路径。

```toml
[mcp_servers.story_canvas]
command = 'C:\path\to\zero-to-story\.venv\Scripts\python.exe'
args = ["-m", "lfo.canvas", "mcp"]
cwd = 'C:\path\to\zero-to-story'
```

其他客户端按各自格式填写 `command`、`args` 和 `cwd`。没有 MCP 的宿主可按[画布使用指南](canvas-guide.md)用 `./.venv/Scripts/python.exe -m lfo.canvas call ...` 操作同一服务。

## 五、L3 本地 ComfyUI 与官方 Comfy MCP

### 1. 安装 ComfyUI

安装 ComfyUI Desktop 或独立版 ComfyUI，按选定能力核对原生节点。检查显卡驱动与 PyTorch CUDA 环境，确认服务使用本机 HTTP 回环地址，默认 `http://127.0.0.1:8188`。

### 2. 安装官方 `comfy-cli`

`comfy-mcp` 会调用 `comfy-cli`。在选定的系统 Python 或独立工具环境中安装，记录 `comfy.exe` 的实际路径。

```powershell
python -m pip install comfy-cli
comfy --version
(Get-Command comfy).Source
```

### 3. 在项目隔离环境中安装官方 `comfy-mcp`

参照 [Comfy 官方本地 MCP 指南](https://docs.comfy.org/agent-tools/mcp.md#local-comfy-mcp-connection)，将服务隔离安装到 `.venv/comfy-mcp/`，避免与画布主环境的依赖冲突。

```powershell
python -m venv .venv/comfy-mcp
./.venv/comfy-mcp/Scripts/python.exe -m pip install comfy-mcp
./.venv/comfy-mcp/Scripts/comfy-mcp.exe --help
```

### 4. 配置画布使用的 Comfy MCP

按[画布服务配置](local-windows.md#画布服务配置)的 JSON 示例在仓库根目录创建本机专用 `.lfo/comfy-mcp.json`，填入上两步的实际可执行文件路径。默认会先查找 `.venv/comfy-mcp/Scripts/comfy-mcp.exe`，再从 `PATH` 查找 `comfy-mcp`，内部 CLI 默认查找 `comfy`。默认发现满足要求时可省略该文件。

本机 `url` 不带凭据、子路径、查询参数或片段，各处指定的目标须一致。`COMFYUI_URL` 或 `COMFYUI_HOST` 有值时加载器会拒绝配置。需在离线时启动既有实例且自动探测不到模型环境时，指定 `model_venv` 目录，探测次序见[诊断与恢复](local-windows.md#诊断与恢复)。

只读核对配置解析和两个可执行文件的发现结果，以下命令不连接或启动 ComfyUI。

```powershell
./.venv/Scripts/python.exe -B -c "from lfo.comfy.transport import load_runtime_config; print(load_runtime_config())"
```

## 六、L4 ComfyUI 自定义节点与模型

### 能力总览

只准备选定能力。自定义节点放入 `<ComfyUI>/custom_nodes/`，按对应版本的 `requirements.txt` 或上游说明在 **ComfyUI 使用的 Python 环境**安装依赖。核实已有任务状态，在授权范围内安排重启并核对节点。

| 能力 | 画布 Provider | 节点、来源与安装注意事项 |
|---|---|---|
| [H3 视频](workflow-conventions.md) | [comfy](../.agents/skills/comfy-video-executor/capability.json) | 原生节点，按[采样选择](h3-pika-flex.md)准备权重。使用 NVFP4 前核实显卡和驱动支持，核对 MiniMax H3 与 Pika Flex LoRA 的社区许可及地域限制 |
| [Qwen Image 2.1](qwen-image.md) | `comfy-qwen-image` | 原生 `TextEncodeQwenImage21`，参照 [Comfy-Org/Qwen-Image-2.1](https://huggingface.co/Comfy-Org/Qwen-Image-2.1) 与 [Comfy-Org/workflow_templates](https://github.com/Comfy-Org/workflow_templates) |
| [H3 图片](h3-image.md) | `comfy-h3-image` | 原生 `MiniMaxH3ImageConditioning` |
| [Qwen3-TTS](canvas-tts.md) | `comfy-qwen-tts` | 安装 [ComfyUI-Qwen-TTS](https://github.com/flybirdxx/ComfyUI-Qwen-TTS)，按[部署参考](../.agents/skills/qwen3-tts/references/setup.md#获准安装后的最小范围)核实 `transformers` 兼容版本、模型目录层级与语音节点 |
| [Music 3](canvas-music.md) | `comfy-minimax-music` | 原生 `MiniMaxMusic3TextEncode`、`EmptyMiniMaxMusic3LatentAudio`，清单列出[能力声明](../.agents/skills/comfy-music-executor/capability.json)中的默认模型 |
| [YuE2 翻唱](../.agents/skills/comfy-yue2-executor/SKILL.md) | `comfy-yue2-music` | 原生 YuE2 与 SheetSage2 节点，参照 [Comfy-Org/YuE2](https://huggingface.co/Comfy-Org/YuE2)，权重采用 CC BY-NC 4.0，商用须另行核实许可 |
| [人声与伴奏分离](../.agents/skills/comfy-singing-executor/SKILL.md) | `comfy-singing` | 安装 [ComfyUI-MelBandRoFormer](https://github.com/kijai/ComfyUI-MelBandRoFormer)。按 `separator_model` 核对文件，默认 `models/diffusion_models/MelBandRoformer_fp16.safetensors` |
| [RelayVSR 超分](../.agents/skills/comfy-upscale-executor/SKILL.md) | `comfy-upscale` | 除原生节点外还需 `CanvasRelayVSRUpscale`，放入 `custom_nodes/canvas-relayvsr`；权重按 `factor` 倍率成对准备，缺失节点或对应倍率文件只影响本地超分 |
| [H3 局部修脸](../.agents/skills/comfy-h3-face-refine-executor/SKILL.md) | `comfy-h3-face-refine` | 安装 Carasibana 的 `ComfyUI-H3-FaceRefine`，接线适配提交 `d8521d14`。清单列出[执行器](../src/lfo/comfy/models/face_refine.py)的 H3 权重，另按插件说明准备 `face_yolov8m.pt` |

### 按能力列出模型文件

在仓库根目录用项目解释器运行[只读清单工具](../scripts/tools/list_h3_models.py)。除人声与伴奏分离按表中路径核对外，用 `--provider` 选择表中的标识。下列示例分别列出 H3 多参考视频、Qwen 图片、音色克隆和本地超分所需的文件。

```powershell
./.venv/Scripts/python.exe -B scripts/tools/list_h3_models.py --profile pika_flex_int8 --mode r2v
./.venv/Scripts/python.exe -B scripts/tools/list_h3_models.py --provider comfy-qwen-image
./.venv/Scripts/python.exe -B scripts/tools/list_h3_models.py --provider comfy-qwen-tts --mode clone
./.venv/Scripts/python.exe -B scripts/tools/list_h3_models.py --provider comfy-upscale
```

- 默认 `comfy` 按视频模板列出权重，省略 `--profile` 或 `--mode` 时合并相应选项。图片权重来自各自模板。
- Qwen3-TTS 用 `--mode tts` 选预置音色、`design` 选声音设计、`clone` 选音色克隆。省略模式列出全部。每种模式都要准备完整的 1.7B 模型目录和独立 Tokenizer，清单包含[执行器预检](../src/lfo/comfy/models/qwen_tts.py)要求的文件。
- `comfy-upscale` 按倍率成对准备，清单同时列出两档。`factor` 为 2 时用 `models/diffusion_models/relayvsr_x2_lightx2v_int8_convrot.safetensors` 配 `models/vae/relayvsr_flash_vae_x2_fp32.safetensors`，为 4 时用 `models/diffusion_models/relayvsr_x4_int8_convrot.safetensors` 配 `models/vae/relayvsr_flash_vae_x4_fp32.safetensors`。倍率须与 VAE 的 `upscale_factor` 一致，配错倍率会被拒绝提交。
- 输出相对 ComfyUI 根目录的 `models/` 路径。保持子目录与文件名一致，使用 `extra_model_paths.yaml` 时按实际模型类型映射核对。工具不下载权重、不扫描本机、不连接 ComfyUI。

## 七、L5 可选外部服务与工具

| 功能 | 配置与验证范围 |
|---|---|
| MiMo 视听理解与成片盲审 | `MIMO_API_KEY`。默认接口 `https://api.xiaomimimo.com/v1/chat/completions`。[视听脚本](../.agents/skills/mimo-video-understanding/scripts/mimo_video.py)支持 `MIMO_VIDEO_BASE_URL` 和 `MIMO_AUDIO_BASE_URL`，[盲审脚本](../.agents/skills/zero-to-story/scripts/blind_review.py)显式指定接口 |
| MiniMax 在线音色克隆 | `MINIMAX_API_KEY`、可选 `MINIMAX_API_BASE_URL` 和 `PATH` 中的 `ffprobe`。上传克隆前须获得明确说话人授权 |
| 宿主图片工具、外部 `mmx` CLI | 由宿主或用户另行安装和认证，仓库不分发 |

## 八、常用环境变量速查

以下均为可选设置，媒体工具路径见 L2，服务密钥见 L5。

| 环境变量 | 用途 |
|---|---|
| `LFO_COMFY_MCP_URL` | 指定本机 ComfyUI 目标，与配置文件的目标冲突时拒绝加载 |
| `LFO_COMFY_MCP_COMMAND` / `LFO_COMFY_MCP_COMFY_BIN` | 分别覆盖 `comfy-mcp.exe` 与 `comfy.exe` 的路径 |
| `LFO_COMFY_MCP_MODEL_VENV` | 指定离线启动所用的既有模型 Python 环境目录 |
| `LFO_COMFY_MCP_TIMEOUT` | 设置运行超时秒数，须为有限正数，默认 `7200` |
| `LFO_CANVAS_DATA` | 画布数据目录，Windows 默认按项目区分，位于本机 AppData 下 |
| `LFO_WORKSPACE` | 媒体目录，默认仓库内 `workspace/` |
| `LFO_VIDEO_STATE` | 本机视频串行锁与持久回执目录 |

## 九、安装完成验收清单

按已选层级复查，记录仍需人工核实的项目。

- L1 再运行 `./scripts/check_environment.ps1`，按第三节单独验证画布能否启动并打开页面。安装了 `dev` 扩展时，可用 `./.venv/Scripts/python.exe -B scripts/ci/validate_ai_config.py` 校验项目 Skill、指南和本地链接。
- L2 核实媒体工具版本和实际宿主中的 `story_canvas` 接入。L3 核实配置解析与本机服务状态。无参数 `./.venv/Scripts/python.exe -B -m lfo.comfy.admission` 只读取本地提交回执，不能用于探测 Comfy MCP 服务。
- L4 将清单与实际文件及节点逐项核对。后续经授权运行时，执行器按能力检查所选模型并通过 MCP 预检工作流，预检失败停止提交。L5 的凭据有效性与额度留待获授权调用时核实。
