# -*- coding: utf-8 -*-
"""可读性检查的行为测试：判据来自 references/text-quality.md「可读性」。

守的是这几类「离开上下文就读不懂」的写法：
- R1 指代开头（它 / 这个 / 该 / 上面…）；
- R2 方位词指界面（顶部 / 这一行 / 记录里…）；
- R3 引号里的口语标签当名字（「我现在」）；
- R4 名词化堆叠（写着…的编号）；
- 测试用例名与 Markdown 标题也要扫（读者一样需要读懂）。
"""
from __future__ import annotations

from pathlib import Path

import readability_check as rc


def write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def scan(root: Path, tests: Path | None = None, allow: list[str] | None = None):
    config = {"allow": allow or [], "glossary": ""}
    return rc.scan(root, tests, config)


def test_deictic_opener_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "src/ui.ts", "new Notice('它还没有上报状态');\n")
    findings, _ = scan(tmp_path)
    assert any(item["rule"] == "R1" for item in findings)


def test_position_word_in_heading_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "README.md", "# 记录顶部写着编号\n\n正文。\n")
    findings, _ = scan(tmp_path)
    assert any(item["rule"] == "R2" and item["where"] == "标题" for item in findings)


def test_quoted_colloquial_label_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "src/ui.ts", "new Notice('记录写着「我现在」的编号');\n")
    findings, _ = scan(tmp_path)
    assert any(item["rule"] == "R3" for item in findings)


def test_nominal_chain_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "src/ui.ts", "new Notice('窗口显示本机的编号。');\n")
    findings, _ = scan(tmp_path)
    assert any(item["rule"] == "R4" for item in findings)


def test_vague_question_pronoun_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "src/ui.ts", "new Notice('预览这次会导出什么');\n")
    findings, _ = scan(tmp_path)
    assert any(item["rule"] == "R19" for item in findings)


def test_incomplete_causative_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "src/ui.ts", "new Notice('让其他电脑与本电脑一致');\n")
    findings, _ = scan(tmp_path)
    assert any(item["rule"] == "R20" for item in findings)


def test_repeated_object_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "src/ui.ts", "new Notice('给现在的完整备份导出一份完整备份');\n")
    findings, _ = scan(tmp_path)
    assert any(item["rule"] == "R21" for item in findings)


def test_test_case_names_are_scanned(tmp_path: Path) -> None:
    tests = tmp_path / "tests"
    write(tests, "a.test.ts", "check('它要送到的那份指纹', 1);\n")
    findings, _ = scan(tmp_path, tests)
    assert any(item["where"] == "测试名" and item["rule"] == "R1" for item in findings)


def test_allow_list_suppresses_term(tmp_path: Path) -> None:
    write(tmp_path, "src/ui.ts", "new Notice('它还没有上报状态');\n")
    findings, _ = scan(tmp_path, allow=["它"])
    assert findings == []


def test_glossary_suppresses_term_count(tmp_path: Path) -> None:
    write(tmp_path, "docs/reference_docs/术语表.md", "完整副本：整个仓库的一份快照。\n")
    write(tmp_path, "src/ui.ts", "new Notice('已导出一份完整副本。');\n")
    _, terms = scan(tmp_path)
    assert "完整副本" not in terms
    assert "留包" not in terms  # 没出现的词也不该被统计


def test_clean_text_has_no_finding(tmp_path: Path) -> None:
    write(tmp_path, "src/ui.ts", "new Notice('已导出一份完整副本，需要手动复制给对方。');\n")
    findings, _ = scan(tmp_path)
    assert findings == []


def test_missing_root_exits_2(tmp_path: Path) -> None:
    assert rc.main(["--root", str(tmp_path / "nope")]) == 2


def test_metaphor_verb_in_comment_is_warning(tmp_path: Path) -> None:
    write(tmp_path, "src/a.ts", "// 测试守着这条规则。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    hit = next(item for item in findings if item["rule"] == "R7")
    assert hit["where"] == "注释"
    assert hit["severity"] == "warning"


def test_metaphor_verb_in_test_name_is_error(tmp_path: Path) -> None:
    tests = tmp_path / "tests"
    write(tests, "a.test.ts", "check('它守着这条规则', 1);\n")
    findings, _ = rc.scan(tmp_path, tests, {"allow": [], "glossary": ""})
    hit = next(item for item in findings if item["rule"] == "R7")
    assert hit["severity"] == "error"


def test_compressed_pair_phrase_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "src/a.ts", "// 只写在测什么、守在哪。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    assert any(item["rule"] == "R8" for item in findings)


def test_leading_reference_in_comment_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "src/a.ts", "new Notice('这里说明原因。');\n")
    findings, _ = scan(tmp_path)
    assert any(item["rule"] == "R9" for item in findings)


