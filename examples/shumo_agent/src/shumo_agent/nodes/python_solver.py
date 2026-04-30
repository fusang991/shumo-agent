from __future__ import annotations

from pathlib import Path

from shumo_agent.graph.state import AgentState
from shumo_agent.models import DEFAULT_SOLVER_STRATEGY, SolverArtifacts
from shumo_agent.services.b_problem_solver import solve_b_phase_one


def python_solver(state: AgentState) -> dict:
    outputs_dir = Path(state["outputs_dir"])
    logs_dir = outputs_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    strategy = state["task_plan"].solver_strategy
    if strategy != DEFAULT_SOLVER_STRATEGY:
        raise ValueError(f"不支持的 solver_strategy: {strategy}")

    raw_results = solve_b_phase_one(state["problem_root"], outputs_dir)
    artifacts = SolverArtifacts(
        script_path="shumo_agent.services.b_problem_solver.solve_b_phase_one",
        command=["internal", strategy],
        log_path=str(logs_dir / "solver.log"),
        figure_paths=raw_results.get("figures", []),
        table_paths=raw_results.get("tables", []),
        raw_results=raw_results,
    )
    return {"solver_artifacts": artifacts, "run_status": "solver_completed"}
