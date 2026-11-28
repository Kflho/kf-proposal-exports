#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""检查界面审查产物：`dev/ui-review/<日期>/` 必须有 before/after 截图与报告。

没有审查目录时跳过；传 `--require` 时缺目录也算失败。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REQUIRED = ("before", "after", "report.json", "report.md")


def latest_review(project: Path) -> Path | None:
    root = project / "dev" / "ui-review"
    if not root.is_dir():
        return None
    dirs = sorted(path for path in root.iterdir() if path.is_dir())
    return dirs[-1] if dirs else None


def check(review: Path) -> list[dict]:
    findings = []
    for name in REQUIRED:
        if not (review / name).exists():
            findings.append({
                "file": str(review / name), "line": 0, "rule": "ui-review",
                "severity": "error", "text": f"缺 {name}",
                "advice": "补 before/after 截图与 report.json/report.md",
            })
    for name in ("before", "after"):
        folder = review / name
        if folder.is_dir() and not any(folder.glob("*.png")):
            findings.append({
                "file": str(folder), "line": 0, "rule": "ui-review",
                "severity": "error", "text": f"{name}/ 没有截图",
                "advice": "每个界面至少一张同尺寸截图",
            })
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default=".", help="项目根目录")
    parser.add_argument("--require", action="store_true", help="没有审查目录也失败")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    project = Path(args.project).resolve()
    review = latest_review(project)
    if review is None:
        if args.require:
            print("没有 dev/ui-review/<日期>/", file=sys.stderr)
            return 1
        return 0
    findings = check(review)
    if args.json:
        print(json.dumps({"review": str(review), "findings": findings}, ensure_ascii=False, indent=2))
    else:
        for item in findings:
            print(f"{item['rule']}: {item['text']}")
        print(f"{len(findings)} 个界面审查问题")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
