# 富文本粘贴、文件上传、页面素材与错误恢复细则

仅在涉及在线富文本编辑器写入、页面文件上传、网页原图/批注截图提取或浏览器操作报错恢复时读取。基础安全、UID 循环与确认红线见 [SKILL.md](../SKILL.md)。

## 一、表单填写 vs 在线富文本编辑器粘贴

`take_snapshot` 返回 `editable=true` 的元素可直接写入，无需盲点猜出来的 Edit 按钮：
- **普通表单控件**（输入框、文本域、下拉框）：单字段用 `fill`，多字段用一次 `fill_form`（禁止并行多次 `fill`）。
- **在线文档与富文本编辑器**（飞书/Lark、Notion、语雀、Google Docs 等）：使用 `paste`（若 `fill` 报选区未覆盖目标同样改用 `paste`）：
  1. 先把光标放入正文段落（`click` 空段落；新建文档若只有标题，点击标题后依次 `press_key End` → `press_key Enter` 新起正文段落，防止正文写进标题）；
  2. 用单次 `paste` 按顺序传入 `items`：文字项 `{text}` 传 Markdown 原文，图片项 `{paths}` 传工作区图片路径并在插图处拆开文字（留在文字里的 `![]()` 不会自动上传渲染）；
  3. 当前宿主若无 `paste` 能力，如实说明限制并请用户手动复制粘贴。
- **`type_text`**：仅用于在已聚焦插入点补入极短文本。

## 二、页面文件上传（`upload_file`）

- 直接调用 `upload_file {uid, paths}`，**不要先 `click` 上传按钮**（会弹出无法接管的系统原生文件框）。
- `uid` 优先选 snapshot 中 `role=file` 的 input（即使隐藏也可用），无 input 时再选可见上传按钮/区域；非多选控件一次只传一个项目内文件路径（或 `<user_attached_files>` 中的路径，项目外文件请用户先发进对话）。
- 返回 `FILE_CHOOSER_NOT_OPENED` 时：重新 `take_snapshot` 改用 `role=file` 重试一次；若为纯拖拽区无 file 控件，说明暂不支持自动上传并请用户手动拖入。
- **确认规则**：用户本轮已明确点名要上传的具体文件与目标位置时直接执行 `upload_file`；未点名具体文件时先提问确认。上传完成并用 `include_snapshot=true` 或 `screenshot` 核实缩略图/文件名后，后续的最终「发布 / 提交 / 保存」仍必须按主文档「外部副作用确认」单独请用户确认。

## 三、页面素材提取与批注截图

- `get_content` 仅返回可见文本，不能据此断言页面无图片/视频；遇弹窗先 `screenshot` 查看，提取媒体时只读检查 `srcset` 完整尺寸 URL（不按缩略图渲染尺寸过滤）。
- 拿到直链媒体 URL 时走项目媒体导入路径落地到 `workspace/assets/uploads/` 或对应项目目录；要求 `N` 张图时须集齐 `N` 次成功写入再报告完成。对话中用户已附带的本地文件直接使用，不回浏览器重抓。
- `screenshot` 默认仅作模型观察证据，未向用户交付前不得声称“已发给你看”。带批注的网页截图只读取标注区域和修改指令，按其附带的源 URL 匹配标签页，不做整页无关转写。

## 四、错误码恢复与非语义控件边界

| 错误码 / 状态 | 标准恢复动作（最多重试一次，不盲目循环） |
| --- | --- |
| `BROWSER_SURFACE_REQUIRED` | 本轮立即停止重试，提示用户打开内置浏览器后结束本轮 |
| `SNAPSHOT_REQUIRED` / `STALE_UID` | 重新 `take_snapshot` 获取最新 UID 后重发一次 |
| `NOT_ACTIONABLE` | 重新 `take_snapshot` 重试一次；仍失败则报告页面阻塞，不盲点 |
| `AUTOMATION_CONTEXT_UNCERTAIN` | 先 `reload` 再重新观察，reload 前禁止继续写入 |
| `BROWSER_BUSY` | 等待当前浏览器动作返回后再串行发送下一个 |
| `CANCELLED` | 先重新观察当前页面状态，不当成普通失败盲目重发 |
| `write_state=unchanged` | `fill`/`fill_form` 未生效，重新 `take_snapshot` 重试一次 |
| `paste_results` 部分失败 / `unchanged` | 遇首个失败即停，**已成功项绝不重发**（防重复粘贴）；重焦点后仅重发剩余项一次，仍无效请用户手动粘贴；`applied` 后截图核对图文位置 |
| `write_state=partial` / `unknown` | 调用一次 `get_content` 核实当前页面内容并如实报告，停止破坏性重试 |
| `load_state=timeout` | 改用具体 `wait_for`（selector 或 `text=...`），不重复 `navigate` |

- **能力边界**：不支持读取剪贴板、拖拽、自定义手势或任意二进制下载；裸 `span`/`div` 脚本绘制的座位图、日历格或 `<canvas>` 内部元素不在语义 `snapshot` 内，直接向用户报出目标位置请其手动点击后再继续接手后续核对。headless 模式无内置浏览器时直接说明并改走其他路径。
