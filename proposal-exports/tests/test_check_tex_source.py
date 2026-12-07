"""check_tex_source 的用例：模板注释放行、中文与 agent 提醒报 error、普通英文注释报 warning。"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_tex_source.py"


def run(tex: Path, extra: list[str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(tex), *(extra or [])],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def build(tmp_path: Path, body: str) -> Path:
    tex = tmp_path / "论文.tex"
    tex.write_text("\\documentclass{article}\n" + body + "\\begin{document}\n\\end{document}\n", encoding="utf-8")
    return tex


def test_template_comments_pass(tmp_path: Path) -> None:
    tex = build(tmp_path, "% The paper headers\n%%%%%%%%%%\n% !TEX options\n")
    result = run(tex)
    assert result.returncode == 0, result.stdout
    assert "0 error" in result.stdout


def test_chinese_comment_is_error(tmp_path: Path) -> None:
    result = run(build(tmp_path, "% 这里要补引用\n"))
    assert result.returncode == 1
    assert "[E]" in result.stdout


def test_agent_hint_is_error(tmp_path: Path) -> None:
    result = run(build(tmp_path, "% TODO: ask the agent to rewrite\n"))
    assert result.returncode == 1
    assert "agent" in result.stdout.lower() or "[E]" in result.stdout


def test_plain_english_comment_is_warning(tmp_path: Path) -> None:
    result = run(build(tmp_path, "% temporary note about section order\n"))
    assert result.returncode == 0
    assert "[W]" in result.stdout


def test_allow_suppresses_comment(tmp_path: Path) -> None:
    result = run(build(tmp_path, "% 自定义版式\n"), ["--allow", "自定义版式"])
    assert result.returncode == 0
    assert "0 error" in result.stdout
