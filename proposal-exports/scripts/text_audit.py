# -*- coding: utf-8 -*-
"""全量文字审计：把 readability_check 的全部规则套到所有文本段上，不再按载体跳过、不再一条一行。

readability_check 是闸门：它按载体只跑适用的规则，宁可少报也不误报。
本脚本是找问题用的：注释、文档、标题、界面、设置说明一视同仁，一行里多条命中全部列出。
每轮文字复查先跑它，按规则分类改；改完再用 readability_check / text_consistency 验证。

用法：
    python scripts/text_audit.py --root <项目> --out <报告.tsv>
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import readability_check as rc  # noqa: E402


UI_ONLY_RULES = {'R1', 'R2', 'R3', 'R4', 'R19', 'R20', 'R21', 'R22', 'R23', 'R24'}


def collect_rules() -> list[tuple[str, str, re.Pattern[str], str, str]]:
    rules: list[tuple[str, str, re.Pattern[str], str, str]] = []
    for rule_id, title, pattern, severity, advice in rc.RULES:
        rules.append((rule_id, title, pattern, severity, advice))
    for rule_id, title, pattern, advice in rc.PROSE_RULES:
        rules.append((rule_id, title, pattern, 'error', advice))
    for rule_id, title, pattern, advice in rc.CONTEXT_RULES:
        rules.append((rule_id, title, pattern, 'error', advice))
    for rule_id, title, pattern, advice in rc.DOC_PATH_RULES:
        rules.append((rule_id, title, pattern, 'warning', advice))
    for rule_id, title, pattern, advice in rc.DEV_RULES:
        rules.append((rule_id, title, pattern, 'error', advice))
    return rules


def segments(path: pathlib.Path):
    if path.suffix == '.md':
        for line, text in rc.headings(path):
            yield line, text, '标题'
        for line, text in rc.markdown_prose(path):
            yield line, text, '文档'
    else:
        for line, text in rc.ui_strings(path):
            yield line, text, '界面'
        for line, text in rc.comment_lines(path):
            yield line, text, '注释'
        for line, name, desc in rc.setting_echoes(path):
            yield line, f'{name} / {desc}', '设置说明'


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True)
    parser.add_argument('--out', default='')
    args = parser.parse_args(argv)

    root = pathlib.Path(args.root).resolve()
    config = rc.load_config(root)
    allow = config.get('allow') or []
    rules = collect_rules()

    rows: list[tuple[str, str, int, str, str, str]] = []
    for path in rc.walk(root):
        rel = path.relative_to(root).as_posix()
        if any(rel.startswith(prefix) for prefix in config.get('skip') or []):
            continue
        for line, text, where in segments(path):
            probe = rc.CODE_SPAN.sub(' ', text)
            if not probe.strip():
                continue
            # 界面读法规则（R1–R4、R19–R24）假设文本独立出现，注释和文档有上下文，不套用
            if where in {'注释', '文档'}:
                applicable = [r for r in rules if r[0] not in UI_ONLY_RULES]
            else:
                applicable = rules
            seen: set[tuple[str, str]] = set()
            for rule_id, title, pattern, severity, advice in applicable:
                for match in re.finditer(pattern, probe):
                    key = (rule_id, match.group(0))
                    if key in seen or any(word in probe for word in allow):
                        continue
                    seen.add(key)
                    rows.append((rel, where, line, rule_id, match.group(0), text[:120]))

    counts = Counter(row[3] for row in rows)
    out = pathlib.Path(args.out) if args.out else root / 'dev' / '全量文字审计.tsv'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        '\n'.join(
            ['文件\t载体\t行\t规则\t命中\t原句']
            + [f'{r[0]}\t{r[1]}\t{r[2]}\t{r[3]}\t{r[4]}\t{r[5].replace(chr(9), " ")}' for r in rows]
        ),
        encoding='utf-8',
    )
    print(f'审计 {len(rows)} 条，写入 {out}')
    for rule_id, count in counts.most_common():
        print(f'  {rule_id}: {count}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