def test_rhetorical_question_in_comment_is_reported(tmp_path: Path) -> None:
    # data note 语言风格规范 1.2：不要使用设问；注释里只报 warning
    write(tmp_path, "src/a.ts", "// 怎么倒推：拿目标版本把点名的路径换回去。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    hit = next(item for item in findings if item["rule"] == "R25")
    assert hit["where"] == "注释"
    assert hit["severity"] == "warning"


def test_rhetorical_question_in_notice_is_error(tmp_path: Path) -> None:
    write(tmp_path, "src/a.ts", "new Notice('为什么失败：远程地址为空。');\n")
    findings, _ = scan(tmp_path)
    hit = next(item for item in findings if item["rule"] == "R25")
    assert hit["severity"] == "error"


def test_fake_contrast_is_reported(tmp_path: Path) -> None:
    # data note 语言风格规范 1.3：不要用无意义的「不是…而是…」
    write(tmp_path, "src/a.ts", "// 这样做的原因不是同步没跑，而是包的起点不对。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    assert any(item["rule"] == "R26" for item in findings)


def test_plain_statement_is_not_reported(tmp_path: Path) -> None:
    write(tmp_path, "src/a.ts", "// 倒推方法：拿目标版本把点名的路径换回去。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    assert not any(item["rule"] in {"R25", "R26"} for item in findings)


def test_heading_repeated_by_first_paragraph(tmp_path: Path) -> None:
    write(tmp_path, "README.md", "## 完整备份是基准\n\n完整备份是基准，更新包不改变它。\n")
    findings, _ = scan(tmp_path)
    assert any(item["rule"] == "R10" for item in findings)


def test_setting_description_echo_is_error(tmp_path: Path) -> None:
    write(tmp_path, "src/settings.ts", "name: '显示用户名',\n\t\t\t\t\tdesc: '聊天记录显示用户名。',\n")
    findings, _ = scan(tmp_path)
    hit = next(item for item in findings if item["rule"] == "R11")
    assert hit["severity"] == "error"


def test_clean_setting_is_not_reported(tmp_path: Path) -> None:
    write(tmp_path, "src/settings.ts", "name: '保留签名',\n\t\t\t\t\tdesc: '默认关闭；开启后保留楼中楼的签名。',\n")
    findings, _ = scan(tmp_path)
    assert not any(item["rule"] == "R11" for item in findings)


def test_setting_without_description_is_allowed(tmp_path: Path) -> None:
    write(tmp_path, "src/settings.ts", "name: '显示用户名',\n\t\t\t\t\tcontrol: { type: 'toggle' },\n")
    findings, _ = scan(tmp_path)
    assert not any(item["rule"] == "R11" for item in findings)


def test_bare_demonstrative_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "src/a.ts", "new Notice('只排版刚粘贴的那一段。');\n")
    findings, _ = scan(tmp_path)
    assert any(item["rule"] == "R12" for item in findings)


def test_elliptical_predicate_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "src/a.ts", "new Notice('原图不留。');\n")
    findings, _ = scan(tmp_path)
    assert any(item["rule"] == "R13" for item in findings)


def test_glossary_alias_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "readability.json", '{"glossary": "术语表.md", "allow": []}')
    write(
        tmp_path,
        "术语表.md",
        "| 概念 | 唯一叫法 | 禁用别名 | 定义 |\n| --- | --- | --- | --- |\n"
        "| 搬运文件 | **同步包** | 留包、包 | 一个文件 |\n"
        "| 镜像 | **镜像** | —（技术词，保留） | 覆盖 |\n",
    )
    write(tmp_path, "src/a.ts", "new Notice('留包失败。');\n")
    findings, _ = rc.scan(tmp_path, None, rc.load_config(tmp_path))
    hit = next(item for item in findings if item["rule"] == "R14")
    assert hit["matched"] == "留包"
    assert "同步包" in hit["advice"]


def test_glossary_file_itself_is_not_flagged(tmp_path: Path) -> None:
    write(tmp_path, "readability.json", '{"glossary": "术语表.md", "allow": []}')
    write(
        tmp_path,
        "术语表.md",
        "| 概念 | 唯一叫法 | 禁用别名 | 定义 |\n| --- | --- | --- | --- |\n"
        "| 搬运文件 | **同步包** | 留包、包 | 一个文件 |\n"
        "| 镜像 | **镜像** | —（技术词，保留） | 覆盖 |\n",
    )
    findings, _ = rc.scan(tmp_path, None, rc.load_config(tmp_path))
    assert not any(item["rule"] == "R14" for item in findings)


