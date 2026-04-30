from __future__ import annotations

import shutil
from pathlib import Path

from shumo_agent.models import CompileArtifacts
from shumo_agent.services.command_runner import run_command


def compile_paper(paper_dir: str | Path, outputs_dir: str | Path) -> CompileArtifacts:
    paper_path = Path(paper_dir)
    output_path = Path(outputs_dir)
    logs_dir = output_path / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    result = run_command(
        ["xelatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"],
        cwd=paper_path,
    )

    log_path = logs_dir / "paper.log"
    log_path.write_text(result.stdout + ("\n" + result.stderr if result.stderr else ""), encoding="utf-8")

    if result.returncode != 0:
        raise RuntimeError(f"LaTeX 编译失败，详见 {log_path}")

    pdf_src = paper_path / "main.pdf"
    pdf_dst = output_path / "paper.pdf"
    shutil.copy2(pdf_src, pdf_dst)

    return CompileArtifacts(
        pdf_path=str(pdf_dst),
        log_path=str(log_path),
        success=True,
        error_summary=None,
    )
