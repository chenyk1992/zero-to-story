# H3 工作流约定

[画布能力声明](../.agents/skills/comfy-video-executor/capability.json)定义模式、输入和采样约束。[适配器](../.agents/skills/comfy-video-executor/scripts/execute.py)按冻结配置选择[模板](../.agents/skills/comfy-video-executor/templates/)。模板示例值不构成用户选择。

## 模式和素材槽位

从实际连线确定素材用途和顺序，不从提示词反推。普通参考控制身份、动作或声音；独立首帧控制开场。需要带声视频前缀时，确认重叠段与接续、时长和采用版本兼容，见[执行协议](../.agents/skills/comfy-video-executor/references/execution.md)。提示词长度以所选能力的实际预检为准，不套用其他模型的字数限制。

## 采样模板

[采样选择](h3-pika-flex.md) · [按模板列出权重](../scripts/tools/list_h3_models.py) · [绑定和输出测试](../tests/canvas/test_comfy_executor.py)

维护模板时按节点类型和连线定位，避免依赖数字 ID。离线测试覆盖工作流结构和参数绑定；实时节点、权重及输出仍需在获授权的画布运行中核实。内容采用按[共享规则](ai-system-prompt.md)处理。