def test_reworded_setting_echo_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "src/settings.ts", "name: '整理时转换图片格式',\n\t\t\t\t\tdesc: '整理图片时转换格式。',\n")
    findings, _ = scan(tmp_path)
    assert any(item["rule"] == "R11" for item in findings)


def test_docs_body_scan_is_optional(tmp_path: Path) -> None:
    write(tmp_path, "README.md", "# 标题\n\n只排版刚粘贴的那一段。\n")
    config = {"allow": [], "glossary": "", "skip": []}
    assert not any(item["rule"] == "R12" for item in rc.scan(tmp_path, None, config)[0])
    findings, _ = rc.scan(tmp_path, None, config, docs=True)
    hit = next(item for item in findings if item["rule"] == "R12")
    assert hit["where"] == "文档"
    assert hit["severity"] == "warning"


def test_readme_dev_content_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "README.md", "# 标题\n\nInternal: test/a.test.ts 用户实测通过。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": "", "skip": []}, docs=True)
    assert any(item["rule"] == "R15" for item in findings)

def test_doc_repo_path_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "docs/reference_docs/材料.md", "# 材料\n\n原文放在 docs/reference_docs/references/ 下。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": "", "skip": []}, docs=True)
    hit = next(item for item in findings if item["rule"] == "R17")
    assert hit["severity"] == "warning"
    assert hit["where"] == "文档"


def test_readme_repo_path_is_not_flagged(tmp_path: Path) -> None:
    write(tmp_path, "README.md", "# 项目\n\n材料放在 docs/reference_docs/references/ 下。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": "", "skip": []}, docs=True)
    assert not any(item["rule"] == "R17" for item in findings)

def test_same_paragraph_across_files_is_reported(tmp_path: Path) -> None:
    body = "本节说明三类材料的用法，文献原文摘原文标出处，政策文本逐条比对表述差异，公开案例给四重意蕴做佐证，其余从略。"
    write(tmp_path, "docs/reference_docs/大纲.md", "# 大纲\n\n" + body + "\n")
    write(tmp_path, "docs/reference_docs/术语表.md", "# 术语表\n\n" + body + "\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": "", "skip": []}, docs=True)
    hits = [item for item in findings if item["rule"] == "R18"]
    assert hits and hits[0]["severity"] == "warning"


def test_short_or_repeated_inside_one_file_is_not_reported(tmp_path: Path) -> None:
    body = "本节说明三类材料的用法，文献原文摘原文标出处，政策文本逐条比对表述差异，公开案例给四重意蕴做佐证。"
    write(tmp_path, "a.md", "# 甲\n\n" + body + "\n\n" + body + "\n")
    write(tmp_path, "b.md", "# 乙\n\n短句。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": "", "skip": []}, docs=True)
    assert not any(item["rule"] == "R18" for item in findings)


def test_inline_code_is_not_scanned(tmp_path: Path) -> None:
    """规则文档把被禁用的写法放进反引号举例，这不是正文用法。"""
    write(tmp_path, "README.md", "# 规则\n\n不写比喻动词：`守`、`兜底`。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": "", "skip": []}, docs=True)
    assert not any(item["rule"] == "R7" for item in findings)


def test_fenced_code_is_not_scanned(tmp_path: Path) -> None:
    write(tmp_path, "README.md", "# 规则\n\n```\n守 / 兜底 / 塞进\n```\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": "", "skip": []}, docs=True)
    assert not any(item["rule"] == "R7" for item in findings)


def test_plain_prose_is_still_scanned(tmp_path: Path) -> None:
    write(tmp_path, "README.md", "# 规则\n\n这份文档守着旧写法。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": "", "skip": []}, docs=True)
    assert any(item["rule"] == "R7" for item in findings)


def test_vendored_dirs_are_skipped(tmp_path: Path) -> None:
    """模型、虚拟环境、第三方包里的 README 不是本项目文档。"""
    write(tmp_path, ".venv-qwen/README.md", "# 环境\n\n守 兜底\n")
    write(tmp_path, "models/Qwen3-ASR/README.md", "# 模型\n\n守 兜底\n")
    write(tmp_path, "site-packages/pkg/README.md", "# 包\n\n守 兜底\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": "", "skip": []}, docs=True)
    assert findings == []


