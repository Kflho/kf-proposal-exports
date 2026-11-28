# -*- coding: utf-8 -*-
"""界面文字审查流程：导出 → 逐条判定 → 回填。"""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "ui_text_check.py"


def make_ui(root: Path, code: str) -> Path:
    directory = root / "src" / "ui"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "dialog.ts").write_text(code, encoding="utf-8")
    return root


def run(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def export(root: Path, target: Path) -> list[dict]:
    proc = run(root, "--export", str(target))
    assert proc.returncode == 0, proc.stderr
    with target.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def test_export_lists_every_ui_string_as_pending(tmp_path: Path) -> None:
    root = make_ui(tmp_path, "el.setText('换基准之后');\n")
    rows = export(root, tmp_path / "review.tsv")
    assert rows
    assert all(row["status"] == "pending" for row in rows)
    assert any(row["suggested"] for row in rows)


def test_review_and_apply_refuse_pending_rows(tmp_path: Path) -> None:
    root = make_ui(tmp_path, "el.setText('换基准之后');\n")
    target = tmp_path / "review.tsv"
    rows = export(root, target)
    assert run(root, "--review", str(target)).returncode == 1
    assert run(root, "--apply", str(target)).returncode == 1
    assert "换基准之后" in (root / "src" / "ui" / "dialog.ts").read_text(encoding="utf-8")
    assert rows


def test_apply_writes_only_approved_rows(tmp_path: Path) -> None:
    root = make_ui(tmp_path, "el.setText('换基准之后');\n")
    target = tmp_path / "review.tsv"
    rows = export(root, target)
    for row in rows:
        row["status"] = "approved"
        row["replacement"] = "改用新的完整备份之后"
    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys(), delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)
    assert run(root, "--apply", str(target)).returncode == 0
    text = (root / "src" / "ui" / "dialog.ts").read_text(encoding="utf-8")
    assert "改用新的完整备份之后" in text
    assert "换基准之后" not in text
