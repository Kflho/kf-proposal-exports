# 界面规范

> 适用于桌面应用的弹窗、设置页、状态栏、通知与网页界面。审查流程见 [interface-review](interface-review.md)；界面文字的质量按 [text-quality](text-quality.md)「用户交互文字」写。
>
> 能由脚本判定的项（溢出、说明行数、按钮数、路径与编号、字号档位、图标按钮名称）由 `templates/ui-review/capture_ui.py` 的闸门检查，本文件只写判据与需要人工判断的部分。

## 1 依据

| 代号 | 来源 |
| --- | --- |
| O | [Obsidian Plugin guidelines](https://docs.obsidian.md/Plugins/Releasing/Plugin+guidelines)、[Settings](https://docs.obsidian.md/Plugins/User+interface/Settings)、[Modals](https://docs.obsidian.md/Plugins/User+interface/Modals) |
| R1 | 外部 taste-skill 的 `skills/taste-skill/references/app-screens.md`（23 个真实产品界面） |
| R2 | [NN/g 进度指示](https://www.nngroup.com/articles/progress-indicators/) |
| R3 | [NN/g 确认对话框](https://www.nngroup.com/articles/confirmation-dialog/) |
| R4 | [GOV.UK 按钮](https://design-system.service.gov.uk/components/button/) |
| R5 | [restic restore](https://restic.readthedocs.io/en/stable/050_restore.html)、[Duplicati restoring](https://duplicati-documentation.readthedocs.io/en/latest/getting-started/restoring-files/) |
| L | 本机 Obsidian 1.15.1 实测：默认弹窗宽 560px；`--modal-width` 不改变宽度，`width` 生效 |

规则后的字母是出处；设计取舍与未验证项见 `design-notes/interface-review-design.md`。

## 2 每屏一个问题

- 写一句：用户打开它要完成什么（选择同步包、看同步状态、修改设置）。
- 最大的块回答这个问题；其余信息放详情、帮助或日志。
- 一屏做一件事；第二件事拆成第二个弹窗或分区。

## 3 结构

| 区域 | 内容 | 约束 |
| --- | --- | --- |
| 标题 | 动作 + 对象（应用同步包） | 一行，陈述句（H） |
| 说明 | 一句话说明结果 | 一行，最多 30 字（H） |
| 状态区 | 当前版本、基准、上次同步 | 2 到 4 个事实，标签在上、值在下（R1） |
| 内容区 | 选项、列表、报告 | 一个分区一个 h3（R1） |
| 操作区 | 主按钮 + 次按钮 | 固定在底部，滚动时可见（R4） |

标题最多两级：页面标题 18 到 32px，区块标题 16px（R1）。同一屏的说明只写一次；流程解释放帮助页（H）。

## 4 宽度与间距

- 正文每行 45 到 75 个字符，中文按 25 到 40 字一行换算（R1）。
- 弹窗最小 560px（L）；表单类 720 到 880px（H）。
- 表单行最小 520px；说明与控件并排时给控件保留 180px（H）。
- 间距用 4 的倍数：4、8、12、16、24（R1，4px 基准）。
- 内容区滚动，操作区固定（H，见 [interface-review](interface-review.md) 第 8 节）。

## 5 信息层级

- 字号用四档：22 标题、16 区块、14 正文、12 辅助（R1）。
- 说明最多两行；超过两行改成分条、表格或帮助页（H）。
- 数字右对齐并使用等宽数字（R1）。
- 状态用事实格：每格一个标签加一个值，标签 12px 灰色，值 14px（R1）。
- 一个屏只有一处强调色，用于主操作或当前状态（R1）。

## 6 文案

- 设置项写名字加一句说明；名字能讲清就只写名字（O）。
- 按钮写动作与结果：`应用 3 个文件`、`移到回收站`（R3）。
- 报错写原因与下一步：`文件夹不存在。请检查路径，或粘贴一份包文件的完整路径。`（H）
- 界面正文只写用户需要的状态；完整路径、内部编号与实现理由放悬停、详情或日志（H）。
- 空态写一句下一步；零值写 0（R1）。
- 一条通知只说一件事；例行成功写进状态栏与更新记录（[text-quality](text-quality.md)）。

## 6.1 语体与用词

语体、用词与文字质量的总规范在 `kf-standard/references/writing.md`；本节只列界面场景的落笔判据。

界面统一用**科技语体**：客观、步骤化，一条写一个动作或一个结论，不夹评价与劝说。

| 规则 | 写法 |
| --- | --- |
| 称呼 | 用「这台电脑」「其他电脑」「你」；不用「对方」「我这边」「上面那台」 |
| 标题 | 动作 + 对象：`导出同步包`、`应用同步包`、`检查完整备份`；不用反问句、不用比喻 |
| 说明 | 一句结论；先写发生什么，再写要做什么 |
| 报错 | 原因 + 下一步；不写模块名、函数名、内部编号 |
| 通知 | 一条一句话；例行成功写状态栏，不弹通知 |

界面禁用内部术语与工程口语，按下表替换：

| 内部说法 | 界面写法 |
| --- | --- |
| 基准 | 当前使用的完整备份；更新包的起点 |
| 基准校验值 / stateId / 校验值 | 内容编号 |
| 对表 / 上报 | 同步状态 |
| 回收目录 | 回收站 |
| 差分更新包 | 从旧完整备份到新完整备份的更新包（第一次出现时写全，之后可简称差分更新包） |
| 第 N 代 | 第 N 版 |
| 走 / 搬 / 塞 / 攒 / 砍 / 接上 / 兜底 | 使用、复制、写入、累积、删除、应用、备选方式 |

检查命令：

```bash
python <kf-proposal>/scripts/readability_check.py --root <项目> --docs --comments --tests <测试仓>
python <kf-proposal>/scripts/text_consistency.py --root <项目> --warnings
python <kf-proposal>/scripts/ui_text_check.py --root <项目>   # 界面术语、反问标题、过长说明、路径与编号
```

三个脚本共用同一份词表与判据；界面文字与文档使用同一套判据。

### 界面文字改动流程

界面文字不允许边查边改。固定四步：

```bash
python scripts/ui_text_check.py --root <项目> --export dev/ui-copy-review.tsv
# 逐条把 status 改成 approved / rejected / unchanged，approved 的填 replacement
python scripts/ui_text_check.py --root <项目> --review dev/ui-copy-review.tsv
python scripts/ui_text_check.py --root <项目> --apply dev/ui-copy-review.tsv
```

1. **导出**：全部中文串进入审查表，默认 `pending`，建议替换只能填在 `replacement` 列。
2. **判定**：一条一条过，写清 `approved` 或 `rejected`；`rejected` 要写 `note`。
3. **门禁**：`--review` 必须报 0 条待判定，`--apply` 遇到 `pending` 直接拒绝。（人工：界面文案检查单）
4. **回填**：只写 `approved` 且 `replacement` 非空的行；行号或原文对不上时跳过并报错。

表是唯一输入，代码里零散改的文字视为流程失败；回填后仍要跑上面的三个检查与截图。

## 7 操作

- 每屏一个主按钮（R4）；次要操作用普通按钮；危险操作加二次确认（R3、O）。
- 列表行一个可见动作加一个“更多”菜单（H，见 [interface-review](interface-review.md) 第 8 节）。
- 禁用按钮旁边写原因：`先填同步包文件夹`（R4）。
- 按钮顺序：左取消、右主操作；破坏性操作放最右，用动词写明后果（R3）。

## 8 列表

- 两行结构：第一行身份（类型、版本、状态），第二行元数据（编号、大小、时间）（R1，两行行高 56 到 92px）。
- 一行一个状态标记；当前项同时用文字标出（R1）。
- 表头 12px 灰色、句首大写；数字列右对齐；标识列占三分之一到一半宽度（R1）。
- 分组标题吸顶；超过 20 行折叠并写出总数（H）。
- 行高 44 到 56px（R1，单行中位数 45）；窄窗口改为上下排列（H）。

## 9 状态与进度

- 覆盖五态：空、有数据、加载、错误、禁用（R1）。
- 长任务显示当前步骤与数量（`正在导出 12/40`）；超过 10 秒给剩余时间估计（R2）。
- 进度结果写进状态栏或更新记录（[text-quality](text-quality.md)）。
- 错误写在出错区块内，并给重试按钮（R1）。
- 恢复数据前先列清单与汇总（R5）。

## 10 颜色与可访问性

- 样式用主题变量与 class（O）。
- 颜色用于状态与主操作：成功、警告、错误、当前项（R1，彩色像素约 3%）。
- 正文用 `--text-normal`，辅助文字用 `--text-muted`，对比度不低于 4.5:1（R1、O）。
- 键盘可达，焦点可见；只有图标的按钮加 `aria-label` 或 tooltip（H）。
- 文字用句首大写；状态同时写文字，不只靠颜色（O、R1）。
- 深浅主题各看一次（H）。

## 11 检查表

- [ ] 每屏有一句问题与一个主按钮（主按钮自动检查，问题人工判断）；
- [ ] 最长说明不超过两行（自动）；
- [ ] 横向溢出、竖排文字、被裁掉的按钮均为 0（自动）；
- [ ] 界面正文只出现用户需要的状态（自动查路径与编号，其余人工）；
- [ ] 空、错误、禁用三态都有文案（人工）；
- [ ] 主操作在滚动后仍然可见（自动）；
- [ ] 深浅主题各看一次（人工）。
