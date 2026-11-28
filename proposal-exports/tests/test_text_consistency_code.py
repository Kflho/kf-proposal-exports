# -*- coding: utf-8 -*-
"""代码文字的覆盖范围：TS/JS 注释与字符串、Python 注释都要进同一套词表。

插件与脚本的界面提示、报错、注释都在代码里；只扫 Markdown 与 Python 字符串
会漏掉 Obsidian 插件的全部界面文字。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import text_consistency  # noqa: E402


def scan(tmp_path: Path) -> list[dict]:
    return text_consistency.scan(tmp_path)


def test_ts_comment_is_scanned(tmp_path: Path) -> None:
    (tmp_path / "ui.ts").write_text(
        "// 这里顺手处理一下\nconst name = 'x';\n", encoding="utf-8"
    )
    findings = scan(tmp_path)
    assert any(item["rule"] == "BANNED-COLLOQUIAL" for item in findings), findings


def test_ts_string_is_scanned(tmp_path: Path) -> None:
    (tmp_path / "ui.ts").write_text(
        "export const hint = '这不是问题而是机会';\n", encoding="utf-8"
    )
    findings = scan(tmp_path)
    assert any(item["rule"] == "A1" for item in findings), findings


def test_python_comment_is_scanned(tmp_path: Path) -> None:
    (tmp_path / "tool.py").write_text(
        "# 路径写死在这里\nVALUE = 1\n", encoding="utf-8"
    )
    findings = scan(tmp_path)
    assert any(item["rule"] == "BANNED-COLLOQUIAL" for item in findings), findings


def test_english_comment_is_skipped(tmp_path: Path) -> None:
    (tmp_path / "ui.ts").write_text(
        "// handle the 顺手 case in English only is fine\nconst x = 1;\n",
        encoding="utf-8",
    )
    # 含中文字符时仍要查；纯英文片段不进入扫描
    (tmp_path / "other.ts").write_text("// plain english comment\n", encoding="utf-8")
    findings = scan(tmp_path)
    assert all("plain english" not in item["text"] for item in findings), findings


def test_node_modules_is_skipped(tmp_path: Path) -> None:
    vendor = tmp_path / "node_modules" / "pkg"
    vendor.mkdir(parents=True)
    (vendor / "index.ts").write_text("// 顺手写的\n", encoding="utf-8")
    assert scan(tmp_path) == []


def test_generated_exports_are_skipped(tmp_path: Path) -> None:
    build = tmp_path / "bin" / "exports"
    build.mkdir(parents=True)
    (build / "main.js").write_text("// 顺手写的\n", encoding="utf-8")
    assert scan(tmp_path) == []


def test_commit_message_findings_are_warnings() -> None:
    findings = text_consistency.commit_findings("修复：路径写死的问题")
    assert findings, "提交说明里的禁用词要报出来"
    assert all(item["severity"] == "warning" for item in findings), findings


def test_commit_text_outside_a_repo_is_empty(tmp_path: Path) -> None:
    assert text_consistency.commit_text(tmp_path) == ""
