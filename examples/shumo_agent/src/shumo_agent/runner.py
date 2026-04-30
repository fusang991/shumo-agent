from __future__ import annotations

import argparse
import json
from pathlib import Path

from shumo_agent.graph.builder import build_graph
from shumo_agent.graph.state import AgentState


def build_initial_state(problem_root: Path) -> AgentState:
    return AgentState(
        problem_root=str(problem_root),
        problem_md_path="",
        attachments_dir="",
        paper_dir="",
        outputs_dir="",
        metadata_path="",
        parsed_problem=None,
        task_plan=None,
        solver_artifacts=None,
        results_json_path="",
        section_paths={},
        paper_main_path="",
        compile_artifacts=None,
        run_status="initialized",
        errors=[],
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", required=True)
    parser.add_argument("--problem", required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    project_root = Path(__file__).resolve().parents[2]
    problem_root = project_root / "competition" / str(args.year) / str(args.problem)
    initial_state = build_initial_state(problem_root)
    graph = build_graph()
    try:
        final_state = graph.invoke(initial_state)
    except Exception as exc:
        initial_state["errors"].append(str(exc))
        print(json.dumps({"run_status": "failed", "errors": initial_state["errors"]}, ensure_ascii=False, indent=2))
        return 1

    summary = {
        "run_status": final_state["run_status"],
        "results_json_path": final_state["results_json_path"],
        "paper_main_path": final_state["paper_main_path"],
        "paper_pdf_path": final_state["compile_artifacts"].pdf_path if final_state["compile_artifacts"] else None,
        "errors": final_state["errors"],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
