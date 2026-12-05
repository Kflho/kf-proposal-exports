#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tex_diff.py — 核对两版 LaTeX 稿件改了什么。

按段落切分两版 `.tex`，用段落级比对给出新增、删除、改写三张清单，并统计段落数、
词数（去命令粗算）与引用键变化。报告写成 Markdown，逐条对照旧文与新文，便于按
审稿意见核对“这一版到底改了哪里”。

不依赖 perl 与 latexdiff：本机 MiKTeX 的 latexdiff 需要 perl，缺失时用本脚本。
公式环境、图表环境各算一段；注释不参与比较；section/subsection 标题用来给改动定位。

用法:
    python scripts/tex_diff.py 旧稿.tex 新稿.tex
    python scripts/tex_diff.py 旧稿.tex 新稿.tex --md data/修订.md
    python scripts/tex_diff.py 旧稿.tex 新稿.tex --json data/修订.json --fail-on-change

退出码：0 生成了报告；1 加了 --fail-on-change 且确有改动；2 文件读不到或编码不对。
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

COMMENT_RE = re.compile(r"(?<!\\)%.*$", re.MULTILINE)
HEADING_RE = re.compile(r"\\(section|subsection|subsubsection)\*?\{([^{}]*)\}")
ENV_RE = re.compile(r"\\(begin|end)\{([^{}]*)\}")
CITE_RE = re.compile(r"\\cite[a-zA-Z]*\*?(?:\[[^\]]*\])*\{([^{}]*)\}")
COMMAND_RE = re.compile(r"\\[a-zA-Z@]+\*?(?:\[[^\]]*\])?")

# 这些环境不参与环境深度统计，其余 begin/end 用于把跨空行的环境合回一段。
SKIP_ENVS = {"document", "abstract", "IEEEkeywords"}


@dataclass
class Block:
    """一个可比较的段落：所属小节、归一化文本、起始行号。"""

    section: str
    normalized: str
    line: int


def read_tex(path: Path) -> str:
    data = path.read_bytes()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{path.name} 不是 UTF-8：{exc}") from exc
    return text.replace("\r\n", "\n").replace("\r", "\n")


def strip_comments(text: str) -> str:
    return COMMENT_RE.sub("", text)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", strip_comments(text)).strip()


def words(text: str) -> int:
    """去掉 LaTeX 命令与花括号后的词数粗算，用于比较篇幅增减。"""
    plain = COMMAND_RE.sub(" ", strip_comments(text))
    plain = plain.replace("{", " ").replace("}", " ").replace("$", " ")
    return len([token for token in re.split(r"\s+", plain) if token])


def cite_keys(text: str) -> set[str]:
    keys: set[str] = set()
    for group in CITE_RE.findall(strip_comments(text)):
        keys.update(key.strip() for key in group.split(",") if key.strip())
    return keys


def split_blocks(text: str) -> list[Block]:
    """按空行切段，跨空行的环境合回一段；每段记所属小节与起始行号。"""
    blocks: list[Block] = []
    buffer: list[str] = []
    start_line = 1
    depth = 0
    section = ""
    subsection = ""

    def flush() -> None:
        nonlocal buffer
        if not buffer:
            return
        raw = "\n".join(buffer).strip()
        buffer = []
        if not raw:
            return
        normalized = normalize(raw)
        if not normalized:
            return
        label = f"{section} — {subsection}" if section and subsection else section
        blocks.append(Block(label, normalized, start_line))

    for number, line_text in enumerate(text.split("\n"), start=1):
        if not buffer:
            start_line = number
        if not line_text.strip() and depth <= 0:
            flush()
            continue
        buffer.append(line_text)
        for kind, name in ENV_RE.findall(strip_comments(line_text)):
            if name in SKIP_ENVS:
                continue
            depth += 1 if kind == "begin" else -1
        depth = max(depth, 0)
        for level, title in HEADING_RE.findall(strip_comments(line_text)):
            title = title.strip()
            if level == "section":
                section, subsection = title, ""
            else:
                subsection = title
    flush()
    return blocks


def summarize(blocks: list[Block], text: str) -> dict:
    return {"blocks": len(blocks), "words": words(text), "cites": sorted(cite_keys(text))}


def diff_blocks(old: list[Block], new: list[Block]) -> list[dict]:
    """段落级比对；改写按位置配对，多出来的算新增或删除。"""
    changes: list[dict] = []
    matcher = difflib.SequenceMatcher(
        None, [block.normalized for block in old], [block.normalized for block in new],
        autojunk=False,
    )
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        if tag == "insert":
            for block in new[j1:j2]:
                changes.append({"kind": "新增", "section": block.section,
                                "old": "", "new": block.normalized, "line": block.line})
            continue
        if tag == "delete":
            for block in old[i1:i2]:
                changes.append({"kind": "删除", "section": block.section,
                                "old": block.normalized, "new": "", "line": block.line})
            continue
        pairs = min(i2 - i1, j2 - j1)
        for offset in range(pairs):
            old_block, new_block = old[i1 + offset], new[j1 + offset]
            changes.append({"kind": "改写", "section": new_block.section or old_block.section,
                            "old": old_block.normalized, "new": new_block.normalized,
                            "line": new_block.line})
        for block in old[i1 + pairs:i2]:
            changes.append({"kind": "删除", "section": block.section,
                            "old": block.normalized, "new": "", "line": block.line})
        for block in new[j1 + pairs:j2]:
            changes.append({"kind": "新增", "section": block.section,
                            "old": "", "new": block.normalized, "line": block.line})
    return changes


