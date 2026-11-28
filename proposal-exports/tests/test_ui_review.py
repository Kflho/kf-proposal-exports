# -*- coding: utf-8 -*-
"""界面审查模板的自检：清单能解析、度量能判、报告能生成。

不连接 CDP，也不打开界面；真实截图由项目侧的 capture_ui.py 运行，属于人工验收。
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "templates" / "ui-review"

spec = importlib.util.spec_from_file_location("kf_capture_ui", TEMPLATE / "capture_ui.py")
capture_ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture_ui)


def audit(**overrides) -> dict:
    base = {
        "container": {"width": 880},
        "text": {"length": 320, "longestLines": 2, "duplicates": []},
        "actions": {"buttons": 3, "primary": 1, "primaryVisible": True,
                    "ariaLabelMissing": 0, "maxButtonsInRow": 1},
        "layout": {"overflowCount": 0, "clippedCount": 0},
        "content": {"absolutePaths": 0, "hexIds": 0},
        "font": {"min": 12, "count": 3},
    }
    for path, value in overrides.items():
        section, key = path.split(".")
        base[section][key] = value
    return base


def test_screens_manifest_is_valid() -> None:
    screens = json.loads((TEMPLATE / "screens.json").read_text(encoding="utf-8-sig"))
    assert screens, "界面清单不能为空"
    names = [item["name"] for item in screens]
    assert len(names) == len(set(names)), names
    for item in screens:
        assert item["name"] and item["select"], item


def test_value_of_reads_nested_fields() -> None:
    assert capture_ui.value_of({"a": {"b": 2}}, "a.b") == 2
    assert capture_ui.value_of({"a": {}}, "a.b") is None


def test_gate_accepts_a_clean_screen() -> None:
    result = {"name": "export", "audit": audit(), "allow": []}
    assert capture_ui.violations_of(result) == []


def test_gate_reports_long_text_and_overflow() -> None:
    result = {
        "name": "apply",
        "audit": audit(**{"text.longestLines": 4, "layout.overflowCount": 2}),
        "allow": [],
    }
    problems = capture_ui.violations_of(result)
    assert any("text.longestLines" in item for item in problems), problems
    assert any("layout.overflowCount" in item for item in problems), problems


def test_gate_reports_missing_icon_names_and_hidden_primary() -> None:
    result = {
        "name": "manage",
        "audit": audit(**{"actions.ariaLabelMissing": 2, "actions.primaryVisible": False}),
        "allow": [],
    }
    problems = capture_ui.violations_of(result)
    assert any("ariaLabelMissing" in item for item in problems), problems
    assert any("primaryVisible" in item for item in problems), problems


def test_allow_skips_a_gate() -> None:
    result = {
        "name": "help",
        "audit": audit(**{"text.longestLines": 8}),
        "allow": ["text.longestLines"],
    }
    assert capture_ui.violations_of(result) == []


def test_markdown_contains_rows_and_violations() -> None:
    result = {
        "name": "manage",
        "audit": audit(**{"content.hexIds": 1}),
        "allow": [],
    }
    text = capture_ui.markdown([result], None)
    assert "| manage |" in text
    assert "content.hexIds" in text


def test_audit_script_exposes_the_six_groups() -> None:
    source = (TEMPLATE / "ui_audit.js").read_text(encoding="utf-8")
    for key in ("container", "text", "actions", "layout", "content", "font"):
        assert f"{key}:" in source, key
    for key in ("longestLines", "maxButtonsInRow", "absolutePaths", "hexIds"):
        assert key in source, key


def test_window_guard_can_be_disabled() -> None:
    guard = capture_ui.WindowGuard(["demo"], enabled=False)
    guard.hide_existing()
    guard.hide_new()
    guard.restore()
    assert guard.hidden == []
