---
name: kf-proposal-exports
description: "中文技术申报书/方案/答辩与产品界面的**交付物规范**：①配图（SVG 优先，可导入 PPT 编辑）——三类图版式（总体框架图、技术路线图、研究计划矩阵）、配色与字体令牌、文字与符号规范、指标表述规范、几何自检与一致性自检；②页片（PPT）与报告文字——页计划与 action title、版式令牌、公式 PNG、页片静态自检、口播备注、文字去 AI 味检查；③MATLAB 数据图产物——统一入口 run_visualization、PNG/600 dpi、中英双语路径、标题单行；④产品界面（弹窗、设置页、状态栏、通知）的结构、文案、状态与审查流程——截图基线、度量、闸门；⑤论文（LaTeX）——改稿流程、改动核对（tex_diff）、编译与页数、引用补充、期刊模板对照。触发词：画图, 配图, 申报书配图, 技术路线图, 总体框架图, 检查图片, 文字越界, 做PPT, 做个PPT, 幻灯片, 页片, 汇报PPT, 答辩PPT, 讲解PPT, 把讲稿做成PPT, 页稿成片, 报告文字, 标题像话题, 检查PPT文字, 口播稿, MATLAB 出图, 数据图规范, matlab figure, paper figure, draw diagram, proposal figure, technical roadmap, framework figure, check svg text, slide deck, presentation, pptx, speaker notes, 做或改页片, 套模板, 维护生成器, 评估审美, 写评审理由, 交付前自检, 改界面, 界面乱, 字太多, 读不下去, 不好看, 弹窗, 设置页, 状态栏, 界面截图, 界面审查, UI 审查, 写或改任务书, 项目文档, 大纲, 说明, 写论文, 改论文, 补引用, LaTeX 改稿, 期刊模板, 投稿检查."
metadata:
  version: "2.0.7"
  last_updated: "2026-10-23"
  status: active
  data_access_level: raw
  task_type: open-ended
  related_skills:
    - kf-personal-development
    - taste-skill
    - pptx
    - academic-paper
    - academic-paper-reviewer
---

# Proposal Exports — 中文申报材料：配图 + 页片 + MATLAB 图产物 + 产品界面

流程：结构与文案先定，画完自检，交付目视。跨机协作与开发流程按 `kf-personal-development` 的 `<kf-dev>/references/skill-dev.md`。产品界面按「截图基线 → 度量 → 修改 → 复检」走，规则见 [interface](references/interface.md) 与 [interface-review](references/interface-review.md)。

## 交付物

| 交付物 | 产物 | 规则与检查 |
| --- | --- | --- |
| **配图** | 自包含 SVG（可导入 PPT/WPS 再编辑），或 PNG | `<kf-standard>/references/figure-types.md`（规范）+ `<kf-standard>/scripts/` 的 5 个 SVG 检查脚本（工具） |
| **页片（PPT）** | 可编辑 `.pptx` + 每页口播备注 + 预览 PNG | `references/ppt-deck.md` + `deck_gate.py`（字体/几何/文字/外部审计）、`deck_fonts.py`、`render_pptx_png.py` |
| **文字**（所有写出来的文字） | 页计划、标题序列、正文、代码与界面文字 | 规范：`<kf-standard>/references/writing.md`；入口：`<kf-standard>/scripts/check_text.py`；页片专用检查：`text_check.py` |
| **产品界面**（弹窗 / 设置页 / 状态栏 / 通知） | 结构、状态区、操作区、空态与错误态、界面文案 | 结构：`references/interface.md`；流程：`references/interface-review.md`；语体与用词：`<kf-standard>/references/writing.md`；截图：`templates/ui-review/` |
| **MATLAB 数据图产物** | PNG（论文/报告图），中英双语路径 | `<kf-standard>/references/matlab-figures.md` + `<kf-standard>/assets/matlab/export_figure.m` + 共享库 `matlab-project-utils` |
| **论文（LaTeX）** | 改稿后的 `.tex` + 编译 PDF + 改动核对报告 | `references/paper-writing.md` + `scripts/tex_diff.py` + `scripts/check_citations.py`；版式见 `kf-standard`「论文格式」，格式与语法调外部 `academic-writing-skill` |

## 能力分层

启动只加载常驻；选择性文档按触发条件读。

