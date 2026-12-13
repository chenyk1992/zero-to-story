# 项目规则

独立 H3 提示词写作直接读对应 Skill。媒体制作和流程维护先读[共享规则](guides/ai-system-prompt.md)，按需查阅参考。历史和示例仅作参考。媒体只经节点画布执行；生成、重提或更换提供方须有明确授权。可经 MCP 启动既有 ComfyUI，不安装或更新依赖。

修改前检查工作树和相关差异。保留用户改动与素材。除非明确要求，不改凭据、环境配置、外部安装、模型或缓存，不提交或推送。临时文件和测试输出放临时目录，测试不写真实 `workspace/`。制作产物按项目归档，不散放工作区根目录或新建 `workspace/runs/`、`workspace/exports/`。清理前核实画布和下游引用。

公开规则放 guides，用户教程放 site，内部记录放 docs。流程变更核对上下游、例外和实际验收，用正反场景验证行为。按[CI](.github/workflows/ci.yml)选择检查，跨模块跑全量测试。报告验证结果和缺口。

GitHub Issue 和规格通过 gh 操作：[流程](docs/agents/issue-tracker.md) · [分类](docs/agents/triage-labels.md) · [领域资料](docs/agents/domain.md)。
