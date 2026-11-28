#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""界面文字检查：界面源码里的中文串是否符合界面规范。

检查范围（规则来源：`references/interface.md` 第 5、6 节与 6.1 节）：

- 内部术语：基准、校验值、对表等内部说法不出现在界面，按 `assets/text/ui-terms.json` 替换；
- 反问式短标题：按钮、标题这类短文字不以问号结尾；
- 工程口语：复用 `assets/text/banned.json` 的 colloquial / register 词表；
- 过长说明：单条界面文字超过 80 字，按 warning 报，建议压成一句或移入帮助；
- 本机路径与内部编号：界面文字里不出现盘符路径或 16 位以上十六进制编号。

只扫界面源码（默认 `src/ui`、`src/settings`、`src/commands` 等目录），跳过注释。
项目可用根目录的 `ui-text.json` 覆盖 `paths` / `extensions` / `allow`。

用法：
    python scripts/ui_text_check.py --root <项目>
    python scripts/ui_text_check.py --root <项目> --json
    python scripts/ui_text_check.py --root <项目> --strict

退出码：0 通过（warning 不算失败）；1 有 error（--strict 时 warning 也算）；2 路径问题。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
BANNED_PATH = HERE / "assets" / "text" / "banned.json"
TERMS_PATH = HERE / "assets" / "text" / "ui-terms.json"
MAX_TEXT = 80
STRING = re.compile(r"'([^'\\]*(?:\\.[^'\\]*)*)'|\"([^\"\\]*(?:\\.[^\"\\]*)*)\"|`([^`\\]*(?:\\.[^`\\]*)*)`")
HTML_TEXT = re.compile(r">([^<>]*[\u4e00-\u9fff][^<>]*)<")
HEX_ID = re.compile(r"\b[0-9a-f]{16,}\b", re.I)
ABS_PATH = re.compile(r"(?:[A-Za-z]:\\|/(?:home|Users)/)")
CJK = re.compile(r"[\u4e00-\u9fff]")


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


def project_config(root: Path) -> dict:
    """项目根可以放 ui-text.json 覆盖默认目录、扩展名与放行词。"""
    data = load_json(root / "ui-text.json")
    base = load_json(TERMS_PATH)
    return {
        "terms": {**base.get("terms", {}), **data.get("terms", {})},
        "paths": data.get("paths") or base.get("paths", []),
        "extensions": data.get("extensions") or base.get("extensions", []),
        "allow": set(data.get("allow") or []),
    }


def code_lines(path: Path) -> list[tuple[int, str]]:
    """按行返回代码，去掉整行注释与块注释里的行；行尾注释截掉。"""
    rows: list[tuple[int, str]] = []
    in_block = False
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if in_block:
            if "*/" in stripped:
                in_block = False
            continue
        if stripped.startswith("/*"):
            if "*/" not in stripped:
                in_block = True
            continue
        if stripped.startswith("//") or stripped.startswith("*"):
            continue
        rows.append((number, line.split("//", 1)[0]))
    return rows


def ui_files(root: Path, config: dict) -> list[Path]:
    out: list[Path] = []
    for rel in config["paths"]:
        base = root / rel
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if path.is_file() and path.suffix.lower() in config["extensions"]:
                out.append(path)
    return out


def strings_of(path: Path, line: str) -> list[str]:
    """一行的中文串：脚本里的引号字符串；模板类文件另取标签之间的文字。"""
    found: list[str] = []
    for match in STRING.finditer(line):
        text = match.group(1) or match.group(2) or match.group(3) or ""
        if text and CJK.search(text):
            found.append(text)
    if path.suffix.lower() in {".vue", ".svelte", ".html"}:
        for match in HTML_TEXT.finditer(line):
            text = match.group(1).strip()
            if text and CJK.search(text):
                found.append(text)
    return found


def banned_patterns() -> list[tuple[str, str, str]]:
    """共享词表里的口语与工程动词：返回（规则、正则、说明）。"""
    data = load_json(BANNED_PATH)
    rules = []
    for word in data.get("colloquial") or []:
        rules.append(("ui-register", re.escape(str(word)), f"换成书面语：{word}"))
    for pattern in data.get("register") or []:
        rules.append(("ui-register", str(pattern), "换成书面语动作"))
    return rules


