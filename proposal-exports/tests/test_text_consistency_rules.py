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


def scan_text(tmp_path: Path, text: str) -> list[dict]:
    (tmp_path / "doc.md").write_text(f"# 测试\n\n{text}\n", encoding="utf-8")
    return text_consistency.scan(tmp_path)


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


def test_official_jargon_is_not_ai_flavor(tmp_path: Path) -> None:
    """官话是语体问题：赋能、闭环、里程碑、综上所述不在 AI 词表里。"""
    findings = scan_text(
        tmp_path,
        "本方案赋能产业链，形成闭环，具有里程碑意义，综上所述。",
    )
    assert findings == []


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
        assert category in {"words", "colloquial", "patterns"}, entry
        assert entry["phrase"] in BANNED.get(category, []), entry
