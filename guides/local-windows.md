# 本机 ComfyUI 与画布 MCP

共同的确认、排队、失败和验收规则见[项目共享生产规则](ai-system-prompt.md)。画布服务持有自己的官方本地 Comfy MCP 会话；不读取宿主的 `.codex/config.toml`。

## 当前机器与准备

当前参考安装是 ComfyUI Desktop `D:\ComfyUI\Comfy-Desktop\ComfyUI\ComfyUI`，服务地址 `http://127.0.0.1:8188`，GPU RTX 5080 16GB。新机器应按实际目录配置。官方 `comfy-mcp` 安装在项目隔离环境 `.venv/comfy-mcp/`，它内部调用已安装的官方 `comfy-cli`；具体安装方法见[官方本地 MCP 指南](https://docs.comfy.org/agent-tools/mcp.md#local-comfy-mcp-connection)。项目预检不自动安装或升级依赖。

H3 需要已配置的节点和模型；`pika_flex_int8`（默认推荐）需要 INT8 ConvRot 扩散/视频 VAE 模型与 `pika_h3_flex_*_v1_bf16.safetensors` LoRA，`pika_flex_nvfp4`（备用）需要 `MiniMax_H3_*_pruned_nvfp4.safetensors` 与相同 LoRA。Qwen 图片和 TTS 需要各自节点与模型。每次运行以 MCP 的实时节点、模型文件名及工作流预检为准，不用旧检查记录替代。

项目默认使用 `pika_flex_int8`（6 步 Pika Flex LoRA、INT8 ConvRot 权重与视频 VAE、Spark 20%）。本机已验证 ComfyUI 0.50.0 的 `BlockSparseAttention` 支持 `spark-attn`。在其他机器上可选「常规注意力」关闭 Spark。`pika_flex_nvfp4` 仍为 6 步备用配置，`native` 至少 8 步。流程不按 GPU 型号分支，也不自动下载模型或更新节点。具体参数与实测结果见 [Pika Flex 指南](h3-pika-flex.md)。

本机 RTX 5080 16GB 由核显负责显示输出，ComfyUI 运行 0.50.0（PyTorch 2.12.1+cu130、comfy-aimdo 0.6.2）。显存管理沿用默认：`NORMAL_VRAM`、DynamicVRAM、async offload 2 streams、NVML pressure、pinned memory 上限 12876MB 与 NVMe `fast_disk=True` 自动生效，不追加 `--highvram`、`--gpu-only`、`--lowvram`、`--reserve-vram`、`--vram-headroom`、`--high-ram` 或 cache 类参数。启动附加项保存在 comfy-cli 配置 `default_launch_extras`，保持 `--use-sage-attention --enable-manager`；`manager_gui_mode=disable` 用于关闭 comfy-cli 的自动注入，避免后台启动重复传入 `--enable-manager`。

## 画布服务配置

在项目根目录创建本机专用、Git 忽略的 `.lfo/comfy-mcp.json`：

```json
{"comfy_mcp":{"url":"http://127.0.0.1:8188","command":"<项目>/.venv/comfy-mcp/Scripts/comfy-mcp.exe","comfy_bin":"<本机>/Scripts/comfy.exe","timeout_seconds":7200}}
```

也可用 `LFO_COMFY_MCP_URL`、`LFO_COMFY_MCP_COMMAND`、`LFO_COMFY_MCP_COMFY_BIN`、`LFO_COMFY_MCP_TIMEOUT` 与 `LFO_COMFY_MCP_MODEL_VENV` 指定项目服务环境。目标只能是本机回环 HTTP 地址；若配置中的目标互相冲突，执行器会拒绝连接。媒体检查程序仍可用 `LFO_FFMPEG` 与 `LFO_FFPROBE` 指定。

图片、视频、TTS 均由画布内部 worker 在确认后执行，使用同一 MCP 执行链和机器锁。adapter 以 `upload_file(overwrite=False)` 上传冻结素材，从回执取得实际文件名与子目录；一次 `validate_workflow` 核实完整工作流，不普查所有节点 schema，按各能力要求核对模型文件名；完整节点检查供显式诊断使用。先写持久提交意图，再调用一次 `run_workflow(wait=False)`。拿到 `prompt_id` 后立即写入回执，随后用 `job` 查询原任务，以 `fetch_outputs` 将产物取回当前运行目录并检查媒体。保存画布本身不会启动生成。

TTS Base 参考音频要求上传成功回执且源文件在上传前后未变化；不读回服务端文件比较 SHA-256。独立 Tokenizer 只核对 MCP 返回的文件名，不直接检查文件大小。原始 `original.flac` 保留，画布回填按所选语速处理的 `speech.flac`。

## 诊断与恢复

`VideoSubmissionGuard` 的机器互斥覆盖提交与原任务等待。进程丢失后，应用数据目录 `zero-to-story/video/submission.json` 的回执继续阻止未知任务；可用 `LFO_VIDEO_STATE` 指定状态目录。只读检查与原任务核实：

```powershell
./.venv/Scripts/python.exe -m lfo.comfy.admission
./.venv/Scripts/python.exe -m lfo.comfy.admission --reconcile <canvas-request-id>
```

核实只通过 MCP `job` 查询原编号，不重新提交，也不直接改写画布状态。没有远端编号、空队列、断线或等待超时都不能证明任务已经结束。媒体必须来自本次 `fetch_outputs`，路径位于当前运行目录，且通过图片、视频或音频检查后才能回填。

### 受控原视频资源释放

这是保留未知终态的资源释放，不是成功回填。只支持 Windows 本机 Comfy H3 纯图片参考 R2V 视频：1–9 张参考图，不带首帧、视频或音频参考。原服务已实际停止、新的同地址服务进程确实在提交后启动；原请求目录只有一个视频，完整解码通过，文件写入早于重启，视频内嵌的原提示词、全部参考图摘要和输出前缀与画布冻结快照一致。必须使用真实观察到的重启证据与视频 SHA-256，自动核对监听进程、MCP 服务和路径。只靠 `prompt_not_found`、空队列或文件存在不能释放。

运行 `python -m lfo.comfy.recover_local_video <run-id> --video <原视频路径> --sha256 <摘要> --server-restarted-at <含时区的实际进程启动时间> --restart-evidence <实际观察>`。流程先在机器锁内验证并持久化审计、释放匹配机器回执，再由画布重核证据并释放该 run 的资源占用；原 run 保持 `unknown`，不生成、不回填成功、不自动采用。若机器审计已写但画布阶段中断，用 `--audit <审计路径>` 接续，不重做释放。队列中的独立已授权任务可随后由画布正常执行。技术校验不是视听验收。

如果提交已返回远端编号，且操作员实际确认 ComfyUI 重启等事件已使原任务失败或取消、原历史无法再查询，可使用 `--operator-reconcile <原请求编号> --provider-task-id <原Comfy任务编号> --terminal-status failed|cancelled --reason "实际核实依据"` 记录审计并清除完全匹配的机器回执；它不会修改 Canvas run 状态，也不会提交新任务，`prompt_not_found`、空队列或历史缺失本身不足以判定失败或取消。

如果提交未返回远端编号，操作员已实际确认旧实例停止，并已启动同一地址的新实例，可使用 `--operator-reconcile <原请求编号> --server-restarted-at <含时区的ISO时间> --terminal-status failed --reason "旧实例停止与新实例启动的实际证据"`。此入口只接受原回执也没有远端编号的情况；重启时间必须晚于提交且不晚于当前时间，并通过 MCP 核实原地址服务已就绪。它先保存原回执、重启证据及原因的审计，再解除机器占用；不能用空队列推断重启，也不能伪造任务编号。随后须通过 Canvas 的原请求恢复接口，以同一证据记录失败；只有两层状态均已核实且用户已授权重提时，才能创建新的 Canvas 请求。该命令本身不会生成。

本地 ComfyUI 离线时，共享连接层以 MCP `server_info` 获取既有工作区和启动选项，使用该安装的既有模型 Python 环境调用 `launch_comfyui`，再检查服务就绪。可用 `LFO_COMFY_MCP_MODEL_VENV` 指定环境；否则依次寻找安装内 `.venv`、`venv` 和 Desktop 旁的 `standalone-env`。找不到即停止，不继承画布的虚拟环境。启动超时保留 `startup.json`，阻止重复拉起；在线实例直接复用。

Windows 的 MCP stdio 会话用进程树清理退出资源；若短任务的会话直接拉起 ComfyUI，关闭连接可能连带终止服务。项目离线恢复改由独立隐藏的 `lfo.comfy.service_keeper` 持有启动会话，adapter 只连接已就绪服务。启动用原子 `startup.json` 预留，状态和日志保存于上述应用数据目录；超时或未知不终止启动者、不清除未核实预留、不重复拉起。常驻持有者只每分钟观察一次服务，不提交媒体；观察失败保留未知，已确认服务停止后退出，不自动重启。生成任务结束不关闭 ComfyUI，也不主动清空其模型缓存。正常 adapter 连接仍沿用下面的按需检查规则。

正常连接不额外查询服务状态，也不增加 HTTP/TCP 健康探测。仅提交前的上传、工作流检查等安全操作失败且 `server_info` 证实离线时，才执行上述启动流程并重试该操作一次；若实例在线，直接报告原操作错误。任何一次提交尝试后，都不自动启动恢复或重提原任务。

真实生成只执行已确认且输入明确的画布请求。环境检查、文档维护和自动测试不启动真实媒体生成。
