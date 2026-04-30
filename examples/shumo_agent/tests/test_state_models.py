from shumo_agent.graph.state import AgentState
from shumo_agent.models import CompileArtifacts, ParsedProblem, SolverArtifacts, TaskPlan


def test_models_serialize():
    parsed = ParsedProblem(title="B题", background="背景")
    plan = TaskPlan(objective="完成前两问")
    solver = SolverArtifacts(script_path="solver", log_path="solver.log")
    compile_artifacts = CompileArtifacts(pdf_path="paper.pdf", log_path="paper.log", success=True)

    state: AgentState = {
        "problem_root": "root",
        "problem_md_path": "problem.md",
        "attachments_dir": "附件",
        "paper_dir": "paper",
        "outputs_dir": "outputs",
        "metadata_path": "paper/metadata.tex",
        "parsed_problem": parsed,
        "task_plan": plan,
        "solver_artifacts": solver,
        "results_json_path": "outputs/results.json",
        "section_paths": {"abstract.tex": "paper/sections/abstract.tex"},
        "paper_main_path": "paper/main.tex",
        "compile_artifacts": compile_artifacts,
        "run_status": "compiled",
        "errors": [],
    }

    assert state["parsed_problem"].model_dump()["title"] == "B题"
    assert state["task_plan"].model_dump()["objective"] == "完成前两问"
    assert state["solver_artifacts"].model_dump()["script_path"] == "solver"
    assert state["compile_artifacts"].model_dump()["success"] is True