def test_personified_state_is_reported(tmp_path: Path) -> None:
    # 拟人化：状态「自己走」、包「被吞」这类写法由 R27 拦
    write(tmp_path, "src/a.ts", "// 状态会自己往前走，等一下再读。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    assert any(item["rule"] == "R27" for item in findings)


def test_rhetoric_in_serious_text_is_reported(tmp_path: Path) -> None:
    # 严肃语体不用修辞：明喻与夸张由 R28 拦
    write(tmp_path, "src/a.ts", "new Notice('这一步简直是黑箱，瞬间就完成了。');\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""})
    assert any(item["rule"] == "R28" for item in findings)


def test_new_metaphor_combination_is_reported(tmp_path: Path) -> None:
    # 词表追不上的新组合（摘出 / 顶穿）由 R29 拦
    write(tmp_path, "src/a.ts", "// 把旧登记摘出来，再把新名字顶穿。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    assert any(item["rule"] == "R29" for item in findings)


def test_common_phrases_are_not_rhetoric(tmp_path: Path) -> None:
    # 反例：走进房间、这一次粘贴、文件不改变都不该报
    write(tmp_path, "src/a.ts", "// 走进房间；这一次粘贴；文件不改变。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    assert not any(item["rule"] in {"R12", "R13", "R29"} for item in findings)


def test_real_rhetorical_question_is_reported(tmp_path: Path) -> None:
    # 实例：obsidian-note-tidy 的 src/ui/image-menu.ts 原句
    write(tmp_path, "src/a.ts", "// 这次右键点在哪？三种作用域各自判断：\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    assert any(item["rule"] == "R25" for item in findings)


def test_real_question_after_colon_is_reported(tmp_path: Path) -> None:
    # 实例：obsidian-locally-save 的 src/bundle/apply.ts 原句
    write(
        tmp_path,
        "src/a.ts",
        "// **做完之后逐条核对**：计划里说要到位的东西真到位了吗？\n",
    )
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    assert any(item["rule"] == "R32" for item in findings)


def test_fixed_sentences_are_not_reported(tmp_path: Path) -> None:
    # 反例：改写后的真实句子
    write(tmp_path, "src/a.ts", "// 按右键位置判断作用域，三种情况分别处理：\n")
    write(tmp_path, "src/b.ts", "// **做完之后逐条核对**：逐项确认计划要求到位的项目。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    assert not any(item["rule"] in {"R25", "R32"} for item in findings)


def test_personified_recognition_is_reported(tmp_path: Path) -> None:
    # 实例：obsidian-locally-save 的 src/bundle/export.ts 原句「按文件名的 copyId 认人」
    write(tmp_path, "src/a.ts", "// 只看 X，按文件名的 copyId 认人。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    assert any(item["rule"] == "R33" for item in findings)


def test_standard_recognition_words_are_not_reported(tmp_path: Path) -> None:
    # 反例：认为 / 确认 / 默认 / 认证 / 辨认 是标准词
    write(tmp_path, "src/a.ts", "// 默认开启；确认认证成功；辨认出格式。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    assert not any(item["rule"] == "R33" for item in findings)


def test_ai_collect_verb_is_reported(tmp_path: Path) -> None:
    # 实例：obsidian-note-tidy 的 src/tasks.ts 原句「外部图片收进仓库」
    write(tmp_path, "src/a.ts", "// 本文件内的外部图片收进仓库，再整篇排版。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    assert any(item["rule"] == "R34" for item in findings)


def test_standard_collect_words_are_not_reported(tmp_path: Path) -> None:
    # 反例：回收站 / 收窄 / 收集 / 收到 是标准词
    write(tmp_path, "src/a.ts", "// 移入回收站；收窄类型；收集字段；收到回执。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    assert not any(item["rule"] == "R34" for item in findings)


def test_verb_family_metaphors_are_reported(tmp_path: Path) -> None:
    # 实例：obsidian-note-tidy 与 obsidian-locally-save 里实际出现过的写法
    write(tmp_path, "src/a.ts", "// 用户内容走旁边的数据文件；写入时撞在一起；老号会一直挂着。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    assert any(item["rule"] == "R7" for item in findings)


def test_standard_verb_uses_are_not_reported(tmp_path: Path) -> None:
    # 反例：段落、回收站、哈希碰撞、挂载、保守处理都是标准用法
    write(tmp_path, "src/a.ts", "// 段落重排；移入回收站；哈希碰撞；组件挂载；保守处理。\n")
    findings, _ = rc.scan(tmp_path, None, {"allow": [], "glossary": ""}, comments=True)
    assert not any(item["rule"] == "R7" for item in findings)