def scan(root: Path, config: dict | None = None) -> list[dict]:
    config = config or project_config(root)
    findings: list[dict] = []
    register = banned_patterns()
    for path in ui_files(root, config):
        rel = path.relative_to(root).as_posix()
        for number, line in code_lines(path):
            for text in strings_of(path, line):
                for term, replacement in config["terms"].items():
                    if term in text and term not in config["allow"]:
                        findings.append({
                            "file": rel, "line": number, "rule": "ui-internal-term",
                            "severity": "warning", "text": term,
                            "advice": f"界面改写成「{replacement}」",
                        })
                for word in ("两边", "双方", "两侧"):
                    if word in text:
                        findings.append({
                            "file": rel, "line": number, "rule": "ui-unnamed-sides",
                            "severity": "warning", "text": word,
                            "advice": "写出是哪两台或哪两者：本电脑与其他电脑",
                        })
                        break
                if re.search(r"一行(一|两|几)(条|个|项|份)", text):
                    findings.append({
                        "file": rel, "line": number, "rule": "ui-unnamed-unit",
                        "severity": "warning", "text": "一行一条",
                        "advice": "写出单位所指：每行填写一条排除规则",
                    })
                if re.search(r"(需要|请|可以|应)(修改|调整|设置|选择|更改)[。；]?$", text):
                    findings.append({
                        "file": rel, "line": number, "rule": "ui-verb-no-object",
                        "severity": "warning", "text": text[-20:],
                        "advice": "写出修改对象：修改这个起点",
                    })
                if "变大" in text:
                    findings.append({
                        "file": rel, "line": number, "rule": "ui-register",
                        "severity": "warning", "text": "变大",
                        "advice": "换成书面说法：超过设定大小",
                    })
                if re.search(r"(收到|应用|删除|打开|选择|检查|导出|移动)包|(?<!同步方向为)双向时", text):
                    findings.append({
                        "file": rel, "line": number, "rule": "ui-bare-object",
                        "severity": "warning", "text": text[-20:],
                        "advice": "写出对象：收到更新包 / 同步方向为双向时",
                    })
                if re.search(r"(?<!未)(?<!不会)自动(导出|接收|应用)(?=[，。；、）]|$)", text):
                    findings.append({
                        "file": rel, "line": number, "rule": "ui-bare-action",
                        "severity": "warning", "text": text[-20:],
                        "advice": "写出对象：自动导出同步包",
                    })
                if re.search(r"放在哪|在哪|哪种|怎么用|怎么设置|想留|留哪", text):
                    findings.append({
                        "file": rel, "line": number, "rule": "ui-colloquial-heading",
                        "severity": "warning", "text": text[:20],
                        "advice": "改成名词性标题：同步包存放位置 / 导出的同步包类型",
                    })
                for rule, pattern, advice in register:
                    if re.search(pattern, text):
                        findings.append({
                            "file": rel, "line": number, "rule": rule,
                            "severity": "warning", "text": text[:40],
                            "advice": advice,
                        })
                        break
                compact = text.strip()
                visible = re.sub(r"\$\{[^}]*\}", "内容", compact)
                if len(compact) <= 20 and compact.endswith(("？", "?")):
                    findings.append({
                        "file": rel, "line": number, "rule": "ui-question-title",
                        "severity": "warning", "text": compact,
                        "advice": "改成动作或结论，不用反问句",
                    })
                if len(visible) > MAX_TEXT:
                    findings.append({
                        "file": rel, "line": number, "rule": "ui-text-too-long",
                        "severity": "warning", "text": compact[:60],
                        "advice": "压成一句，或移入帮助页",
                    })
                if HEX_ID.search(compact):
                    findings.append({
                        "file": rel, "line": number, "rule": "ui-internal-id",
                        "severity": "warning", "text": HEX_ID.search(compact).group(0),
                        "advice": "界面只显示短编号，完整编号放悬停或详情",
                    })
                if ABS_PATH.search(compact):
                    findings.append({
                        "file": rel, "line": number, "rule": "ui-absolute-path",
                        "severity": "warning", "text": compact[:60],
                        "advice": "界面正文不写本机绝对路径，放悬停或日志",
                    })
    return findings


