from __future__ import annotations

from shumo_agent.graph.state import AgentState
from shumo_agent.services.latex_service import compile_paper


def latex_compiler(state: AgentState) -> dict:
    compile_artifacts = compile_paper(state["paper_dir"], state["outputs_dir"])
    return {"compile_artifacts": compile_artifacts, "run_status": "compiled"}
