# -*- coding: utf-8 -*-
"""按词类扫候选写法：不依赖某个人指出过哪些词，先看项目原文里出现了什么。

用途：每轮文字复查的第一步。输出各类别的命中数与样例，由人判断哪些是真问题；
判定之后再把能规则化的写成正则（readability_check.py），闭集词进 banned.json。

用法：
    python scripts/candidate_scan.py --root <项目>
    python scripts/candidate_scan.py --root <项目> --json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "dev", "data", "__pycache__", ".pytest_cache", "out", "temp"}
CODE_SPAN = re.compile(r"`[^`\n]*`")
REGEX_LITERAL = re.compile(r"/[^/\n]{2,80}/[gimsuy]*")
FENCE = re.compile(r"^\s*```")

CATEGORIES: dict[str, re.Pattern[str]] = {
    # 识别类：认 / 看成 / 当成 / 当作
    "识别动词": re.compile(
        r"((?<![确默承公辨])认(?!为|可|定|证|领|同|真|账|识|错)|误认)"
    ),
    # AI 化的「收」（收掉 / 收进 / 收下；回收站、收窄是标准词）
    "收类动词": re.compile(r"(?<![回])收(掉|走|下|起来|在一处)|收进(仓库)"),
    # 移动、处理、碰撞类动词
    "动作比喻": re.compile(
        r"(塞进|塞到|灌进|捞回|顶掉|顶穿|吞掉|淹掉|砍掉|铺库|劈|拽|扛|拎|揪|捅)"
    ),
    # 口语连接与填充
    "口语连接": re.compile(
        r"(其实|反正|干脆|顺手|一下子|顶多|无非|说白了|基本上|大概|大致|稍微)"
    ),
    # 程度与量词含糊
    "含糊程度": re.compile(r"(很小|很大|差不多|一大堆|一大批)"),
    # 没有名词的指代
    "指代": re.compile(r"(这一段|那一段|这个东西|它自己)"),
    # 设问：问号形式与「问词 + 冒号」
    "设问": re.compile(r"((在哪|跟谁|是谁|是什么|为什么|怎么|如何)[^。\n]{0,14}[？?])|([？?][^。\n]{0,10}[：:])"),
    # 冒号后接问句或同句两个冒号
    "冒号": re.compile(r"[：:][^。；！？\n]{0,24}？"),
    # 修辞
    "修辞": re.compile(r"(如同一|宛如|犹如|好比|仿佛|无异于|简直就是|瞬间|前所未有|极大地|无比)"),
    # 空泛
    "空泛": re.compile(r"(进行了|实现了|相关(的)?|一些|各种|等方面|旨在|致力于)"),
}

TEXT_SUFFIX = {".ts", ".md", ".tsx"}


def is_comment(line: str) -> bool:
    stripped = line.lstrip()
    return stripped.startswith(("//", "/*", "*", "/**"))


def scan_file(path: Path) -> dict[str, list[tuple[int, str]]]:
    found: dict[str, list[tuple[int, str]]] = {}
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return found
    inside_fence = False
    for lineno, line in enumerate(content.split("\n"), 1):
        if path.suffix == ".md":
            if FENCE.match(line):
                inside_fence = not inside_fence
                continue
            if inside_fence:
                continue
        elif not is_comment(line):
            continue
        plain = REGEX_LITERAL.sub("R", CODE_SPAN.sub("X", line)).strip()
        for name, pattern in CATEGORIES.items():
            match = pattern.search(plain)
            if match:
                found.setdefault(name, []).append((lineno, plain[:140]))
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, help="项目根目录")
    parser.add_argument("--samples", type=int, default=3, help="每类最多列几条样例")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"找不到目录：{root}", file=sys.stderr)
        return 2

    summary: dict[str, dict] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix not in TEXT_SUFFIX:
            continue
        rel = path.relative_to(root)
        if SKIP_DIRS & set(rel.parts):
            continue
        for name, hits in scan_file(path).items():
            bucket = summary.setdefault(name, {"count": 0, "samples": []})
            bucket["count"] += len(hits)
            for lineno, text in hits:
                if len(bucket["samples"]) < args.samples:
                    bucket["samples"].append(f"{rel.as_posix()}:{lineno} {text}")

    if args.json:
        print(json.dumps({"root": str(root), "categories": summary}, ensure_ascii=False, indent=2))
        return 0

    total = sum(item["count"] for item in summary.values())
    print(f"候选 {total} 处，{len(summary)} 类")
    for name, item in sorted(summary.items(), key=lambda kv: -kv[1]["count"]):
        print(f"\n[{name}] {item['count']} 处")
        for sample in item["samples"]:
            print("  ", sample)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