def all_strings(root: Path, config: dict) -> list[dict]:
    """列出界面源码里全部中文串，作为逐条审查的底表。"""
    rows = []
    for path in ui_files(root, config):
        rel = path.relative_to(root).as_posix()
        for number, line in code_lines(path):
            for text in strings_of(path, line):
                suggested = ""
                for term, replacement in config["terms"].items():
                    if term in text and term not in config["allow"]:
                        suggested = text.replace(term, replacement)
                        break
                rows.append({
                    "file": rel, "line": number, "text": text,
                    "suggested": suggested, "status": "pending",
                })
    return rows


def export_review(root: Path, config: dict, target: Path) -> int:
    import csv
    grouped: dict[tuple[str, str], dict] = {}
    for row in all_strings(root, config):
        key = (row["text"], row["suggested"])
        item = grouped.setdefault(key, {
            "file": row["file"], "line": row["line"], "locations": [],
            "text": row["text"], "suggested": row["suggested"],
            "status": "pending",
        })
        item["locations"].append(f"{row['file']}:{row['line']}")
    rows = list(grouped.values())
    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["file", "line", "locations", "text", "suggested", "status", "replacement", "note"], delimiter="\t")
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "locations": ";".join(row["locations"]),
                             "replacement": row["suggested"], "note": ""})
    print(f"[export] {len(rows)} 条不重复界面文字（{sum(len(r['locations']) for r in rows)} 处）→ {target}")
    return 0


def read_review(target: Path) -> list[dict]:
    import csv
    with target.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def review_status(target: Path) -> int:
    rows = read_review(target)
    pending = [row for row in rows if (row.get("status") or "").strip() not in {"approved", "rejected", "unchanged"}]
    print(f"[review] {len(rows)} 条，待判定 {len(pending)} 条")
    for row in pending[:10]:
        print(f"  {row['file']}:{row['line']} {row['text']}")
    return 1 if pending else 0


def apply_review(root: Path, config: dict, target: Path) -> int:
    rows = read_review(target)
    pending = [row for row in rows if (row.get("status") or "").strip() not in {"approved", "rejected", "unchanged"}]
    if pending:
        print(f"[apply] 还有 {len(pending)} 条未判定，拒绝回填；先跑 --review", file=sys.stderr)
        return 1
    changed = 0
    for row in rows:
        status = (row.get("status") or "").strip()
        replacement = (row.get("replacement") or "").strip()
        if status != "approved" or not replacement:
            continue
        places = [place for place in (row.get("locations") or "").split(";") if ":" in place]
        if not places:
            places = [f"{row['file']}:{row['line']}"]
        for place in places:
            rel, _, number = place.rpartition(":")
            path = root / rel
            lines = path.read_text(encoding="utf-8").splitlines()
            index = int(number) - 1
            if index >= len(lines) or row["text"] not in lines[index]:
                print(f"[apply] 跳过（行已变化）：{place}", file=sys.stderr)
                continue
            lines[index] = lines[index].replace(row["text"], replacement, 1)
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            changed += 1
    findings = scan(root, config)
    print(f"[apply] 回填 {changed} 条；剩余 {len(findings)} 条检查项")
    return 1 if findings else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", required=True, help="项目根目录")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--strict", action="store_true", help="warning 也算失败")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--export", metavar="TSV", help="导出全部界面文字到审查表")
    group.add_argument("--review", metavar="TSV", help="检查审查表是否还有未判定条目")
    group.add_argument("--apply", metavar="TSV", help="按审查表回填 approved 且 replacement 非空的条目")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"找不到目录：{root}", file=sys.stderr)
        return 2
    config = project_config(root)
    if not any((root / rel).is_dir() for rel in config["paths"]):
        message = f"{root} 没有界面源码目录，跳过界面文字检查"
        print(json.dumps({"skipped": message}, ensure_ascii=False) if args.json else f"[skip] {message}")
        return 0

    findings = scan(root, config)
    if args.export:
        return export_review(root, config, Path(args.export))
    if args.review:
        return review_status(Path(args.review))
    if args.apply:
        return apply_review(root, config, Path(args.apply))
    errors = [item for item in findings if item["severity"] == "error"]
    if args.json:
        print(json.dumps({"findings": findings, "errors": len(errors)}, ensure_ascii=False, indent=2))
    else:
        for item in findings:
            print(f"{item['file']}:{item['line']} [{item['severity']}] "
                  f"{item['rule']}: {item['text']}")
            print(f"  -> {item['advice']}")
        print(f"{len(errors)} error(s), {len(findings) - len(errors)} warning(s) under {root}")
    failed = bool(errors) or (args.strict and findings)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
