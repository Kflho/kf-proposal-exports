# 论文撰写与改稿（LaTeX）

管英文/中文 LaTeX 论文的改稿流程与产物核对：定基线、改稿、核对改动、编译、页数与引用检查。期刊的具体要求（页数、模板、作者简介、评审方式）放项目的 `docs/reference_docs/` 或 `docs/requirement_docs/`，本册只写流程与工具，不存某一家期刊的条文。

## 何时读

- 写论文、按审稿意见改稿、换投稿期刊、补引用；
- 要回答「这一版到底改了什么」；
- 编译报错、页数超限、引用缺失或重复。

## 改稿流程

| 步 | 做什么 | 判据 |
| --- | --- | --- |
| 1 定基线 | 改前把 `.tex` 复制到项目 `dev/`（`论文-改稿前备份-YYYYMMDD.tex`）；有 git 的按分支留底 | 改坏了能退回 |
| 2 改稿 | 只改正文与结构；版式按目标期刊模板 | 每处改动对得上意见条目 |
| 3 核对改动 | `python scripts/tex_diff.py 旧.tex 新.tex --md data/修订.md` | 新增/删除/改写逐条看过，引用键变化无意外 |
| 4 编译 | `pdflatex → bibtex → pdflatex ×2`；日志无 `!` 才算过 | PDF 生成且无未定义引用 |
| 5 数页 | 数 PDF 页数，对照期刊上限（含参考文献、作者简介） | 不超过上限 |
| 6 查引用 | `python scripts/check_citations.py 论文.tex --pdf 论文.pdf`；`.bib` 条目齐全、正文每条引用有讨论 | 0 error，引用编号按首次出现顺序 |
| 7 查格式与文字 | 版式按 `<kf-standard>/references/writing.md`「论文格式」，`chktex 论文.tex` 查语法；`check_tex_source.py` 查源码注释；文字按同一份 writing.md 与 [text-quality](text-quality.md) | 0 error，warning 逐条判断 |

`latexmk` 依赖 perl；本机 perl 缺失时 `latexmk` 起不来，用第 4 步的三条命令。`pdftotext`、`chktex` 随 MiKTeX 提供。

## 核对改动

`tex_diff.py` 按空行切段，公式与图表环境各算一段，注释不参与比较；用段落级比对给出三类清单，并统计段落数、词数（去命令粗算）与引用键变化。报告按 `section / subsection` 分组，逐条给旧文与新文。

```bash
python scripts/tex_diff.py dev/论文-改稿前备份-20261205.tex src/论文.tex --md data/修订.md
python scripts/tex_diff.py 旧.tex 新.tex --json data/修订.json --fail-on-change
```

判读：

1. 段数或词数变化与预期不符，先查是否有整段误删（`删除` 清单里找）。
2. 多段合并成一段时，`改写` 的配对可能错位一格，旧文与新文按内容核对，不按位置。
3. 引用键只减不加，说明补充引用没有写进 `.bib`，或正文没有写 `\cite`。
4. 报告里的行号指新稿起始行，回查用编辑器跳转。

需要可视化的旧新对照 PDF 时用 `latexdiff 旧.tex 新.tex > diff.tex` 再编译；`latexdiff` 同样依赖 perl，缺失时以 `tex_diff.py` 的报告为准。

## 换期刊模板

1. 先找官方模板：IEEE 期刊用 Author Center 的 Template Selector（Transactions/Journals 用 `IEEEtran`）；其他出版商看 Author Guidelines 的 LaTeX 包。
2. 对照一篇该刊已发表论文的版式（首页脚注、作者简介、页眉、图表字号），不只看模板说明；官方清单与实际排版不一致时以实际排版为准。版式判定以 `kf-standard` 的「论文格式」为准，LaTeX 格式修订调 `academic-writing-skill` 的 `latex-paper-en`。
3. 模板与样例放项目 `docs/reference_docs/`，不放进本仓。
4. 换模板后重排一次再数页，页数按编译结果算。

## 引用补充

