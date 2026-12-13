# Comfy H3 执行与诊断

[画布执行入口](../SKILL.md) · [快照约束](../capability.json) · [适配器](../scripts/execute.py) · [各模式样例及回归测试](../../../../tests/canvas/test_comfy_executor.py)

## Confirmed snapshot

从原运行取得冻结输入，按实际连线核对参考身份和顺序，不从提示词或历史运行补参数。旧版配置有多份副本时先查明冲突来源。

独立首帧与带声视频前缀只能选一种。前缀使用第一条视频及其原声，其他声音参考仍为独立输入。确认前核实实际片长与 H3 帧数要求、重叠窗口和后续引用；采用版裁切按[派生与重开](../../zero-to-story/references/video-qc.md#后期与采用状态)处理。检查实际开场及接缝，不承诺逐像素一致。

### Pika Flex and execution options

[采样选择](../../../../guides/h3-pika-flex.md)以当前镜头需要为准。分块解码须显式选择，遇到内存错误不自动切换或重提。

### Execution measurements

对照当前运行的 `execution-report.json` 与[计时实现](../../../../src/lfo/comfy/transport.py)。等待时间可能包含排队和加载；没有提供方证据的显存和内部阶段耗时保留未知。

## Canvas service invocation

仅画布服务执行冻结任务。连接与故障恢复见[本机诊断](../../../../guides/local-windows.md#诊断与恢复)。提交或终态未知时保留原回执和已有任务 ID，不手工解除或补造 ID。空队列或缺少历史不能作为实例重启证据；资源释放与原画布运行的核实分开处理。技术结果与内容验收按[共享规则](../../../../guides/ai-system-prompt.md)区分。
