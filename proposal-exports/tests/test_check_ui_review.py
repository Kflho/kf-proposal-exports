# -*- coding: utf-8 -*-
"""界面审查产物检查：before/after 截图与报告。"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_ui_review.py"


def run(project: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), "--project", str(project), *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def make_review(project: Path, complete: bool) -> Path:
    review = project / "dev" / "ui-review" / "2026-11-28"
    for name in ("before", "after"):
        (review / name).mkdir(parents=True)
        (review / name / "settings.png").write_bytes(b"png")
    if complete:
        (review / "report.json").write_text("{}", encoding="utf-8")
        (review / "report.md").write_text("# report\n", encoding="utf-8")
    return review


def test_complete_review_passes(tmp_path: Path) -> None:
    make_review(tmp_path, True)
    assert run(tmp_path).returncode == 0


def test_missing_report_fails(tmp_path: Path) -> None:
    make_review(tmp_path, False)
    proc = run(tmp_path, "--json")
    assert proc.returncode == 1
    assert {item["text"] for item in json.loads(proc.stdout)["findings"]} >= {"缺 report.json", "缺 report.md"}


def test_no_review_is_skipped_by_default(tmp_path: Path) -> None:
    assert run(tmp_path).returncode == 0
    assert run(tmp_path, "--require").returncode == 1
