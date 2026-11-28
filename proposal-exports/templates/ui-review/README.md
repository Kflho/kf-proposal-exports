# 界面截图与度量模板

> 复制本目录到项目的 `dev/ui-review/<日期>/`，按实际界面改 `screens.json`。流程与闸门见 `references/interface-review.md`，规范见 `references/interface.md`。

## 前置

1. 目标应用带 `--remote-debugging-port=9222` 启动。Obsidian 的启动命令示例：
   `"D:\Software\Common\Obsidian\Obsidian.exe" --remote-debugging-port=9222`
2. 本机装有 `kf-personal-service`；脚本通过它的 `scripts/ui/cdp.py` 连接。找不到时用 `--service` 指定目录。
3. 本机装有 `websocket-client`；缺少时 `cdp.py` 会给出安装命令。

## 用法

```bash
# 改前
python dev/ui-review/2026-01-04/capture_ui.py --tag before

# 改后，并与改前对比
python dev/ui-review/2026-01-04/capture_ui.py --tag after \
  --compare dev/ui-review/2026-01-04/before/report.json
```

输出：

| 文件 | 内容 |
| --- | --- |
| `before/<界面>.png` | 每个界面一张截图 |
| `before/report.json` | 六类度量原始值 |
| `before/report.md` | 度量表、闸门违规、与上一轮的对比 |

退出码：0 通过；1 有闸门违规；2 参数或连接错误。接进项目脚本时按退出码判断。

## screens.json 字段

| 字段 | 含义 |
| --- | --- |
| `name` | 截图文件名与报告里的界面名 |
| `target` | 页面目标的 url 或标题片段；Obsidian 主窗口写 `app://obsidian.md`，设置窗口写 `设置` |
| `setup` | 截图前在**主窗口**执行的 JavaScript；打开设置窗口这类一次性动作用它，每屏只执行一次 |
| `prepare` | 截图前在**目标窗口**执行的 JavaScript；点开某个设置页这类动作用它 |
| `open` | 打开界面的 JavaScript；命令面板类界面用 `app.commands.executeCommandById` |
| `select` | 截图与度量的 CSS 选择器 |
| `pad` | 截图向外扩的像素，默认 16 |
| `close` | 截图后收起的 JavaScript；设置窗口写 `"true"` 保持打开，避免下一屏要重开 |
| `allow` | 放过某个闸门字段，例如帮助页允许长段落：`["text.longestLines"]` |

## 注意

- 一屏失败不会中断其它屏；失败原因打在 stderr，报告里没有这一屏。
- `setup` 打开设置窗口后要等约 1 秒；驱动已经在执行后等待，界面复杂时在 `prepare` 里自行加重试。
- 截图与度量只读 DOM，不改界面；`close` 与 `prepare` 会真的点击按钮，只点关闭与导航。
