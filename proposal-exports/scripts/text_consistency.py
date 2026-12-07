#!/usr/bin/env python3
"""Release-time text review based on humanizer-zh (2026-09-23).

humanizer-zh is an editorial skill: it edits prose, preserves facts and author
voice, and treats its 31 patterns as clues, not word blacklists.  This tool is
the mechanical half — it catches high-confidence template/boilerplate/AI-tell
patterns in **user-facing** text:

- README.md, SKILL.md and references/*.md;
- Chinese string literals in runtime scripts (CLI help, errors, output);
- Python comments, and TypeScript/JavaScript comments and Chinese strings
  (plugin UI text, commands, errors);
- the shared word list `assets/text/banned.json` (words / colloquial / register /
  ai_patterns / patterns), also read by `text_check.py`;
- with --exports: report text plus figure links, alt text, captions, figure
  numbering and orphan images under outputs.

It cannot judge context like humanizer-zh does.  Findings marked ERROR block the
release; WARNING asks for an editorial pass.  Official/register words such as
赋能、闭环、抓手、链路、里程碑、综上所述 are **not** AI-flavor findings; their
fit is judged against the target register in references/text-quality.md.  For a
real rewrite, load the humanizer-zh skill and edit the few flagged lines by hand.

Usage:
    python scripts/config/text_review.py --root .
    python scripts/config/text_review.py --root ../kf-personal-service-release --json
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

HUMANIZER = 'humanizer-zh 2026-09-23 (31 patterns)'

# (id, title, regex, severity, advice)
RULES = [
    ('A1', '不是 X，而是 Y', r'不是[^。\n]{0,30}而是', 'warning',
     '假对比；两部分都有信息才保留，否则直接陈述'),
    ('A4', '起跑式铺垫', r'(在当今|众所周知|不难发现|值得一提的是)',
     'error', '删掉铺垫，直接从事实开始'),
    ('A5', '与假想敌辩论', r'(有人会说|很多人认为|也许你会问)', 'warning',
     '没有真实反方时删掉'),
    ('B6', '强凑三段式', r'(首先[^。\n]{0,50}其次[^。\n]{0,50}(最后|第三))', 'warning',
     '顺序不是重点时改成普通叙述'),
    ('B9', '限定词堆叠', r'(可能|或许|也许|似乎|大概)[^。\n]{0,12}(可能|或许|也许|似乎|大概)',
     'warning', '保留一个真实的不确定程度'),
    ('C14', '模糊关联', r'(业内人士|专家表示|研究表明|数据显示|有分析称)', 'warning',
     '补来源；补不了就保留不确定性'),
    ('C15', '句尾补充式拔高', r'，\s*(这|它)(不仅仅|更是|正)[^。\n]{0,30}', 'warning',
     '后半句没有新信息就删'),
    ('C17', '借权威', r'(正如[^，。\n]{0,12}所说|大师[^，。\n]{0,8}曾)', 'warning',
     '没有出处就删'),
    ('E24', '首句复读标题', r'^#\s+(.+)\n+(?:\1)', 'warning',
     '标题后直接给信息，不要重复标题'),
    ('E25', '谈论上一稿', r'(上一版|这次修改|如前所述|前文提到)', 'warning',
     '交付稿不要留修订痕迹'),
    ('F26', '层叠的“的”',
     r'[^。，；：！？、\n「」（）()"\'“”‘’*+−\-/|]{0,10}的'
     r'[^。，；：！？、\n「」（）()"\'“”‘’*+−\-/|]{0,10}的'
     r'[^。，；：！？、\n「」（）()"\'“”‘’*+−\-/|]{0,10}的', 'warning',
     '拆句或删掉冗余的'),
    # 行内代码在 strip_code 里换成 CODE_MARK：动词后面跟的是代码标识符时也要认出来。
    # 不收「进」：推进 / 改进 / 搬进 后面接标识符时多是正常搭配，误报比漏报更费事。
    ('REGISTER-CODE', '工程口语动词 + 代码标识符',
     r'(?:走|跑|拷|弄|搞|攒|捞|塞|搬|砍|填)[^\S\n]*\x00', 'warning',
     '换成书面动词：走 `X` → 使用 `X`，跑 `X` → 执行 `X`，塞进 `X` → 写入 `X`'),
]

BANNED_PATH = Path(__file__).resolve().parents[1] / 'assets' / 'text' / 'banned.json'


def load_banned_rules(
    path: Path | None = None,
    register: str = 'technical',
) -> tuple[list[tuple[str, str, str, str, str]], dict[str, list[str]]]:
    """读取共享词表；与 text_check.py 用同一份文件，避免两套规则漂移。

    `ai_patterns` 是跨语体都要改的 AI 痕迹；`ai_patterns_by_register[register]`
    是只在某一语体里算填充的句式（技术文档默认启用）。
    """
    target = path or BANNED_PATH
    try:
        data = json.loads(target.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return [], {}
    allow = {
        str(word): [str(context) for context in contexts]
        for word, contexts in (data.get('allow_context') or {}).items()
    }
    rules: list[tuple[str, str, str, str, str]] = []
    for word in data.get('words') or []:
        rules.append(('BANNED-WORD', '词表禁用词', re.escape(str(word)), 'error',
                      '换成具体表述；词表见 assets/text/banned.json'))
    for word in data.get('colloquial') or []:
        rules.append(('BANNED-COLLOQUIAL', '口语/行话', re.escape(str(word)), 'warning',
                      '换成学术书面语；词表见 assets/text/banned.json'))
    for pattern in data.get('register') or []:
        rules.append(('REGISTER', '工程口语动词', str(pattern), 'warning',
                      '换成书面语动作：执行、使用、提交、复制、移入、拆分'))
    for pattern in data.get('ai_patterns') or []:
        rules.append(('BANNED-AI', '空泛/翻译腔句式', str(pattern), 'warning',
                      '补条件、对象和结果；词表见 assets/text/banned.json'))
    profile = (data.get('register_profiles') or {}).get(register, {})
    if profile.get('officialese') in ('warn', 'error'):
        for word in data.get('officialese') or []:
            rules.append(('BANNED-OFFICIALESE', '官话/宣传词', re.escape(str(word)),
                          profile['officialese'], '换成日常书面语'))
    if profile.get('boilerplate') in ('warn', 'error'):
        for pattern in (data.get('boilerplate') or data.get('patterns') or []):
            rules.append(('BANNED-BOILERPLATE', '套话', str(pattern),
                          profile['boilerplate'], '删掉铺垫，直接从事实开始'))
    if profile.get('ai_filler') in ('warn', 'error'):
        fillers = data.get('ai_filler') or (data.get('ai_patterns_by_register') or {}).get(register, [])
        for pattern in fillers:
            rules.append(('BANNED-AI', '空泛/翻译腔句式（语体）', str(pattern),
                          profile['ai_filler'], '补条件、对象和结果；换语体时用 --register 切换规则'))
    if not profile:
        # 旧配置没有 register_profiles：保持原行为
        for pattern in data.get('patterns') or []:
            rules.append(('BANNED-PATTERN', '套话开头', str(pattern), 'error',
                          '删掉铺垫，直接从事实开始；词表见 assets/text/banned.json'))
        for pattern in (data.get('ai_patterns_by_register') or {}).get(register, []):
            rules.append(('BANNED-AI', f'空泛/翻译腔句式（{register}）', str(pattern), 'warning',
                          '补条件、对象和结果；换语体时用 --register 切换规则'))
    return rules, allow


BANNED_RULES, BANNED_ALLOW = load_banned_rules()

SKIP_DIRS = {
    '.git', '__pycache__', 'temp', 'tests', '.pytest_cache', 'dev',
    'node_modules', 'dist', 'build', 'data', 'exports', '.venv', 'venv',
    '.mypy_cache', '.ruff_cache', 'technical_solution_docs', 'research',
    # 本地调研快照 / 设计记录 / 演示与生成产物：不是对外交付文字
    '.research', 'design-notes', 'deck', 'deckwork',
}
EXEMPT_FILES = {'references/text-review.md', 'references/text-quality.md'}
MARKDOWN = {'.md', '.mdx'}
EXPORT_TEXT = {'.md', '.mdx', '.txt', '.html', '.htm'}
PYTHON = {'.py'}
# 代码里的注释与中文字符串同样是交付文字：Obsidian 插件、脚本的界面提示都在这里
CODE = {'.ts', '.tsx', '.js', '.mjs', '.cjs'}
CODE_SELF = {'text_review.py', 'text_consistency.py', 'text_check.py', 'readability_check.py'}


def strip_quotes(text: str) -> str:
    """去掉引用块行：引文属于原文，不按本组文字判。"""
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(">"))


FENCE = re.compile(r'```.*?```', re.S)
INLINE_CODE = re.compile(r'`[^`\n]*`')
# 行内代码的占位符：删掉之后 `走` 这类工程口语动词后面对不出宾语，规则就抓不到
# “走 `plainContentOptions`”。留一个字符占位，动词加代码标识符的搭配才配对得上。
CODE_MARK = '\x00'


def strip_code(text: str) -> str:
    """去掉围栏代码块与行内代码：规则示例、命令、路径不是交付文字。"""
    text = FENCE.sub(lambda match: '\n' * match.group(0).count('\n'), text)
    return INLINE_CODE.sub(CODE_MARK, text)


def _scan_text(text: str, file: str, line: int = 0) -> list[dict]:
    findings = []
    for rule_id, title, pattern, severity, advice in RULES + BANNED_RULES:
        for match in re.finditer(pattern, text, re.MULTILINE):
            line_no = line + text[:match.start()].count('\n')
            line_text = text.splitlines()[line_no - line] if text.splitlines() else ''
            if rule_id.startswith('BANNED-'):
                contexts = BANNED_ALLOW.get(match.group(0)) or []
                if any(context in line_text for context in contexts):
                    continue
            if rule_id == 'F26' and line_text.strip().startswith('|'):
                continue
            findings.append({
                'file': file,
                'line': line_no,
                'rule': rule_id,
                'title': title,
                'severity': severity,
                'text': match.group(0)[:80],
                'advice': advice,
            })
    return findings


def _relative_parts(path: Path, root: Path) -> tuple[str, ...]:
    """只看 root 之下的部分：绝对路径里的盘符段不该触发 data 跳过规则。"""
    try:
        return path.relative_to(root).parts
    except ValueError:
        return path.parts


def project_skip(root: Path) -> list[str]:
    """`readability.json` 的 `skip`：两份文字检查共用同一套扫描范围。

    各写一份"哪些目录不算本项目文字"迟早对不上：一边跳过开发记录，另一边仍把
    开发记录当交付文字报错。范围交给项目配置一处决定。
    """
    try:
        config = json.loads((root / 'readability.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    return [str(prefix) for prefix in (config.get('skip') or [])]


def _skipped(path: Path, root: Path, skips: list[str]) -> bool:
    try:
        rel = path.relative_to(root).as_posix()
    except ValueError:
        rel = path.as_posix()
    return any(rel == prefix or rel.startswith(prefix) for prefix in skips)


def _skip_part(part: str) -> bool:
    """第三方目录按前缀判断：`.venv-qwen` 这种带后缀的环境名总会漏。"""
    return part in SKIP_DIRS or part.startswith('.venv') or part == 'venv'


def _text_files(root: Path, suffixes: set[str]) -> list[Path]:
    files = []
    skips = project_skip(root)
    for path in root.rglob('*'):
        if any(_skip_part(part) for part in _relative_parts(path, root)):
            continue
        if _skipped(path, root, skips):
            continue
        if path.is_file() and path.suffix.lower() in suffixes:
            files.append(path)
    return sorted(files)


def _python_strings(root: Path) -> list[tuple[Path, int, str]]:
    strings = []
    skips = project_skip(root)
    for path in sorted(root.rglob('*.py')):
        if (any(_skip_part(part) for part in _relative_parts(path, root))
                or _skipped(path, root, skips)
                or path.name in CODE_SELF):
            continue
        try:
            tree = ast.parse(path.read_text(encoding='utf-8-sig',
                                       errors='replace'))
        except (OSError, UnicodeError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if re.search(r'[\u4e00-\u9fff]', node.value):
                    strings.append((path, node.lineno, node.value))
    return strings


def _python_comments(root: Path) -> list[tuple[Path, int, str]]:
    """Python 的整行注释：docstring 已由字符串扫描覆盖，这里补注释。"""
    comments = []
    skips = project_skip(root)
    for path in sorted(root.rglob('*.py')):
        if (any(_skip_part(part) for part in _relative_parts(path, root))
                or _skipped(path, root, skips)
                or path.name in CODE_SELF):
            continue
        try:
            lines = path.read_text(encoding='utf-8-sig', errors='replace').splitlines()
        except OSError:
            continue
        for index, line in enumerate(lines, 1):
            stripped = line.lstrip()
            if stripped.startswith('#') and re.search(r'[\u4e00-\u9fff]', stripped):
                comments.append((path, index, stripped[1:]))
    return comments


TS_TOKEN = re.compile(
    r'/\*.*?\*/'          # 块注释
    r'|//[^\n]*'          # 行注释
    r'|`(?:\\.|[^`\\])*`'  # 模板字符串
    r"|'(?:\\.|[^'\\\n])*'"
    r'|"(?:\\.|[^"\\\n])*"',
    re.S,
)


def _ts_units(root: Path) -> list[tuple[Path, int, str]]:
    """TypeScript/JavaScript 的注释与字符串：只收含中文的片段。

    界面提示、命令名、报错都在字符串里；注释按「开发文字」同一套词表查。
    """
    units = []
    skips = project_skip(root)
    for path in sorted(root.rglob('*')):
        if path.suffix.lower() not in CODE:
            continue
        if any(_skip_part(part) for part in _relative_parts(path, root)):
            continue
        if _skipped(path, root, skips):
            continue
        try:
            text = path.read_text(encoding='utf-8-sig', errors='replace')
        except OSError:
            continue
        for match in TS_TOKEN.finditer(text):
            fragment = match.group(0)
            if not re.search(r'[\u4e00-\u9fff]', fragment):
                continue
            line = text[:match.start()].count('\n') + 1
            units.append((path, line, fragment))
    return units


def _code_units(root: Path) -> list[tuple[Path, int, str]]:
    """代码文字的入口：Python 注释 + TS/JS 注释与字符串。"""
    return [*_python_comments(root), *_ts_units(root)]


IMAGE_SUFFIXES = {'.png', '.jpg', '.jpeg', '.svg', '.pdf', '.emf'}
IMAGE_RE = re.compile(r'!\[([^\]]*)\]\(([^)]+)\)')
CAPTION_RE = re.compile(r'^\*?图\s*(\d+)')


def exports_dirs(root: Path) -> list[Path]:
    """项目产出目录：outputs 优先，兼容旧版 outputs 与 exports/。"""
    return [p for p in (root / 'outputs', root / 'bin' / 'exports', root / 'exports') if p.is_dir()]


def _finding(file: str, line: int, rule: str, title: str, severity: str,
             text: str, advice: str) -> dict:
    return {'file': file, 'line': line, 'rule': rule, 'title': title,
            'severity': severity, 'text': text, 'advice': advice}


def _scan_export_artifacts(exports: Path, root: Path) -> list[dict]:
    """报告产物：图片链接、alt、图注、图号、孤立图。

    图内文字（标题/坐标轴/图例）在 PNG 里，机械检查读不到，仍按人工/OCR 处理。
    """
    findings = []
    referenced: set[Path] = set()
    for md in sorted(exports.rglob('*.md')):
        try:
            text = md.read_text(encoding='utf-8-sig', errors='replace')
        except OSError:
            continue
        rel_md = md.relative_to(root).as_posix()
        numbers = []
        for match in IMAGE_RE.finditer(text):
            alt, target = match.group(1).strip(), match.group(2).strip()
            line = text[:match.start()].count('\n') + 1
            if not alt:
                findings.append(_finding(rel_md, line, 'ART-IMG-ALT',
                                         '图片缺 alt 文本', 'warning', target,
                                         '补一句图在讲什么，读屏/搜索都靠它'))
            if re.match(r'^[a-z]+://', target):
                continue
            path = (md.parent / target).resolve()
            referenced.add(path)
            if not path.exists():
                findings.append(_finding(rel_md, line, 'ART-IMG-MISSING',
                                         '图片链接不存在', 'error', target,
                                         '检查相对路径；打包时图片要跟 md 一起走'))
                continue
            tail = text[match.end():].splitlines()
            caption = next((x.strip() for x in tail if x.strip()), '')
            cap = CAPTION_RE.match(caption)
            if not cap:
                findings.append(_finding(rel_md, line, 'ART-IMG-CAPTION',
                                         '图片后缺图注', 'warning', target,
                                         '紧接一行写「图 N　内容」；图注与图内文字逐字一致'))
            else:
                numbers.append(int(cap.group(1)))
        for expected, number in enumerate(numbers, 1):
            if number != expected:
                findings.append(_finding(rel_md, 0, 'ART-FIG-NUM',
                                         '图号不连续', 'warning',
                                         f'第 {expected} 张图为「图 {number}」',
                                         '按出现顺序重排图号；附录图另起编号时在正文说明'))
                break
    for figdir in sorted({p for p in exports.rglob('figures') if p.is_dir()}):
        for path in figdir.rglob('*'):
            if (path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
                    and path.resolve() not in referenced):
                rel = path.relative_to(root).as_posix()
                findings.append(_finding(rel, 0, 'ART-IMG-ORPHAN',
                                         '图片没有被任何报告引用', 'warning',
                                         path.name,
                                         '删掉或补引用；共享图放单独目录并在正文说明'))
    return findings


def commit_text(root: Path) -> str:
    """最近一次提交的说明；不在 Git 仓库里时返回空串。"""
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "log", "-1", "--pretty=%B"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return proc.stdout.strip() if proc.returncode == 0 else ""


def commit_findings(text: str) -> list[dict]:
    """提交说明的检查结果：已经提交，按 warning 报，不阻塞交付。"""
    findings = _scan_text(text, "git:HEAD", 0) if text else []
    for item in findings:
        item["severity"] = "warning"
    return findings


def scan(root: Path, include_exports: bool = False,
         include_commit: bool = False, register: str = 'technical') -> list[dict]:
    global BANNED_RULES
    BANNED_RULES, _ = load_banned_rules(register=register)
    findings = []
    if include_commit:
        findings.extend(commit_findings(commit_text(root)))
    if include_exports:
        for exports in exports_dirs(root):
            for path in _text_files(exports, EXPORT_TEXT):
                rel = path.relative_to(root).as_posix()
                try:
                    text = path.read_text(encoding='utf-8-sig',
                                          errors='replace')
                except OSError:
                    continue
                findings.extend(_scan_text(strip_code(strip_quotes(text)), rel, 0))
            findings.extend(_scan_export_artifacts(exports, root))
        return findings
    for path in _text_files(root, MARKDOWN):
        rel = path.relative_to(root).as_posix()
        if rel in EXEMPT_FILES:
            continue
        try:
            text = path.read_text(encoding='utf-8-sig', errors='replace')
        except OSError:
            continue
        findings.extend(_scan_text(strip_code(strip_quotes(text)), rel, 0))
    for path, line, text in _python_strings(root):
        rel = path.relative_to(root).as_posix()
        findings.extend(_scan_text(text, rel, line - 1))
    # 代码注释与界面字符串：注释看「开发文字」，字符串看「用户交互文字」，同一套词表。
    # 注释里也会带行内代码，先过 strip_code 换成占位符，动词接代码标识符才配得上。
    for path, line, text in _code_units(root):
        rel = path.relative_to(root).as_posix()
        findings.extend(_scan_text(strip_code(text), rel, line - 1))
    deduped, seen = [], set()
    for item in findings:
        key = (item['file'], item['line'], item['rule'], item['text'])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    return deduped


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default=str(Path(__file__).resolve().parents[2]))
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--warnings', action='store_true', help='同时打印 warning（默认只打印 error）')
    parser.add_argument('--exports', action='store_true',
                        help='scan outputs text + report image/caption/number/orphan checks')
    parser.add_argument('--commit', action='store_true',
                        help='同时检查最近一次提交说明（按 warning 报）')
    parser.add_argument('--register', default='technical',
                        choices=['technical', 'academic', 'official', 'marketing'],
                        help='语体：technical（默认）/ academic / official / marketing')
    args = parser.parse_args(argv)
    findings = scan(Path(args.root), args.exports, args.commit, args.register)
    errors = [item for item in findings if item['severity'] == 'error']
    if args.json:
        print(json.dumps({'humanizer': HUMANIZER, 'findings': findings,
                          'errors': len(errors)}, ensure_ascii=False, indent=2))
    else:
        shown = findings if args.warnings else errors
        for item in shown:
            print(f"{item['file']}:{item['line']} [{item['severity']}] "
                  f"{item['rule']} {item['title']}: {item['text']!r}")
            print(f"  -> {item['advice']}")
        print(f'{len(errors)} error(s), {len(findings) - len(errors)} '
              f'warning(s) — {HUMANIZER}（warning 用 --warnings 查看）')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
