#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_tex_source.py — 论文源码里的注释不属于稿件内容。

判据：`.tex` 只留模板自带注释（`% !TEX`、`% The paper headers`、纯分隔线），
其余注释一律报出。中文注释、写给 agent 的提醒（TODO、注意、不要、这里）按 error 计；
普通英文注释按 warning 计，改到项目 `dev/` 文档里。

用法：
    python scripts/check_tex_source.py 论文.tex
    python scripts/check_tex_source.py 论文.tex --allow "Overleaf settings"
    python scripts/check_tex_source.py 论文.tex --json data/源码注释核对.json
退出码：0 通过；1 有 error；2 读不到文件。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

COMMENT_RE = re.compile(r"(?<!\\)%+(.*)$")
SEPARATOR_RE = re.compile(r"^[\s%\-=*_#~+.]*$")
TEMPLATE_RE = re.compile(r"^\s*(!TEX|!BIB|-\\*-)", re.IGNORECASE)
DEFAULT_ALLOW = ("The paper headers", "IEEEtran template")
CJK_RE = re.compile(r"[\u3400-\u9fff]")
AGENT_RE = re.compile(
    r"\b(TODO|FIXME|XXX)\b|NOTE:|AI 提示|AI 改写|agent|prompt|注意|不要|这里|需要改|给.*看",
    re.IGNORECASE,
)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def scan(text: str, allow: list[str]) -> list[dict]:
    findings: list[dict] = []
    for number, line in enumerate(text.splitlines(), 1):
        match = COMMENT_RE.search(line)
        if not match:
            continue
        comment = match.group(1).strip()
        if SEPARATOR_RE.match(comment):
            continue
        if TEMPLATE_RE.match(comment):
            continue
        if any(item in comment for item in allow):
            continue
        if CJK_RE.search(comment) or AGENT_RE.search(comment):
            findings.append({"line": number, "level": "error", "comment": comment,
                             "reason": "注释写给 agent 或作者看，不属于稿件"})
        else:
            findings.append({"line": number, "level": "warning", "comment": comment,
                             "reason": "非模板注释，移到项目 dev/ 文档"})
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="核对论文源码里的注释")
    parser.add_argument("tex", help="论文 .tex")
    parser.add_argument("--allow", action="append", default=[], help="允许保留的注释片段，可重复")
    parser.add_argument("--json", help="把结果写成 JSON")
    args = parser.parse_args(argv)

    path = Path(args.tex)
    if not path.exists():
        print(f"读不到 {path}", file=sys.stderr)
        return 2
    findings = scan(read_text(path), list(DEFAULT_ALLOW) + args.allow)
    errors = [item for item in findings if item["level"] == "error"]
    warnings = [item for item in findings if item["level"] == "warning"]

    print(f"源码注释核对：{path.name}（{len(errors)} error / {len(warnings)} warning）")
    for item in findings:
        print(f"  [{item['level'][0].upper()}] 第 {item['line']} 行：{item['comment'][:70]} —— {item['reason']}")
    print(f"结论：{len(errors)} error / {len(warnings)} warning")

    if args.json:
        out = Path(args.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps({"tex": str(path), "errors": len(errors), "warnings": len(warnings),
                        "findings": findings}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"已写出 {out}")

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