| 层 | 内容 | 何时加载 |
| --- | --- | --- |
| **常驻** | 本文件：触发、画布与令牌、工作流、规则、脚本表 | 每次会话 |
| **选择性** | `references/`：画图取 `<kf-standard>/references/figure-types.md`；页片取 [ppt-deck](references/ppt-deck.md)；文字取 [text-quality](references/text-quality.md)/[text-norms](references/text-norms.md)；界面取 [interface](references/interface.md)/[interface-review](references/interface-review.md)；外部能力取 [external-deck](references/external-deck.md)；生成器取 [deck-generator](references/deck-generator.md)；模板取 [deck-template](references/deck-template.md)；审美取 [deck-critique](references/deck-critique.md)；目视取 [verification](references/verification.md)；MATLAB 取 `<kf-standard>/references/matlab-figures.md`；论文改稿取 [paper-writing](references/paper-writing.md) | 流程走到那一步 |
| **交付前一次** | `deck_gate.py`（字体 → 静态 → 文字 → 审美 → 外部审计）+ 预览 PNG | 闸门调用 |

> 图片排版调整：先调版式，再调文案；版式定了执行 `<kf-standard>/scripts/check_overlap.py` / `check_symbols.py`，最后目视。
> 画布、设计语言、引擎选型见 `<kf-standard>/references/figure-engine.md`。

## 审美

定令牌前抽三个方向并记录（`design-notes/deck-aesthetics.md`）；交付前执行 `deck_critique.py` 生成 `*_critique.md`（闸门含该步）。规则见 [deck-critique.md](references/deck-critique.md)。

产品界面的审美评审调外部 taste-skill 的 `skills/taste-skill/references/app-screens.md`（23 个真实界面的测量与检查表），本仓只写何时调用、取哪一节，不复制条文；观测与闸门见 [interface-review](references/interface-review.md)。

## 范围外

纯代码/算法实现、纯数据分析交给对应 skill；纯前端框架实现不在本仓，界面的结构、文案、状态与审查在本仓。产物放在哪、项目登记与网盘分层去 `kf-resources-management`；文档排版与格式转换、Word 与 PDF 互转去 `kf-personal-service`。

## 产品界面

弹窗、设置页、状态栏与通知按 [interface](references/interface.md) 的结构与文案规则写；审查按 [interface-review](references/interface-review.md) 的八步流程，截图与度量用 `templates/ui-review/`。语体与用词按 `<kf-standard>/references/writing.md`；界面文字只写当前状态或要求操作。

## 页片与文字工作流

| 步 | 做什么 | 产出 | 卡点 |
| --- | --- | --- | --- |
| 1 页计划 | 每页一句结论作标题；列证据（图/公式/表）与口播 | `deck-plan.md` | 标题写话题 = 返工 |
| 2 定令牌 | 选浅/深色、字号、边距；复制 `assets/deck/gen_deck.js` | `gen_deck.js` 常量段 | 一页一个样 |
| 3 备素材 | 公式使用 `formula_png.py`；图按 kf-standard 的配图流程生成；表用原生表格 | PNG + `sizes.json` | 公式白底、图被拉伸 |
| 4 生成 | `node gen_deck.js` | `.pptx` + 每页 notes | 中文标点孤行、下标写成 `u_r` |
| 5 自检 | `deck_gate.py`（字体 → 静态 → 文字 → **审美评估** → 外部审计）→ `render_pptx_png.py` → 逐页目视 | 报告 + `*_critique.md` + 预览 PNG | 闸门 0 error、critique 无 FAIL |

交付判据：`deck_gate.py` 0 error + 预览逐页看过。长期维护的册子先建生成器，页片改动用 `deck_spec.py --compare` 回灌；有模板时用 `deck_template.py` 抽令牌、套版式。

## 五步工作流（配图）

| 步 | 做什么 | 产出 | 卡点 |
| --- | --- | --- | --- |
| 1 定结构 | 明确这张图回答什么问题（谁支撑谁、先后、谁负责），画出格子再写文字 | 结构说明（版式草图 + 每格写什么） | 结构没定就调字号 = 返工 |
| 2 定文案 | 每格文字先写成纯文本，逐条核对术语、称谓、指标写法 | 文案清单 | 文案进 SVG 后再改，坐标要跟着动 |
| 3 画 | 用 `<kf-standard>/assets/template.svg` 起手；只改文案与坐标 | SVG 文件 | 一处改字号，全列跟着改 |
| 4 机器自检 | 执行 `<kf-standard>/scripts/` 的 render_svg、check_overlap、check_spacing、check_symbols、audit_text | 自检记录 | 必须完成；缺一项按未交付处理 |
| 5 目视验收 | 看渲染图；可疑区域裁切放大再看 | 目视结论 | 按 7px 净距检查 |

图给他人（导师/总体组/评审）看时，第 1 步先把结构发出去确认。

## 规则

19 条配图与页片规则见 [references/rules.md](references/rules.md)；先读它再画/再做页片。三类图版式与连线规范见 `<kf-standard>/references/figure-types.md`。

脚本：

