# -*- coding: utf-8 -*-
"""共享词表接进每轮检查：新表达必须能被抓到，官话不能误报成 AI 味。

词表在 ``assets/text/banned.json``，``text_check.py`` 与 ``text_consistency.py``
读同一份；本用例只验证后者（``check_all.py --project`` 每轮会跑它）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import text_consistency  # noqa: E402

BANNED = json.loads(
    (ROOT / "assets" / "text" / "banned.json").read_text(encoding="utf-8-sig")
)
REVIEW_LOG = json.loads(
    (ROOT / "assets" / "text" / "review-log.json").read_text(encoding="utf-8-sig")
)

# 2026-11-24 课程报告 4.2 人工复查抓到的通用表达
NEW_PHRASES = [
    ("写成了什么", "words", "error"),
    ("各有什么事实", "words", "error"),
    ("另有交代", "colloquial", "warning"),
    ("接得上", "colloquial", "warning"),
    ("出现实质调整", "colloquial", "warning"),
    ("新的尺度", "colloquial", "warning"),
    ("所获证据", "colloquial", "warning"),
    ("旁证意义", "colloquial", "warning"),
    # 2026-12 obsidian-note-tidy 修 bug 时人工复查抓到的通用表达
    ("挤在", "colloquial", "warning"),
    ("拆行", "colloquial", "warning"),
    ("说不上", "colloquial", "warning"),
    # 2026-12 obsidian-note-tidy 整理粘贴自动修复说明时人工复查抓到的通用表达
    ("收拾", "colloquial", "warning"),
    ("观望", "colloquial", "warning"),
    ("抢走", "colloquial", "warning"),
    ("剥掉", "colloquial", "warning"),
    ("只认", "colloquial", "warning"),
    ("认不出", "colloquial", "warning"),
    ("看一眼", "colloquial", "warning"),
    ("贴出来", "colloquial", "warning"),
    ("贴得进去", "colloquial", "warning"),
    ("毛病", "colloquial", "warning"),
    ("撞名", "colloquial", "warning"),
    ("总寿命", "colloquial", "warning"),
    ("各认各的", "colloquial", "warning"),
    ("留一笔", "colloquial", "warning"),
    ("名字不撞", "colloquial", "warning"),
    ("孤儿", "colloquial", "warning"),
    # 2026-12 补记：路径比喻、拟人动作与填充词
    ("那条路", "colloquial", "warning"),
    ("这条路", "colloquial", "warning"),
    ("拦掉", "colloquial", "warning"),
    ("摘掉", "colloquial", "warning"),
    ("攒下", "colloquial", "warning"),
    ("在用它", "colloquial", "warning"),
    ("一样东西", "colloquial", "warning"),
    ("抠", "colloquial", "warning"),
    ("掰", "colloquial", "warning"),
    ("半截", "colloquial", "warning"),
    ("背锅", "colloquial", "warning"),
    ("甩锅", "colloquial", "warning"),
    ("说白了", "colloquial", "warning"),
    ("基本上", "colloquial", "warning"),
    ("其实", "colloquial", "warning"),
    ("压过", "colloquial", "warning"),
    ("样子", "colloquial", "warning"),
    ("在那里跑", "colloquial", "warning"),
    ("跑在", "colloquial", "warning"),
]

# 与结论无关的否定式旁白：只报 warning，必要的范围限制仍由人工判断
NEGATION_SAMPLES = [
    "纲要不能当作建议原文引用。",
    "纲要并非对建议的复述。",
    "这一点和调研报告结论没有任何关系。",
    "这并不意味着结论已经成立。",
    "不能据此判断单个项目的债务压力。",
    "定位经历了一个变化过程。",
]

# 把规则写成祈使否定：改成正面陈述，写清谁在什么条件下做什么
IMPERATIVE_SAMPLES = [
    "别把临时文件留在临时目录里。",
    "不要让插件加载阶段去读磁盘。",
    "不许把脚本内容拆成两份。",
    "切勿把剪贴板写成半份内容。",
    "导出前别把默认值写进用户设置。",
]

# 正常词形与疑问句不按祈使否定误报
IMPERATIVE_FALSE_POSITIVES = [
    "分别把两张图改名，再把链接对齐。",
    "识别出来之后就把链接换掉。",
    "要不要把这条消息删掉？",
    "特别用心的排版。",
    "类别区分清楚。",
]

# 工程口语动词：同一动作有书面语说法时按词表报 warning
REGISTER_SAMPLES = [
    "截图走 CDP 接口，不截桌面。",
    "把结果进 git 提交。",
    "改完跑一次检查。",
    "把路径拷过去。",
    "把配置填进设置里。",
]

# 普通动词与名词：不按工程口语误报
REGISTER_FALSE_POSITIVES = [
    "走进房间，沿着走廊推进。",
    "搬运设备需要登记。",
    "补充说明写在附录。",
]

# 省略主语的压缩句：补上谁做什么
COMPRESSED_SAMPLES = [
    "度量只做六类。",
    "流程只做三步。",
]

# 不当动宾搭配：动词与宾语按常见说法组合
COLLOCATION_SAMPLES = [
    "我们立一套规则来约束导出。",
    "先立一套规范再动手。",
]


def scan_text(tmp_path: Path, text: str, register: str = "technical") -> list[dict]:
    (tmp_path / "doc.md").write_text(f"# 测试\n\n{text}\n", encoding="utf-8")
    return text_consistency.scan(tmp_path, register=register)


def test_new_phrases_are_in_shared_list() -> None:
    for phrase, category, _severity in NEW_PHRASES:
        assert phrase in BANNED[category], (phrase, category)


def test_new_phrases_are_reported(tmp_path: Path) -> None:
    for phrase, _category, severity in NEW_PHRASES:
        findings = scan_text(tmp_path, f"这一句使用{phrase}。")
        hits = [item for item in findings if phrase in item["text"]]
        assert hits, (phrase, findings)
        assert any(item["severity"] == severity for item in hits), (phrase, hits)


def test_negation_samples_are_warnings(tmp_path: Path) -> None:
    for sample in NEGATION_SAMPLES:
        findings = scan_text(tmp_path, sample)
        assert any(item["rule"] == "BANNED-AI" for item in findings), (sample, findings)
        assert all(item["severity"] == "warning" for item in findings
                   if item["rule"] == "BANNED-AI"), (sample, findings)


def test_imperative_negatives_are_warnings(tmp_path: Path) -> None:
    for sample in IMPERATIVE_SAMPLES:
        findings = scan_text(tmp_path, sample)
        hits = [item for item in findings if item["rule"] == "BANNED-AI"]
        assert hits, (sample, findings)
        assert all(item["severity"] == "warning" for item in hits), (sample, hits)


def test_imperative_false_positives_are_not_reported(tmp_path: Path) -> None:
    for sample in IMPERATIVE_FALSE_POSITIVES:
        findings = scan_text(tmp_path, sample)
        assert not [item for item in findings if item["rule"] == "BANNED-AI"], (sample, findings)


# 合成词里的字不单独报：认作 在「确认作者」里不是口语；闭环 在「闭环控制」里是控制术语
ALLOW_CONTEXT_SAMPLES = [
    ("确认作者顺序与通讯作者。", "认作", False),
    ("样本被认作异常。", "认作", True),
    ("网络入侵、执行器操纵与闭环控制不在范围内。", "闭环", False),
    ("本方案形成闭环，落地见效。", "闭环", True),
]


def test_allow_context_suppresses_compound(tmp_path: Path) -> None:
    for sample, word, expected in ALLOW_CONTEXT_SAMPLES:
        findings = scan_text(tmp_path, sample)
        hits = [item for item in findings if word in item["text"]]
        assert bool(hits) == expected, (sample, findings)


def test_official_jargon_is_register_scoped(tmp_path: Path) -> None:
    """官话不是 AI 味：技术文档按官话报，公文语体不报。"""
    technical = scan_text(tmp_path, "本方案赋能产业链，形成闭环，具有里程碑意义。")
    assert any(item["rule"] == "BANNED-OFFICIALESE" for item in technical), technical
    official = scan_text(tmp_path, "本方案赋能产业链，形成闭环，具有里程碑意义。", "official")
    assert official == []


def test_boilerplate_is_register_scoped(tmp_path: Path) -> None:
    technical = scan_text(tmp_path, "随着技术的发展，导出流程已经稳定。")
    assert any(item["rule"] == "BANNED-BOILERPLATE" for item in technical), technical
    official = scan_text(tmp_path, "随着技术的发展，导出流程已经稳定。", "official")
    assert official == []


def test_technical_filler_is_reported(tmp_path: Path) -> None:
    findings = scan_text(tmp_path, "综上所述，这项改动值得注意。")
    assert any(item["rule"] == "BANNED-AI" for item in findings), findings


def test_academic_register_allows_transitional_phrases(tmp_path: Path) -> None:
    findings = scan_text(
        tmp_path,
        "综上所述，值得注意的是，在一定程度上，这一结论仍受样本限制。",
        "academic",
    )
    assert not [item for item in findings if item["rule"] == "BANNED-AI"], findings


def test_universal_rule_applies_in_every_register(tmp_path: Path) -> None:
    for register in ("technical", "academic", "official", "marketing"):
        findings = scan_text(tmp_path, "我们先立一套规则。", register)
        assert any(item["rule"] == "BANNED-AI" for item in findings), (register, findings)


def test_register_switch_does_not_leak(tmp_path: Path) -> None:
    assert scan_text(tmp_path, "综上所述。", "technical")
    assert scan_text(tmp_path, "综上所述。", "academic") == []
    assert scan_text(tmp_path, "综上所述。", "technical")


def test_register_samples_are_warnings(tmp_path: Path) -> None:
    for sample in REGISTER_SAMPLES:
        findings = scan_text(tmp_path, sample)
        hits = [item for item in findings if item["rule"] == "REGISTER"]
        assert hits, (sample, findings)
        assert all(item["severity"] == "warning" for item in hits), (sample, hits)


def test_register_false_positives_are_not_reported(tmp_path: Path) -> None:
    for sample in REGISTER_FALSE_POSITIVES:
        findings = scan_text(tmp_path, sample)
        assert not [item for item in findings if item["rule"] == "REGISTER"], (sample, findings)


def test_register_with_code_identifier_is_warning(tmp_path: Path) -> None:
    """行内代码在扫描前会被替换掉：动词后面跟代码标识符时仍要报出来。"""
    findings = scan_text(tmp_path, "粘贴时走 `plainContentOptions` 这条设置。")
    hits = [item for item in findings if item["rule"] == "REGISTER-CODE"]
    assert hits, findings
    assert all(item["severity"] == "warning" for item in hits), hits


def test_register_with_code_identifier_keeps_plain_prose(tmp_path: Path) -> None:
    findings = scan_text(tmp_path, "推进 `档案馆` 的数字化，改进 `检索` 流程。")
    hits = [item for item in findings if item["rule"] == "REGISTER-CODE"]
    assert not hits, findings


def test_compressed_subjectless_sentences_are_warnings(tmp_path: Path) -> None:
    for sample in COMPRESSED_SAMPLES:
        findings = scan_text(tmp_path, sample)
        assert any(item["rule"] == "BANNED-AI" for item in findings), (sample, findings)


def test_improper_collocations_are_warnings(tmp_path: Path) -> None:
    for sample in COLLOCATION_SAMPLES:
        findings = scan_text(tmp_path, sample)
        assert any(item["rule"] == "BANNED-AI" for item in findings), (sample, findings)


def test_clean_text_is_not_flagged(tmp_path: Path) -> None:
    findings = scan_text(tmp_path, "官方文本对共建的定位有变化，评价标准也随之调整。")
    assert findings == []


def test_review_log_entries_are_effective(tmp_path: Path) -> None:
    for entry in REVIEW_LOG["entries"]:
        category = entry["category"]
        if category == "ai_patterns":
            sample = entry.get("sample") or entry["phrase"]
            findings = scan_text(tmp_path, sample)
            assert any(item["rule"] == "BANNED-AI" for item in findings), entry
            continue
        assert category in {"words", "colloquial", "patterns", "ai_filler", "officialese", "boilerplate"}, entry
        assert entry["phrase"] in BANNED.get(category, []), entry
