"""自检：文字检查的文档与脚本本身要通过自己的检查。

为什么单列一条：规则文档大量引用被禁用的写法做例子，历史上靠把整份文件
`skip` 掉来让检查通过——等于检查器最该查的文档没被查。现在改文案示例用反引号、
扫描按代码处理，规则文档重新进入扫描范围；本用例保证它不会被再次排除，
也不会因为新增文案而悄悄带着 warning 发版。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
READABILITY = ROOT / "scripts" / "readability_check.py"
CONSISTENCY = ROOT / "scripts" / "text_consistency.py"
CHILD_ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}


def run(script: Path, *args: str) -> dict:
    proc = subprocess.run([sys.executable, str(script), "--root", str(ROOT), *args, "--json"],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=CHILD_ENV)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_docs_and_scripts_pass_readability() -> None:
    payload = run(READABILITY, "--docs", "--comments")
    assert payload["findings"] == [], [f"{f['file']}:{f['line']} {f['rule']}" for f in payload["findings"]]


def test_docs_and_scripts_pass_consistency() -> None:
    payload = run(CONSISTENCY)
    assert payload["errors"] == 0
    assert payload["findings"] == [], [f"{f['file']}:{f['line']} {f['rule']}" for f in payload["findings"]]


def test_rule_documents_are_not_skipped() -> None:
    """规则文档必须在扫描范围内，不能被 readability.json 整份跳过。"""
    config = json.loads((ROOT / "readability.json").read_text(encoding="utf-8"))
    skipped = [str(prefix) for prefix in (config.get("skip") or [])]
    for name in ("references/text-quality.md", "references/text-norms.md"):
        assert not any(name.startswith(prefix) for prefix in skipped), name
