# zero-to-story

作者：**chenyakun**。项目自有代码采用 [MIT](LICENSE)，第三方内容见[许可说明](THIRD_PARTY_NOTICES.md)，参与开发见[贡献指南](CONTRIBUTING.md)。

这是一个从小说、剧本走向影像作品的故事创作与导演工作台。你提供灵感、已有章节或剧本，AI 负责分析人物、冲突与叙事结构，提出改编范围、片长与拍摄设计建议，再通过节点画布组织角色参考、故事板、提示词和实际视频，推进到剪辑成片。

项目有三个独立完整作品入口：影视剧和叙事短片用 [zero-to-story](.agents/skills/zero-to-story/SKILL.md)，歌词、歌曲、器乐及独立 MV 用 [music-video-creator](.agents/skills/music-video-creator/SKILL.md)，广告、品牌传播和电商宣传用 [advertising-creator](.agents/skills/advertising-creator/SKILL.md)。

## 快速开始

Windows 新电脑先运行只读环境预检，按提示自行准备依赖：

```powershell
./scripts/check_environment.ps1
```

以下安装步骤在你主动选择安装后执行：

```powershell
./scripts/bootstrap_dev.ps1
cd web/canvas
npm ci
npm run build
cd ../..
./scripts/start_canvas.ps1
```

画布默认地址为 `http://127.0.0.1:8765`。依赖、MCP、ComfyUI 与模型的准备步骤见[安装指南](guides/install-guide.md)，页面操作与接入边界见[画布使用指南](guides/canvas-guide.md)。

## 文档

- [新手指引与 Skill 用法](site/index.md)
- [Skill 场景检查](site/skill-experience-checks.md)
- [Virtual Presenter](site/virtual-presenter-guide.md)
- [发布检查](site/open-source-release.md)

以上页面的源文件位于 `site/`，由根目录的 `mkdocs.yml` 构建为静态站点：`python -m mkdocs build --strict`。

## 项目结构

| 路径 | 内容 |
|---|---|
| `src/lfo/` | 画布服务、提供方适配、后期处理 |
| `web/canvas/` | 画布前端 |
| `tests/` | 测试 |
| `.agents/skills/` | 项目 Skill，供 Agent 按需读取 |
| `guides/` | Agent 使用的生产规则与操作契约 |
| `scripts/` | 启动、安装、校验与工具脚本 |
| `AGENTS.md` | Agent 根规则 |
| `site/` | 面向使用者的文档源 |

用户素材与运行产物位于 `workspace/`，不纳入 Git。
