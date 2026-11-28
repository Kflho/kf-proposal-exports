# 界面审查与优化能力（设计记录）

> 状态：已接入 kf-proposal-exports。规范在 `references/interface.md`，流程在 `references/interface-review.md`，模板在 `templates/ui-review/`。本文件只留设计取舍，不重复条文。

## 1. 要解决的问题

界面改动靠看截图后的主观印象；没有基线，没有度量，改完无法证明变好；文案与布局同时改，出问题分不清是哪一类。2026-11 的 locally-save 插件就是实例：弹窗固定 560px，一行 6 个按钮，列表文字被压成竖排，说明文字占三到四行。

## 2. 归属

| 内容 | 位置 | 理由 |
| --- | --- | --- |
| 界面规范与审查流程 | `kf-proposal-exports` 的 `references/interface.md`、`references/interface-review.md` | 界面属于交付物，与页片、配图同一层 |
| 截图、DOM 取值、桌面窗口 | `kf-personal-service` 的 `scripts/ui/cdp.py`、`clicker.py` | 与 VPN、剪贴板同属本机机器能力 |
| 何时做界面审查、开发闸门、测试与发布 | `kf-personal-development` 的阶段路由 | 属于开发阶段 |
| 审美方向与界面评审 | 外部 `taste-skill` 的 `skills/taste-skill/references/app-screens.md` | 完整方法论由上游维护，本仓只写调用点 |
| 文字质量 | `kf-proposal-exports` 的 `references/text-quality.md` | 已有条文，界面文字复用 |

不新开第 6 个 skill：界面优化是开发中的一个阶段，单独成 skill 会与 development 的入口重复。

## 3. 关键取舍

1. **流程与规范分开写**：流程回答「先做什么、什么算通过」，规范回答「结构、文案、状态怎么写」。两份文件互相引用，不复制条文。
2. **度量覆盖六类指标**：容器、文本、操作、布局、内容、字体；每类指标都从 DOM 读取。像素级比较由 taste-skill 的 `inspect.mjs` 负责。
3. **截图使用 CDP，不截取桌面**：弹窗类界面在桌面截图上会被遮挡、缩放和 DPI 影响；CDP 按选择器裁切，结果可重复。桌面窗口保留 `clicker.py shot` 作为备用方式。
4. **默认隐藏目标窗口**：CDP 截图不需要窗口可见；打开设置窗口会创建新窗口，脚本在 50ms 轮询里隐藏它，结束时恢复截图前已存在的窗口，期间新建的窗口直接关闭。
5. **闸门按字段判**：每个界面可以 `allow` 放过个别字段（例如帮助页允许长段落），其余按 `interface-review.md` 第 6 节判。

## 4. 与既有能力的关系

- 文字检查：`text_consistency.py` 已扩到代码注释与 TS/JS 中文字符串；界面文案的变化会被同一条闸门抓到。
- 页片审美：`deck_critique.py` 与 taste-skill 的方法不混用；界面取 taste-skill 的 app-screens，页片取 deck-critique。
- 工具复用：`cdp.py` 是通用 Electron 工具，不写 Obsidian 专用逻辑；Obsidian 的界面清单放在项目自己的 `screens.json`。

## 5. 待办

- 把 `templates/ui-review/capture_ui.py` 的窗口隐藏与恢复在 macOS 上补实现；当前只在 Windows 生效。
- 增加「同一界面两种数据量」的截图（空文件夹 / 20 个包），检查空态与长列表。
- 观察真实项目两轮后，再决定是否把 20 行折叠、两行说明这些阈值写进规范或保留为建议。
