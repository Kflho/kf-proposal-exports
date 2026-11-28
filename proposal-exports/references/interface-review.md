# 界面审查流程

> 规定怎么把「界面乱、文字多、读不下去」改成可验证的改动。规范见 [interface](interface.md)；界面文字按 [text-quality](text-quality.md)「用户交互文字」写；截图工具在 `<kf-personal-service>/scripts/ui/`；审美评审调外部 taste-skill。

## 1 触发

- 新建或修改弹窗、设置页、状态栏、通知、空态、错误态；
- 用户说「界面乱、字太多、读不下去、不好看」；
- 发布前界面自查。

## 2 产物

项目内建 `dev/ui-review/<日期>/`，不提交到版本库：

| 文件 | 内容 |
| --- | --- |
| `screens.json` | 界面清单：入口、选择器、要覆盖的状态 |
| `before/`、`after/` | 每个界面同一窗口尺寸的截图 |
| `report.json` | 度量原始数据 |
| `report.md` | 度量对比、问题单、未解决项、下一步 |

产物检查：`python scripts/check_ui_review.py --project <项目>`；有 `dev/ui-review/<日期>/` 但缺 before/after 截图、`report.json` 或 `report.md` 时返回 1。没有审查目录时跳过，加 `--require` 则缺目录也失败。

## 3 执行步骤

审查按以下八步执行：

| 步 | 做什么 | 判据 | 工具 |
| --- | --- | --- | --- |
| 0 问题卡 | 写清这张界面回答哪个问题、用户下一步做什么、现状证据 | 能说清「怎样算改好」 | 项目笔记 |
| 1 清单 | 列入口（命令 ID / URL）、选择器、状态（空、有数据、错误、进行中、禁用） | 每屏覆盖「空 + 有数据」两态 | `screens.json` |
| 2 基线 | 打开界面，按选择器截图 | 标题、正文、按钮都看得清 | `capture_ui.py`、`cdp.py shot` |
| 3 度量 | 执行 `ui_audit.js`，把六类指标写进 `report.json` | 指标齐全 | `capture_ui.py` |
| 4 评审 | 按 [interface](interface.md) 与 taste-skill 检查表逐条对照，写问题单 | 每条有界面、证据、改法 | 人工 + 截图 |
| 5 修改 | 一次改一类，顺序见第 5 节 | 每类改完重截同一界面 | 项目代码 |
| 6 复检 | 同尺寸 `after` 截图与度量对比，跑文字检查、构建、测试 | 第 6 节闸门全部通过 | 同一驱动脚本 |
| 7 留档 | 写 `report.md`，在项目笔记 `# tests` 增加人工验收条目 | 下一个人能按记录复现 | 项目 `dev/` |

## 4 界面清单

模板在 `templates/ui-review/screens.json`，复制到项目的 `dev/ui-review/<日期>/` 后按实际界面改。

```json
[
  {
    "name": "export",
    "target": "app://obsidian.md",
    "open": "app.commands.executeCommandById('locally-save:export-bundle')",
    "select": ".modal",
    "pad": 16
  }
]
```

| 字段 | 含义 |
| --- | --- |
| `name` | 截图文件名，也是报告里的界面名 |
| `target` | 页面目标的 url 或标题片段；设置窗口这类独立窗口写标题 |
| `setup` | 截图前在主窗口执行的 JavaScript，每屏执行一次 |
| `prepare` | 截图前在目标窗口执行的 JavaScript，用于点开某个设置页 |
| `open` | 打开界面的 JavaScript |
| `select` | 截图与度量的 CSS 选择器 |
| `pad` | 截图向外扩的像素，默认 16 |
| `close` | 截图后收起的 JavaScript；设置窗口写 `"true"` 保持打开 |
| `allow` | 放过某个闸门字段，例如帮助页允许长段落：`["text.longestLines"]` |

界面清单本身是交付物；新增界面时加一行。

## 5 修改顺序

1. 容器：宽度、最大高度、滚动区与固定操作区。
2. 信息层级：把大段说明换成状态区、分区标题、表格或清单。
3. 文案：按 [interface](interface.md) 第 6 节与 [text-quality](text-quality.md) 改写。
4. 操作层级：每屏一个主按钮；行内一个动作加一个“更多”菜单。
5. 状态：空、零、加载、错误、禁用。
6. 颜色与主题：在状态与主操作上着色；深浅主题各看一次。

每类改完立即重截同一界面。

## 6 度量与闸门

`ui_audit.js` 在页面里执行一次，返回下表数据；`capture_ui.py` 汇总成 `report.json` 与 `report.md`。

| 类 | 指标 | 闸门 |
| --- | --- | --- |
| 容器 | 宽、高、视口占比、是否超出视口 | 操作区可见 |
| 文本 | 总字数、最长说明行数、说明条数、重复句 | 最长说明不超过两行 |
| 操作 | 按钮数、主按钮数、每行按钮数、无名称的图标按钮 | 每屏最多一个主按钮、每行最多两个、图标按钮都有名称 |
| 布局 | 横向溢出元素数、被裁剪文本块数 | 两项为 0 |
| 内容 | 绝对路径命中数、内部编号命中数 | 正文为 0 |
| 字体 | 最小字号、字号种类数 | 字号不超过四档 |

度量用于比较 before / after 与按闸门检查；人工判断按第 9 节的三问。

## 7 工具

| 工具 | 位置 | 用途 |
| --- | --- | --- |
| `cdp.py` | `<kf-personal-service>/scripts/ui/cdp.py` | 列目标、执行 JS、按选择器截图、等元素出现；`capture()` 供驱动脚本复用 |
| `clicker.py shot` | `<kf-personal-service>/scripts/ui/clicker.py` | 窗口与整屏截图；`--full` 截整个虚拟桌面 |
| `capture_ui.py` | `templates/ui-review/` | 读 `screens.json`，逐屏打开、截图、度量、写报告 |
| `ui_audit.js` | `templates/ui-review/` | 第 6 节的度量表达式 |

前置：Electron 应用带 `--remote-debugging-port=9222` 启动。项目 README 或 `dev/` 记录启动命令与端口。

## 8 常见问题与改法

| 现象 | 改法 |
| --- | --- |
| 列表行文字竖排 | 行内只留一个动作，其余进“更多”菜单；信息列给最小宽度 |
| 弹窗内容挤成一列 | 加宽到 720 到 880px；说明压到一句 |
| 正文出现本机路径与长编号 | 正文只留短编号；完整路径进悬停与“复制路径” |
| 状态窗口是整段散文 | 改事实格或表格：电脑、内容编号、基准、最后上报 |
| 每行五到六个按钮 | 主操作 + “更多”菜单；危险操作进菜单并二次确认 |
| 按钮被滚出视野 | 内容区滚动，操作区固定 |

## 9 复检清单

- [ ] 每个界面有 before / after 同尺寸截图；
- [ ] 第 6 节闸门全部通过；
- [ ] `readability_check.py --root <项目> --comments --tests <测试仓>` 0 error；
- [ ] `text_consistency.py --root <项目>` 0 error；
- [ ] 构建与测试通过；
- [ ] 人工三问通过：5 秒内能说出这是什么与下一步；该显示的信息都在；颜色只表达状态与主操作。

## 10 边界

开发流程、测试与发布由 `kf-personal-development` 负责；截图、点击与浏览器接口由 `kf-personal-service` 提供；文字格式按 `kf-standard/references/writing.md`；界面文字质量按本 skill 的 [text-quality](text-quality.md)。