1. 优先近三年、目标期刊或同领域期刊的论文；每条新引用在正文有引用点与一句讨论，不堆一串键。
2. 元数据用 DOI 到 CrossRef 核对，不凭记忆写卷期页码；核对后在 `.bib` 里补齐 `doi`。
3. 引完重新执行 `bibtex → pdflatex ×2`，再执行 `python scripts/check_citations.py 论文.tex --pdf 论文.pdf`：编号按正文首次出现顺序排、`.aux` 与 `.bbl` 顺序一致、`.bib` 条目齐全；随后用 `tex_diff.py` 看引用键增删。
4. 报告里的 warning（未被引用的 `.bib` 条目、重复题名）逐条判断，废弃条目删掉，重复题名合并。

## 外部能力：academic-writing-skill

库：`bahayonghang/academic-writing-skills`（PolyForm Noncommercial 许可证，学术使用免费，商用需授权）。分工：它管英文论文的格式、语法、逻辑、标题、caption、伪代码、去 AI 味与投稿审计；本仓管流程、改动核对与产物检查。

| 需要什么 | 用哪个 | 入口 |
| --- | --- | --- |
| 英文论文的格式与语法、逻辑、caption、伪代码、参考文献完整性 | `latex-paper-en` | 该 skill 的 `SKILL.md` 与 `scripts/`（`check_format.py` 包 chktex、`check_references.py` 查 `\ref`/`\label`/caption、`verify_bib.py` 校验 `.bib`、`deai_batch.py` 批量去 AI 味） |
| 投稿前审计与修订路线 | `paper-audit` | `python paper-audit/scripts/audit.py 论文.tex --mode gate`（还有 quick-audit、deep-review、re-audit） |
| 中文学位论文（GB/T 7714、thuthesis 等） | `latex-thesis-zh` | 同库 |
| 从本地 `.bib` 检索与生成引用片段 | `bib-search-citation` | 同库 |
| 投稿信与期刊匹配 | `cover-letter` | 同库 |

已装在本机：`C:\Users\kaho1\.dsh\skills\academic-writing-skills`（仓库根有入口 `SKILL.md`，指向 8 个子 skill），`uv 0.13.13` 已装。仓根有 `pyproject.toml` 与 `uv.lock`，运行 `uv run python academic-writing-skills/<name>/scripts/<script>.py`；只用标准库的脚本（如 `check_references.py`）也可以直接用 `python` 跑。

示例：`python academic-writing-skills/latex-paper-en/scripts/check_references.py 论文.tex`。输出多为 P2 提示，逐条判断：双栏论文里正文先引用、图表后出现是正常现象；没有被 `\eqref` 引用的公式编号也无碍。

换机器：clone 到 harness 目录（`~/.dsh/skills`）后按 `kf-resources-management` 的 `<kf-resources>/references/skill-install.md` 写入口 `SKILL.md` 并登记 `skill-list.json`。依赖 Python 3.10+、MiKTeX/TeX Live（`chktex`）；`latexmk` 需要 perl，本机没有；PDF 审计另需 `pdfplumber`。

用法边界：它的建议是 diff 注释（Before/After/Rationale），改稿仍按本仓流程写入文件；它不编造实验与引用，证据不足处标 `PENDING VERIFICATION`。

## 检查清单

- [ ] 编译日志无 `!`，PDF 无未定义引用（`?`）
- [ ] 页数不超过期刊上限（含参考文献与作者简介）
- [ ] 每个图/表有 caption、label，正文有 `\ref`
- [ ] 有 `tex_diff` 报告，新增/删除/改写逐条核对
- [ ] 新引用在正文有讨论，DOI 核对过，引用键增删与预期一致
- [ ] `check_citations.py` 0 error，引用编号按正文首次出现顺序
- [ ] `check_tex_source.py` 0 error，源码里没有给 agent 看的注释
- [ ] 文字检查 0 error（`text_consistency.py --root <项目>`）

## 本文件不覆盖

页片与配图按 [ppt-deck](ppt-deck.md) 与 `<kf-standard>/references/figure-types.md` 处理；Word/PDF 互转与 PDF 批注读写见 `<kf-personal-service>/references/docs-tools.md`；中文论文模板细节以 `latex-thesis-zh` 为准。期刊要求本身不写进本册，放项目要求文档。
