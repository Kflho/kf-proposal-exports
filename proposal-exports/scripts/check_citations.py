#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_citations.py — 核对正文引用、.bbl 与 PDF 里的参考文献编号顺序。

判据：
1. 正文 \\cite 的首次出现顺序与 .bbl 的 \\bibitem 顺序一致（编号按此从 1 排）；
2. .aux 的 \\citation 顺序与 .bbl 的 \\bibitem 顺序一致，否则 .bbl 是旧的，需重新运行 bibtex；
3. 正文引用的键在 .bib 与 .bbl 里都有；
4. 给了 --pdf 时，PDF 正文里数字标号的首次出现严格是 1..N（区间 [6]–[9] 展开后计）；
5. .bib 条目题名不重复；未被引用的条目标 warning。

用法：
    python scripts/check_citations.py 论文.tex
    python scripts/check_citations.py 论文.tex --pdf 论文.pdf
    python scripts/check_citations.py 论文.tex --json data/引用核对.json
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

COMMENT_RE = re.compile(r"(?<!\\)%.*$", re.MULTILINE)
CITE_RE = re.compile(r"\\cite[a-zA-Z]*\*?(?:\[[^\]]*\])*\{([^{}]*)\}")
AUX_CITE_RE = re.compile(r"\\citation\{([^}]*)\}")
BBL_ITEM_RE = re.compile(r"\\bibitem(?:\[[^\]]*\])?\{([^}]*)\}")
BIB_ENTRY_RE = re.compile(r"@\w+\s*\{\s*([^,\s]+)\s*,")
BIBLIO_RE = re.compile(r"\\bibliography\{([^}]*)\}")
PDF_NUM_RE = re.compile(r"\[(\d+)\]\s*(?:[–\-—]\s*\[(\d+)\])?")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def strip_comments(text: str) -> str:
    return COMMENT_RE.sub("", text)


def tex_citations(tex: str) -> list[tuple[int, str]]:
    """按出现顺序返回 (行号, 引用键)，同一键只记第一次。"""
    out: list[tuple[int, str]] = []
    seen: set[str] = set()
    for match in CITE_RE.finditer(tex):
        line = tex.count("\n", 0, match.start()) + 1
        for key in match.group(1).split(","):
            key = key.strip()
            if key and key != "*" and key not in seen:
                seen.add(key)
                out.append((line, key))
    return out


def aux_citations(aux: str) -> list[str]:
    order: list[str] = []
    for group in AUX_CITE_RE.findall(aux):
        for key in group.split(","):
            key = key.strip()
            if key and key != "*" and key not in order:
                order.append(key)
    return order


def bbl_items(bbl: str) -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []
    matches = list(BBL_ITEM_RE.finditer(bbl))
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(bbl)
        items.append((match.group(1).strip(), bbl[match.start():end]))
    return items


def bbl_title(block: str) -> str:
    match = re.search(r"``(.+?)''", block, re.S)
    if not match:
        match = re.search(r"\\emph\{([^}]*)\}", block)
    return re.sub(r"\s+", " ", match.group(1)).strip() if match else ""


def bib_entries(bib: str) -> dict[str, str]:
    entries: dict[str, str] = {}
    for match in BIB_ENTRY_RE.finditer(bib):
        key = match.group(1)
        body = bib[match.start():match.start() + 4000]
        title = re.search(r"title\s*=\s*[{\"](.+?)[}\"]\s*,", body, re.S)
        entries[key] = re.sub(r"\s+", " ", title.group(1)).strip() if title else ""
    return entries


def bib_paths(tex_path: Path, tex: str) -> list[Path]:
    names: list[str] = []
    for group in BIBLIO_RE.findall(tex):
        names.extend(n.strip() for n in group.split(",") if n.strip())
    if names:
        return [tex_path.parent / (n if n.endswith(".bib") else n + ".bib") for n in names]
    found = sorted(tex_path.parent.glob("*.bib"))
    return found if len(found) == 1 else []


def pdf_first_seen(pdf_path: Path) -> tuple[list[int], str]:
    try:
        import pymupdf  # type: ignore
    except ImportError:
        return [], "未安装 pymupdf，跳过 PDF 核对"
    doc = pymupdf.open(pdf_path)
    seq: list[int] = []
    seen: set[int] = set()
    for page in doc:
        text = page.get_text("text")
        if "REFERENCES" in text:
            text = text.split("REFERENCES")[0]
        for match in PDF_NUM_RE.finditer(text.replace("\n", " ")):
            start = int(match.group(1))
            end = int(match.group(2)) if match.group(2) else start
            for number in range(start, end + 1):
                if number not in seen:
                    seen.add(number)
                    seq.append(number)
    return seq, ""


