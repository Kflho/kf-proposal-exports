"""check_citations 的用例：编号顺序一致、.bbl 过期、缺键、未引用条目与重复题名。"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_citations.py"

TEX = (
    "\\documentclass{article}\n"
    "\\begin{document}\n"
    "Text \\cite{a} and \\cite{b,c}.\n"
    "\\bibliography{refs}\n"
    "\\end{document}\n"
)
AUX = "\\citation{a}\n\\citation{b,c}\n"
BBL = (
    "\\begin{thebibliography}{3}\n"
    "\\bibitem{a} A. Author, ``Alpha paper,'' \\emph{J. Test}, 2024.\n"
    "\\bibitem{b} B. Author, ``Beta paper,'' \\emph{J. Test}, 2025.\n"
    "\\bibitem{c} C. Author, ``Gamma paper,'' \\emph{J. Test}, 2026.\n"
    "\\end{thebibliography}\n"
)
BIB = (
    "@article{a, title={Alpha paper}, author={A}, journal={J}, year={2024}}\n"
    "@article{b, title={Beta paper}, author={B}, journal={J}, year={2025}}\n"
    "@article{c, title={Gamma paper}, author={C}, journal={J}, year={2026}}\n"
)


def run(tex_path: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(tex_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def build(tmp_path: Path, tex: str = TEX, aux: str = AUX, bbl: str = BBL, bib: str = BIB) -> Path:
    tex_path = tmp_path / "论文.tex"
    tex_path.write_text(tex, encoding="utf-8")
    tex_path.with_suffix(".aux").write_text(aux, encoding="utf-8")
    tex_path.with_suffix(".bbl").write_text(bbl, encoding="utf-8")
    (tmp_path / "refs.bib").write_text(bib, encoding="utf-8")
    return tex_path


def test_order_matches(tmp_path: Path) -> None:
    result = run(build(tmp_path))
    assert result.returncode == 0, result.stdout
    assert "0 error" in result.stdout
    assert "[ 1] a" in result.stdout


def test_stale_bbl_is_error(tmp_path: Path) -> None:
    swapped = BBL.replace("\\bibitem{a} A.", "\\bibitem{b} B.").replace("\\bibitem{b} B.", "\\bibitem{a} A.")
    result = run(build(tmp_path, bbl=swapped))
    assert result.returncode == 1
    assert ".aux 与 .bbl 顺序" in result.stdout or "编号顺序不对" in result.stdout


def test_missing_key_in_bbl_is_error(tmp_path: Path) -> None:
    bbl = BBL.replace("\\bibitem{c} C. Author, ``Gamma paper,'' \\emph{J. Test}, 2026.\n", "")
    result = run(build(tmp_path, bbl=bbl))
    assert result.returncode == 1
    assert "不在 .bbl" in result.stdout


def test_missing_key_in_bib_is_error(tmp_path: Path) -> None:
    bib = BIB.replace("@article{c, title={Gamma paper}, author={C}, journal={J}, year={2026}}\n", "")
    result = run(build(tmp_path, bib=bib))
    assert result.returncode == 1
    assert "在 .bib 里没有条目" in result.stdout


def test_uncited_bib_entry_is_warning(tmp_path: Path) -> None:
    bib = BIB + "@article{d, title={Delta paper}, author={D}, journal={J}, year={2027}}\n"
    result = run(build(tmp_path, bib=bib))
    assert result.returncode == 0
    assert "未被正文引用" in result.stdout


def test_duplicate_title_is_warning(tmp_path: Path) -> None:
    bbl = BBL.replace("``Gamma paper,''", "``Alpha paper,''")
    result = run(build(tmp_path, bbl=bbl))
    assert result.returncode == 0
    assert "题名重复" in result.stdout
