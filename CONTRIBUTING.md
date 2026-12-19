# 参与开发

从完整源码目录安装，使用 Python 3.12 和 Node.js 22.12 或更高的受支持版本：

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -e ".[dev,canvas]"
cd web/canvas
npm ci
cd ../..
./.venv/Scripts/python.exe scripts/ci/check.py quick
./.venv/Scripts/python.exe scripts/ci/check.py full
```

`quick` 运行静态检查、配置检查、登记规则关联的测试及 JUnit 审计。`full` 还包含 Pyright、Canvas 前端测试与构建、完整 Python 测试。局部检查可选 `canvas`、`skills` 或 `frontend`。安装了 site 依赖的环境另跑 `site` 做严格文档构建。

本地默认对比工作树与 HEAD。跨提交用 `--base <提交号>` 指定改写前版本。CI 对比 PR 基线或推送前版本。改写可以废弃旧规格。删除登记项、更换测试、变更执行方式或改写固定题目时，把检查输出的 change 值和具体理由逐行记入 [变更记录](scripts/ci/changes.csv)。评审时核对理由、断言与实际行为。

## 创作文本对照

从[固定题目](scripts/ci/creative_cases.csv)选取受影响场景。用相同输入和生成设置分别取得两版文本。各保存为一份 UTF-8 JSON 对象，键为 case_id，值为完整文本。两份文件必须覆盖相同题目。将输出和评审记录留在临时目录。

```powershell
$batch = Join-Path $env:PI_SCRATCH_DIR 'review-01'
./.venv/Scripts/python.exe scripts/ci/review.py $batch --prepare "$env:PI_SCRATCH_DIR\old.json" "$env:PI_SCRATCH_DIR\new.json"
# 完成独立评审后执行
./.venv/Scripts/python.exe scripts/ci/review.py $batch
```

评审者只读取 pairs.json 和 review.json。按 required 和 forbidden 在 review.json 的 A、B 中分别填 pass、fail 或 unknown。preference 填 A、B、tie 或 unknown，evidence 写具体依据。保留 digest，评完再由工具读取 key.json 揭示版本。硬性要求优先。任一退步、两版都失败或结论未定返回 1，输入有误返回 2。全部持平可通过，但报告改进时须另列实际提升。CI 检查题目变更，创作质量须单独评审。


媒体集成测试需要 PATH 中的 FFmpeg 和 ffprobe。没有这些工具时跳过项不代表媒体能力验证通过。测试使用系统临时目录，不使用真实用户工作区，不提交付费生成。

运行时改动应附上能复现问题的行为测试；画布协议或媒体绑定变更运行全量检查。遵循 [AGENTS.md](AGENTS.md) 和 [共享生产规则](guides/ai-system-prompt.md)，保留未提交修改和用户数据。PR 描述说明问题、最终行为与实际验证结果。

当前 wheel 只打包 `src/lfo`；完整画布还需要源码树的 Web 构建和项目 Skills，不能将单独 wheel 当作完整桌面发行版。