def clip(text: str, limit: int) -> str:
    if limit <= 0 or len(text) <= limit:
        return text
    return text[:limit].rstrip() + "…"


def format_markdown(old_path: Path, new_path: Path, old_summary: dict, new_summary: dict,
                    changes: list[dict], limit: int) -> str:
    added = [item for item in changes if item["kind"] == "新增"]
    removed = [item for item in changes if item["kind"] == "删除"]
    rewritten = [item for item in changes if item["kind"] == "改写"]
    cites_added = sorted(set(new_summary["cites"]) - set(old_summary["cites"]))
    cites_removed = sorted(set(old_summary["cites"]) - set(new_summary["cites"]))
    delta = new_summary["words"] - old_summary["words"]

    lines = [
        "# 改稿核对",
        "",
        f"- 旧稿：`{old_path.name}`（{old_summary['blocks']} 段，{old_summary['words']} 词）",
        f"- 新稿：`{new_path.name}`（{new_summary['blocks']} 段，{new_summary['words']} 词）",
        f"- 词数变化：{delta:+d}",
        f"- 改动：新增 {len(added)} 段，删除 {len(removed)} 段，改写 {len(rewritten)} 段",
        f"- 引用键：新增 {len(cites_added)} 个，移除 {len(cites_removed)} 个",
    ]
    if cites_added:
        lines.append(f"    - 新增：{', '.join(cites_added)}")
    if cites_removed:
        lines.append(f"    - 移除：{', '.join(cites_removed)}")
    if not changes:
        lines.extend(["", "两版正文没有段落级差异（注释与空白不参与比较）。"])
        return "\n".join(lines) + "\n"

    current_section = None
    for item in changes:
        section = item["section"] or "（篇首）"
        if section != current_section:
            lines.extend(["", f"## {section}"])
            current_section = section
        lines.extend(["", f"**[{item['kind']}]** 第 {item['line']} 行起"])
        if item["old"]:
            lines.append(f"- 旧：{clip(item['old'], limit)}")
        if item["new"]:
            lines.append(f"- 新：{clip(item['new'], limit)}")
    return "\n".join(lines) + "\n"


def write_text(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("old", help="旧稿 .tex")
    parser.add_argument("new", help="新稿 .tex")
    parser.add_argument("--md", default="", help="把核对报告写成 Markdown")
    parser.add_argument("--json", default="", help="把核对结果写成 JSON")
    parser.add_argument("--max-chars", type=int, default=600,
                        help="每条改动每侧最多显示多少字，0 表示不截断")
    parser.add_argument("--fail-on-change", action="store_true", help="有改动时退出码为 1")
    args = parser.parse_args(argv)

    old_path, new_path = Path(args.old), Path(args.new)
    for path in (old_path, new_path):
        if not path.is_file():
            print(f"[错误] 找不到文件：{path}", file=sys.stderr)
            return 2
    try:
        old_text, new_text = read_tex(old_path), read_tex(new_path)
    except ValueError as exc:
        print(f"[错误] {exc}", file=sys.stderr)
        return 2

    old_blocks, new_blocks = split_blocks(old_text), split_blocks(new_text)
    old_summary, new_summary = summarize(old_blocks, old_text), summarize(new_blocks, new_text)
    changes = diff_blocks(old_blocks, new_blocks)
    report = format_markdown(old_path, new_path, old_summary, new_summary, changes, args.max_chars)
    print(report.split("## ")[0].rstrip())

    if args.md:
        target = write_text(Path(args.md), report)
        print(f"Markdown 报告 -> {target}")
    if args.json:
        payload = {
            "old": old_path.name,
            "new": new_path.name,
            "stats": {
                "blocks_old": old_summary["blocks"],
                "blocks_new": new_summary["blocks"],
                "words_old": old_summary["words"],
                "words_new": new_summary["words"],
                "added": sum(1 for item in changes if item["kind"] == "新增"),
                "removed": sum(1 for item in changes if item["kind"] == "删除"),
                "rewritten": sum(1 for item in changes if item["kind"] == "改写"),
                "cites_added": sorted(set(new_summary["cites"]) - set(old_summary["cites"])),
                "cites_removed": sorted(set(old_summary["cites"]) - set(new_summary["cites"])),
            },
            "changes": changes,
        }
        target = write_text(Path(args.json), json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        print(f"JSON -> {target}")

    if changes and args.fail_on_change:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
