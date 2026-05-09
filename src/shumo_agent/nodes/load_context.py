from __future__ import annotations

from pathlib import Path

from shumo_agent.graph.state import AgentState


def load_context(state: AgentState) -> dict:
    problem_root = Path(state["problem_root"])
    problem_md_path = problem_root / "problem.md"
    attachments_dir = problem_root / "附件"
    paper_dir = problem_root / "paper"
    outputs_dir = problem_root / "outputs"
    metadata_path = paper_dir / "metadata.tex"
    paper_main_path = paper_dir / "main.tex"

    required_paths = [problem_root, problem_md_path, attachments_dir, paper_dir, outputs_dir, metadata_path, paper_main_path]
    missing = [str(path) for path in required_paths if not path.exists()]
    if missing:
        raise FileNotFoundError(f"缺少必要输入或目录: {', '.join(missing)}")

    section_paths = {
        "abstract.tex": str(paper_dir / "sections" / "abstract.tex"),
        "keywords.tex": str(paper_dir / "sections" / "keywords.tex"),
        "problem_restatement.tex": str(paper_dir / "sections" / "problem_restatement.tex"),
        "problem_analysis.tex": str(paper_dir / "sections" / "problem_analysis.tex"),
        "assumptions.tex": str(paper_dir / "sections" / "assumptions.tex"),
        "symbols.tex": str(paper_dir / "sections" / "symbols.tex"),
        "modeling.tex": str(paper_dir / "sections" / "modeling.tex"),
        "results.tex": str(paper_dir / "sections" / "results.tex"),
        "conclusion.tex": str(paper_dir / "sections" / "conclusion.tex"),
    }

    return {
        "problem_md_path": str(problem_md_path),
        "attachments_dir": str(attachments_dir),
        "paper_dir": str(paper_dir),
        "outputs_dir": str(outputs_dir),
        "metadata_path": str(metadata_path),
        "results_json_path": str(outputs_dir / "results.json"),
        "section_paths": section_paths,
        "paper_main_path": str(paper_main_path),
        "run_status": "context_loaded",
    }