| 阶段 | 脚本 |
| --- | --- |
| 配图 | 工具随规范在 kf-standard：`<kf-standard>/scripts/check_overlap.py`、`check_symbols.py`、`check_connectors.py`、`check_consistency.py`、`check_spacing.py`、`render_svg.py`、`audit_text.py`、`svg_to_pdf.py` |
| 页片 | `scripts/formula_png.py`、`scripts/deck_check.py`、`scripts/text_check.py`、`scripts/deck_fonts.py`、`scripts/deck_gate.py`、`scripts/deck_spec.py`、`scripts/deck_template.py`、`scripts/deck_critique.py`、`scripts/render_pptx_png.py`、`scripts/update_pptx_images.py`、`scripts/fit_pptx_frames.py` |
| 文本 | 总入口在 `<kf-standard>/scripts/check_text.py`；本行是实现脚本，供维护与页片专用检查：`scripts/text_consistency.py`、`scripts/readability_check.py`、`scripts/ui_text_check.py`、`scripts/note_dedup.py` |
| 论文 | `scripts/tex_diff.py`（两版 `.tex` 的段落级改动核对）、`scripts/check_citations.py`（引用与参考文献编号顺序核对）、`scripts/check_tex_source.py`（源码注释核对） |
| 界面 | `templates/ui-review/capture_ui.py`（逐屏截图与度量）、`ui_audit.js`（六类指标）；截图底层调 `kf-personal-service/scripts/ui/cdp.py`；桌面窗口用同目录的 `clicker.py shot` |

## 外部能力调用

数据图 → `scipilot-figure-skill` / `nature-figure`；审计 → `nature-figure` 的 audit 脚本；原生 PPT/AI → `svg-native-pptx`；页片 → `nature-paper2ppt` / `academic-ppt`。论文的格式、语法、逻辑与投稿审计 → `academic-writing-skill` 的 `latex-paper-en` / `paper-audit`，分工与命令见 [paper-writing](references/paper-writing.md)。命令与判读见 [external-calls.md](references/external-calls.md)、[external-deck.md](references/external-deck.md)。

## 文字严谨性

专有名词、概念、指标口径先按 `kf-personal-development` 的前期调研核对权威来源再落笔；调研发现在 `docs/reference_docs/` 留档，用户笔记只放结论。术语按权威来源命名，网络口语不作为定义。

词表与复查：`assets/text/banned.json` 是 `text_check.py` 与 `text_consistency.py` 共享的词表，只收 AI 味与口语行话；官话与行业词按情景与语体判断（见 [text-quality.md](references/text-quality.md)「语言风格与情景匹配」）。新表达写入词表、补测试、记 `assets/text/review-log.json`。

## 阶段路由

| 触发 | 先读 | 产物 |
| --- | --- | --- |
| 画申报结构图 / 框架 / 路线 / 计划矩阵 | `<kf-standard>/references/figure-types.md` + `<kf-standard>/references/figure-engine.md` | SVG + 5 个几何/记法检查 |
| 做或改页片、套模板、维护生成器 | [ppt-deck](references/ppt-deck.md) / [deck-template](references/deck-template.md) / [deck-generator](references/deck-generator.md) | pptx + `deck_gate` |
| 评估审美、写评审理由 | [deck-critique](references/deck-critique.md) | `*_critique.md` |
| 改界面、界面乱/字太多/读不下去/没美感 | [interface-review](references/interface-review.md) + [interface](references/interface.md)；审美取外部 taste-skill 的 `app-screens.md` | `before/`、`after/` 截图 + `report.md` + 闸门 |
| 只改界面文案（弹窗/设置页/状态栏） | [text-quality](references/text-quality.md)「用户交互文字」+ [interface](references/interface.md) 第 5 节 | 文案清单 + 文本检查 0 error |
| 写申报书 / 方案 / 报告文字 | [project-content](references/project-content.md) + [text-quality](references/text-quality.md) + [text-norms](references/text-norms.md) | 段落 |
| 写论文、按审稿意见改稿、换期刊模板、补引用、核对引用编号、核对这一版改了什么 | [paper-writing](references/paper-writing.md) | 改稿后的 `.tex` + 编译 PDF + `tex_diff` 与 `check_citations` 报告 |
| 写或改任务书 / 项目文档 / 大纲 / 说明 | [text-quality](references/text-quality.md)「语言风格检查」 | 文档 |
| 交付前自检 | [verification](references/verification.md) + [quality](references/quality.md) + [quick-start](references/quick-start.md) | 打勾清单 |
| 外部能力（数据图/审计/原生 PPT） | [external-calls](references/external-calls.md) + [external-deck](references/external-deck.md) | 调用 |

参考：规范见 `<kf-standard>/references/` 的 figure-types、design-tokens、style-tokens、indicator-wording、graphviz-usage；本仓另有 [case-notes](references/case-notes.md)；设计取舍记录在 [design-notes/](references/design-notes/)。
