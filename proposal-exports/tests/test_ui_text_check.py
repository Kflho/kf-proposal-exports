# -*- coding: utf-8 -*-
"""界面文字检查：内部术语、反问标题、过长说明、路径与编号。"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "ui_text_check.py"


def make_ui(root: Path, code: str, name: str = "dialog.ts") -> Path:
    directory = root / "src" / "ui"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(code, encoding="utf-8")
    return root


def run(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), "--json", *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def findings(root: Path) -> list[dict]:
    return json.loads(run(root).stdout)["findings"]


def test_clean_ui_passes(tmp_path: Path) -> None:
    root = make_ui(tmp_path, "contentEl.createEl('h2', { text: '导出同步包' });\n")
    assert findings(root) == []


def test_internal_term_is_reported(tmp_path: Path) -> None:
    root = make_ui(tmp_path, "contentEl.createEl('h2', { text: '换基准之后' });\n")
    hits = findings(root)
    assert any(item["rule"] == "ui-internal-term" and item["text"] == "基准" for item in hits), hits


def test_unnamed_sides_is_reported(tmp_path: Path) -> None:
    root = make_ui(tmp_path, "el.setText('检查两边的完整备份');\n")
    hits = findings(root)
    assert any(item["rule"] == "ui-unnamed-sides" for item in hits), hits


def test_unnamed_line_unit_is_reported(tmp_path: Path) -> None:
    root = make_ui(tmp_path, "el.setText('一行一条');\n")
    hits = findings(root)
    assert any(item["rule"] == "ui-unnamed-unit" for item in hits), hits


def test_verb_without_object_is_reported(tmp_path: Path) -> None:
    root = make_ui(tmp_path, "el.setText('仅当其他电脑仍在使用更早的完整备份时才需要修改。');\n")
    hits = findings(root)
    assert any(item["rule"] == "ui-verb-no-object" for item in hits), hits


def test_bare_package_object_is_reported(tmp_path: Path) -> None:
    root = make_ui(tmp_path, "el.setText('没收到包');\n")
    hits = findings(root)
    assert any(item["rule"] == "ui-bare-object" for item in hits), hits


def test_bare_auto_action_is_reported(tmp_path: Path) -> None:
    root = make_ui(tmp_path, "el.setText('自动导出');\n")
    hits = findings(root)
    assert any(item["rule"] == "ui-bare-action" for item in hits), hits


def test_colloquial_heading_is_reported(tmp_path: Path) -> None:
    root = make_ui(tmp_path, "heading: '包放在哪';\n")
    hits = findings(root)
    assert any(item["rule"] == "ui-colloquial-heading" for item in hits), hits


def test_comment_is_skipped(tmp_path: Path) -> None:
    root = make_ui(tmp_path, "// 这里说的是基准\nconst x = 1;\n")
    assert findings(root) == []


def test_question_title_is_reported(tmp_path: Path) -> None:
    root = make_ui(tmp_path, "el.createEl('h3', { text: '想留一个还原点？' });\n")
    hits = findings(root)
    assert any(item["rule"] == "ui-question-title" for item in hits), hits


def test_long_text_is_reported(tmp_path: Path) -> None:
    long_text = "这是一段很长的说明文字" * 8
    root = make_ui(tmp_path, f"el.setText('{long_text}');\n")
    hits = findings(root)
    assert any(item["rule"] == "ui-text-too-long" for item in hits), hits


def test_absolute_path_and_hex_id_are_reported(tmp_path: Path) -> None:
    root = make_ui(tmp_path, "el.setText('路径 D:\\\\work\\\\a.txt 编号 a9f4e5e781376065');\n")
    rules = {item["rule"] for item in findings(root)}
    assert "ui-absolute-path" in rules, rules
    assert "ui-internal-id" in rules, rules


def test_project_config_can_allow_a_term(tmp_path: Path) -> None:
    root = make_ui(tmp_path, "el.setText('换基准之后');\n")
    (root / "ui-text.json").write_text(
        json.dumps({"allow": ["基准"]}), encoding="utf-8")
    assert findings(root) == []


def test_directory_without_ui_source_is_skipped(tmp_path: Path) -> None:
    proc = run(tmp_path)
    assert proc.returncode == 0
    assert json.loads(proc.stdout).get("skipped")


def test_strict_fails_on_warnings(tmp_path: Path) -> None:
    root = make_ui(tmp_path, "el.setText('换基准之后');\n")
    assert run(root, "--strict").returncode == 1
