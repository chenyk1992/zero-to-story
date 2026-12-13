# Virtual Presenter

共同的角色、Panel ready、实际末态/音频验收和授权复用规则见[项目共享生产规则](https://github.com/chenyk1992/zero-to-story/blob/main/guides/ai-system-prompt.md)。本文只描述数字人口播如何交接到唯一的节点画布生产入口。

`virtual-presenter` 负责角色、环境、表演、文案、声音参考和 H3 提示词；画布负责保存配置、冻结本次输入、记录运行状态和展示实际成品。两者都不把创作决定藏进 provider adapter。

## 创作资产

项目数据放在 `workspace/projects/<project_id>/`。角色图、全景图、声音、环境视图和已接受的前序视频都是明确输入素材；平台缓存或内部 ID 不进入提示词或画布素材引用。

环境辅助工具可以从约 2:1 的 equirectangular 全景图生成方向视图。它拒绝不符合比例的输入，不拉伸原图。

## 单 Panel 交付

每个口播 Panel 对应一个画布视频组件。组件保存最终提示词、时长、画幅、像素预算、采样配置、步数和本次真正需要的素材连线。连续口播默认保持同一镜头，拆分长口播不构成切镜理由；保持机位、景别、人物画面位置与大小、背景布局和光线，无已定运镜时锁定机位，有运镜时按计划连续承接。只有计划明确安排的切镜或换场才按新镜头起点准备输入。

同镜头后续 Panel 必须从上一段同画幅完整 `ACCEPT` 的实际采用版本提取真实尾帧并连接到 `first_frame`；完整视频引用按用途补充，不能替代首帧。首条及明确的新镜头起点不要求前段尾帧。按[画布指南](https://github.com/chenyk1992/zero-to-story/blob/main/guides/canvas-guide.md)登记尾帧为来源视频的 `derived_outputs`，连线绑定 `source_run_id` 与 `require_accept: true`，保留采用来源；缺少尾帧或来源不能核实时暂停受影响接力。

本地 Comfy H3 同镜头口播可用 `r2v + first_frame`。保留必要参考，遇到引导冲突时报告缺口，不降为仅视频参考接力。实际验收时核对开场、镜头稳定和声音连续性。见[口播交接](https://github.com/chenyk1992/zero-to-story/blob/main/.agents/skills/virtual-presenter/references/canvas-handoff.md)。

执行顺序是：

```text
创作内容确定 → 保存画布草稿 → 页面确认当前版本
→ 服务冻结 snapshot 并创建 queued run
→ 服务内部脚本 worker 启动 Comfy adapter
→ Comfy MCP 上传与预检 → 单次提交并查询原任务 → MCP 取回产物
→ 实际媒体回填 → 内容验收
```

本地 Comfy 是 `queued` 脚本任务，不进入 `pending_agent`，也不需要对话 Agent 再 claim。adapter 不批量执行多个 Panel、不并行调用 ComfyUI、不自动换 seed、改提示词、换 provider 或重提。请求状态不确定时核实原任务，而不是新建另一请求。

故事生产的执行单元查看实际输出，记录人物位置、姿态、手势、手持物和动作完成状态，以及声音、对白、停顿、同步和可懂度。同镜头续接实际连看前段结尾与本段开头，检查镜头、构图、光线和姿态是否突变，并查看段内是否保持已定镜头关系；首帧参数齐全不等于接缝合格。再作一次 `ACCEPT`、`REJECT` 或证据不足时的 `INCONCLUSIVE`；明显段界跳变不能作为连续口播接受。证据不足先复核，仍不清楚就只阻塞相关依赖。明确计划的切镜或换场按其计划验收。

## 多 Panel 与最终交付

多个 Panel 仍按画布运行逐个冻结和提交；视频资源保持全局串行，提示词、资料、独立素材和检查可在资源允许时并行准备。依赖上一段末态的 Panel 必须等待上一段实际接受。

当前画布没有隐含的自动全片组装步骤。用户需要完整成片时，主会话只使用已接受的实际片段，并通过当前已接入、明确授权的确定性媒体流程完成顺序、声音和字幕处理；没有可用能力时报告具体缺口，不能把若干成功片段描述成已经组装的成片。最终文件仍需检查可播放性、顺序、接缝、声音、字幕和同步。

本机环境见[Local Windows ComfyUI profile](https://github.com/chenyk1992/zero-to-story/blob/main/guides/local-windows.md)，Canvas 状态、恢复和回填见[画布指南](https://github.com/chenyk1992/zero-to-story/blob/main/guides/canvas-guide.md)。
