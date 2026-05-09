from __future__ import annotations

from typing import TypedDict

from shumo_agent.models import CompileArtifacts, ParsedProblem, SolverArtifacts, TaskPlan


class AgentState(TypedDict):
    problem_root: str
    problem_md_path: str
    attachments_dir: str
    paper_dir: str
    outputs_dir: str
    metadata_path: str
    parsed_problem: ParsedProblem | None
    task_plan: TaskPlan | None
    solver_artifacts: SolverArtifacts | None
    results_json_path: str
    section_paths: dict[str, str]
    paper_main_path: str
    compile_artifacts: CompileArtifacts | None
    run_status: str
    errors: list[str]