def check(tex_path: Path, pdf_path: Path | None) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    tex = strip_comments(read_text(tex_path))
    cited = tex_citations(tex)
    keys = [key for _, key in cited]

    aux_path = tex_path.with_suffix(".aux")
    bbl_path = tex_path.with_suffix(".bbl")
    if not bbl_path.exists():
        errors.append(f"找不到 {bbl_path.name}：先编译并运行一次 bibtex")
        return {"errors": errors, "warnings": warnings, "entries": []}

    aux_order = aux_citations(read_text(aux_path)) if aux_path.exists() else []
    if not aux_order:
        warnings.append("找不到 .aux 的 \\citation：跳过 aux 顺序核对")
    bbl = bbl_items(read_text(bbl_path))
    bbl_keys = [key for key, _ in bbl]
    numbers = {key: i + 1 for i, key in enumerate(bbl_keys)}

    for number, key in enumerate(keys, 1):
        if key not in numbers:
            errors.append(f"正文引用 [{key}] 不在 .bbl 里：重新运行 bibtex")
        elif numbers[key] != number:
            errors.append(
                f"编号顺序不对：正文第 {number} 个首次引用的 {key} 编号是 [{numbers[key]}]"
            )

    if aux_order and aux_order != bbl_keys:
        for i, (a, b) in enumerate(zip(aux_order, bbl_keys), 1):
            if a != b:
                errors.append(f".aux 与 .bbl 顺序在第 {i} 条不一致（{a} / {b}）：.bbl 是旧的，需重新运行 bibtex")
                break

    bibs: dict[str, str] = {}
    for path in bib_paths(tex_path, tex):
        if path.exists():
            bibs.update(bib_entries(read_text(path)))
        else:
            warnings.append(f"找不到 .bib：{path.name}")
    for key in keys:
        if bibs and key not in bibs:
            errors.append(f"正文引用 [{key}] 在 .bib 里没有条目")
    for key in bibs:
        if key not in keys:
            warnings.append(f".bib 条目 {key} 未被正文引用")

    titles: dict[str, list[str]] = {}
    for key, block in bbl:
        title = bbl_title(block).lower()
        if title:
            titles.setdefault(title, []).append(key)
    for title, group in titles.items():
        if len(group) > 1:
            warnings.append(f"参考文献题名重复（{'、'.join(group)}）：{title[:60]}")

    pdf_seq: list[int] = []
    if pdf_path is not None:
        pdf_seq, note = pdf_first_seen(pdf_path)
        if note:
            warnings.append(note)
        elif pdf_seq and pdf_seq != list(range(1, len(pdf_seq) + 1)):
            errors.append(f"PDF 正文标号首次出现不是 1..N：{pdf_seq[:12]}…")

    entries = [
        {
            "n": numbers.get(key, 0),
            "key": key,
            "line": line,
            "title": bbl_title(dict(bbl).get(key, ""))[:70],
        }
        for line, key in cited
    ]
    return {
        "tex": str(tex_path),
        "pdf": str(pdf_path) if pdf_path else None,
        "count": len(bbl),
        "numbering_ok": not errors,
        "pdf_order": pdf_seq,
        "errors": errors,
        "warnings": warnings,
        "entries": entries,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="核对正文引用与参考文献编号顺序")
    parser.add_argument("tex", help="论文 .tex，.aux/.bbl 取同目录同名文件")
    parser.add_argument("--pdf", help="可选：编译后的 PDF，核对数字标号首次出现顺序")
    parser.add_argument("--json", help="把结果写成 JSON")
    args = parser.parse_args(argv)

    tex_path = Path(args.tex)
    if not tex_path.exists():
        print(f"读不到 {tex_path}", file=sys.stderr)
        return 2
    pdf_path = Path(args.pdf) if args.pdf else None
    if pdf_path is not None and not pdf_path.exists():
        print(f"读不到 {pdf_path}", file=sys.stderr)
        return 2

    result = check(tex_path, pdf_path)

    print(f"引用核对：{tex_path.name}（{result['count']} 条参考文献）")
    for item in result["entries"]:
        print(f"  [{item['n']:>2}] {item['key']:<34} 首行 {item['line']:<5} {item['title']}")
    for message in result["errors"]:
        print(f"  [E] {message}")
    for message in result["warnings"]:
        print(f"  [W] {message}")
    print(f"结论：{len(result['errors'])} error / {len(result['warnings'])} warning")

    if args.json:
        path = Path(args.json)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"已写出 {path}")

    return 1 if result["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
