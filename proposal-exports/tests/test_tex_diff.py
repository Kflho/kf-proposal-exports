# -*- coding: utf-8 -*-
"""改稿核对：段落切分、注释忽略、增删改写、引用键变化、报告与退出码。"""
from __future__ import annotations

import json
from pathlib import Path

import tex_diff


def write_tex(tmp_path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def test_split_blocks_keeps_environment_together() -> None:
    text = (
        "\\section{Introduction}\n\n"
        "First paragraph.\n\n"
        "\\begin{table}[t]\n\\caption{A table}\n\n"
        "\\begin{tabular}{cc}\n a & b \\\\\n\\end{tabular}\n\\end{table}\n\n"
        "\\subsection{Background}\n\nSecond paragraph.\n"
    )
    blocks = tex_diff.split_blocks(text)
    assert len(blocks) == 5
    assert blocks[0].section == "Introduction"
    assert blocks[1].section == "Introduction"
    assert "\\begin{table}" in blocks[2].normalized and "\\end{table}" in blocks[2].normalized
    assert "Second paragraph." in blocks[4].normalized
    assert blocks[4].section == "Introduction — Background"


def test_comments_do_not_count_as_changes(tmp_path) -> None:
    old = write_tex(tmp_path, "old.tex", "% 旧注释\n\nKeep this paragraph.\n")
    new = write_tex(tmp_path, "new.tex", "% 新注释\n\nKeep this paragraph.\n")
    old_blocks = tex_diff.split_blocks(old.read_text(encoding="utf-8"))
    new_blocks = tex_diff.split_blocks(new.read_text(encoding="utf-8"))
    assert tex_diff.diff_blocks(old_blocks, new_blocks) == []


def test_rewrite_keeps_section() -> None:
    old = tex_diff.split_blocks("\\section{Intro}\n\nOld sentence.\n")
    new = tex_diff.split_blocks("\\section{Intro}\n\nNew sentence.\n")
    changes = tex_diff.diff_blocks(old, new)
    assert [item["kind"] for item in changes] == ["改写"]
    assert changes[0]["old"] == "Old sentence." and changes[0]["new"] == "New sentence."
    assert changes[0]["section"] == "Intro"


def test_insert_and_delete() -> None:
    base = tex_diff.split_blocks("\\section{A}\n\nFirst paragraph.\n")
    extra = tex_diff.split_blocks("\\section{A}\n\nFirst paragraph.\n\nExtra paragraph.\n")
    inserted = tex_diff.diff_blocks(base, extra)
    assert [item["kind"] for item in inserted] == ["新增"]
    assert inserted[0]["new"] == "Extra paragraph."

    deleted = tex_diff.diff_blocks(extra, base)
    assert [item["kind"] for item in deleted] == ["删除"]
    assert deleted[0]["old"] == "Extra paragraph."


def test_cite_keys_and_words() -> None:
    text = "Text \\cite{a,b} more \\citep[p.~1]{c}.\n"
    assert tex_diff.cite_keys(text) == {"a", "b", "c"}
    assert tex_diff.words("% comment\nOnly two words.\n") == 3


def test_markdown_report_lists_sections_and_cites() -> None:
    old_summary = {"blocks": 1, "words": 3, "cites": ["a"]}
    new_summary = {"blocks": 1, "words": 4, "cites": ["a", "b"]}
    changes = [{"kind": "改写", "section": "Method", "old": "old text", "new": "new text", "line": 7}]
    report = tex_diff.format_markdown(
        Path("旧.tex"), Path("新.tex"), old_summary, new_summary, changes, 100
    )
    assert "## Method" in report
    assert "**[改写]**" in report
    assert "旧：old text" in report and "新：new text" in report
    assert "新增：b" in report
    assert "词数变化：+1" in report


def test_cli_writes_markdown_and_json(tmp_path) -> None:
    old = write_tex(tmp_path, "old.tex", "\\section{A}\n\nOld paragraph.\n")
    new = write_tex(tmp_path, "new.tex", "\\section{A}\n\nNew paragraph.\n")
    md_path = tmp_path / "out" / "修订.md"
    json_path = tmp_path / "out" / "修订.json"
    code = tex_diff.main([str(old), str(new), "--md", str(md_path), "--json", str(json_path)])
    assert code == 0

    markdown = md_path.read_text(encoding="utf-8")
    assert "改稿核对" in markdown
    assert "旧：Old paragraph." in markdown and "新：New paragraph." in markdown
    assert not md_path.read_bytes().startswith(b"\xef\xbb\xbf")

    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["stats"]["rewritten"] == 1
    assert payload["changes"][0]["kind"] == "改写"


def test_fail_on_change_and_identical_files(tmp_path) -> None:
    old = write_tex(tmp_path, "old.tex", "Same paragraph.\n")
    same = write_tex(tmp_path, "same.tex", "Same paragraph.\n")
    new = write_tex(tmp_path, "new.tex", "Changed paragraph.\n")
    assert tex_diff.main([str(old), str(same)]) == 0
    assert tex_diff.main([str(old), str(same), "--fail-on-change"]) == 0
    assert tex_diff.main([str(old), str(new), "--fail-on-change"]) == 1


def test_missing_file_returns_two(tmp_path) -> None:
    missing = tmp_path / "missing.tex"
    assert tex_diff.main([str(missing), str(missing)]) == 2


def test_non_utf8_file_returns_two(tmp_path) -> None:
    broken = tmp_path / "gbk.tex"
    broken.write_bytes("中文".encode("gbk"))
    good = write_tex(tmp_path, "good.tex", "Text.\n")
    assert tex_diff.main([str(broken), str(good)]) == 2
